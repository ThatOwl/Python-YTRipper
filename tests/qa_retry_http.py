"""Opt-in loopback transfers using pytubefix 11.4.0, real delays and FFmpeg.

Run with python -m unittest tests.qa_retry_http -v, separately from discovery.
Only the media origin and the video metadata are fixtures. No YouTube traffic.
"""
import subprocess
import tempfile
import threading
import time
import unittest
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from pytubefix import Stream
from tests.qa_smoke import clip
from application.download_orchestrator import DownloadOrchestrator
from autotagging.runtime_tagging.package_builder import TaggingQueueStore
from utility.utils import DownloadOptions


TITLE = "L.P. Rhythm - Versatile (tiktok version, slowed+low honour/mog sound)"


def decode(path):
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path),
                    "-map", "0", "-f", "null", "-"], check=True, timeout=20)


def generate(root):
    paths = {"a": root / "audio.m4a", "v": root / "video.mp4"}
    for kind, source, codec in (("a", "sine=duration=2", "aac"),
                                ("v", "color=s=256x144:r=30:d=2", "libx264")):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source,
                        "-c", codec, str(paths[kind])], check=True)
    return {kind: path.read_bytes() for kind, path in paths.items()}


class Origin(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        target = urlsplit(self.path)
        kind = target.path[-1]
        args = parse_qs(target.query)
        attempt = int(args["attempt"][0])
        span = args["range"][0]
        self.server.requests.append((attempt, kind, span, time.monotonic()))
        # Keep returning the last response if a permanent error is retried.
        mode = self.server.plan[min(attempt, len(self.server.plan)) - 1].get(kind, 200)
        body = self.server.media[kind]
        if mode == "timeout":
            time.sleep(5.3)
            return
        if mode == "drop":
            return  # Disconnect before any headers.
        if mode == "empty":
            body = b""
        if mode == "partial" and not span.startswith("0-"):
            mode = 503  # Fail the range resume after writing a partial chunk.
        if mode == "stall":
            # Bound a no-progress response even if the client keeps polling.
            if len(self.server.requests) > 8:
                mode = 403
        if isinstance(mode, int) and mode != 200:
            self.send_error(mode)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if mode == "partial":
            body = body[:len(body) // 2]
        if mode != "stall":
            self.wfile.write(body)


class TransferChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as root:
            cls.media = generate(Path(root))

    def test_wire_attempts(self):
        # One entry per fresh video object, with errors keyed by stream type.
        for name, plan, ok in (
            ("403", [403, 200], True),
            ("403 twice", [403, 403, 200], True),
            ("403 exhausted", [403] * 3, False),
            ("empty", ["empty", 200], True),
            ("empty then 403", ["empty", 403, 200], True),
            ("timeout", ["timeout", 200], True),
            ("disconnect", ["drop", 200], True),
            ("server errors", [500, 503, 200], True),
            ("gateway errors", [502, 504, 200], True),
            ("partial then 503", ["partial", 200], True),
            ("permanent 400", [400], False),
            ("404", [404], False),
            ("audio fails after video", [{"a": 403}, {"a": 403}, {}], True),
            ("shared budget", [{"v": 403}, {"a": 503}, {"v": 403}], False),
            ("no progress", ["stall", 200], True),
        ):
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                self.exercise(Path(tmp), name, plan, ok)

    def exercise(self, root, name, plan, ok):
        video = isinstance(plan[0], dict)
        steps = plan if video else [{"a": value} for value in plan]
        queue = TaggingQueueStore(root / "queue")
        expected = root / (TITLE.replace("/", "") + (".mp4" if video else ".mp3"))
        expected.touch()
        other = expected.with_suffix(".m4a")
        other.touch()
        fresh = []
        server = ThreadingHTTPServer(("127.0.0.1", 0), Origin)
        server.plan, server.media, server.requests = steps, self.media, []
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()

        def fetch(url):
            fresh.append(time.monotonic())
            streams = []
            for kind in ("va" if video else "a"):
                data = dict(url=f"http://127.0.0.1:{server.server_port}/{kind}?attempt={len(fresh)}",
                            itag=160 if kind == "v" else 140, bitrate=128000, is_otf=False,
                            mimeType='video/mp4; codecs="avc1.4d400c"' if kind == "v"
                            else 'audio/mp4; codecs="mp4a.40.2"', contentLength=len(self.media[kind]),
                            fps=30, approxDurationMs=2000, lastModified=0)
                state = SimpleNamespace(title=TITLE, duration=2, on_progress=None, on_complete=None)
                streams.append(Stream(data, state, None, None))
            item = clip(*streams, title=TITLE)
            item.length = 2
            item.watch_url = url
            return item

        try:
            app = DownloadOrchestrator(vid_fetcher=Mock(get_video_obj=fetch), tagging_queue_store=queue,
                                       thumbnail_handler=Mock(download_thumbnail=Mock(return_value=None)))
            opts = DownloadOptions(audio_only=not video, audio_mp3=not video, prepare_tagging=True)
            result = app.download_single(opts, root, url="https://youtu.be/aqz-KE-bpKQ")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
        wire = Counter((n, k) for n, k, _, _ in server.requests)
        delays = [round(b-a, 3) for a, b in zip(fresh, fresh[1:])]
        print(name, "attempt gaps", delays, "GETs", dict(wire), "success", result.success, flush=True)
        self.assertFalse(list(root.glob(".ytripper-*")))
        self.assertEqual(other.stat().st_size, 0)
        self.assertEqual(result.success, ok, result.errors)
        self.assertEqual(expected.exists(), ok)
        self.assertEqual(len(queue.list_state_files("pending")), int(ok))
        if ok:
            decode(expected)
        self.assertEqual(len(fresh), len(plan))
        for gap in delays:
            self.assertGreaterEqual(gap, 5)
        for n, step in enumerate(steps, 1):
            # pytubefix requests a second range to measure successful payloads.
            for k in ("v" if "v" in step else "va" if video else "a"):
                mode = step.get(k, 200)
                limit = 3 if mode == "partial" else 2 if mode in (200, "empty", "stall") else 1
                self.assertGreater(wire[n, k], 0)
                self.assertLessEqual(wire[n, k], limit)
