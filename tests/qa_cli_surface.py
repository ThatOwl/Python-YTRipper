"""Opt-in subprocess checks. Run with python -m unittest tests.qa_cli_surface -v.

Only metadata and thumbnails are substituted. The CLI parses argv, saves
preferences and processes streams from a loopback origin in a disposable copy.
"""
import csv
import getpass
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
FIRST = "https://www.youtube.com/watch?v=aaaaaaaaaaa"
SECOND = "https://www.youtube.com/watch?v=bbbbbbbbbbb"


def fixture_cli():
    sys.path.insert(0, str(Path.cwd() / "source"))
    from domain.video_fetcher import VideoFetcher
    from infrastructure.thumbnail_handler import ThumbnailHandler
    from pytubefix import Stream
    from pytubefix.query import StreamQuery

    port, sizes = json.loads(os.environ["QA_ORIGIN"])

    def fetch(url):
        title = "Alpha" if url == FIRST else "Beta"
        streams = []
        for kind, itag, mime in (("a", 140, 'audio/mp4; codecs="mp4a.40.2"'),
                                 ("v", 160, 'video/mp4; codecs="avc1.4d400c"')):
            data = dict(url=f"http://127.0.0.1:{port}/{kind}?attempt=1", itag=itag,
                        mimeType=mime, contentLength=sizes[kind], approxDurationMs=2000,
                        is_otf=False, bitrate=128000, fps=30, lastModified=0)
            state = SimpleNamespace(title=title, duration=2, on_progress=None, on_complete=None)
            streams.append(Stream(data, state, None, None))
        return SimpleNamespace(title=title, watch_url=url, length=2, streams=StreamQuery(streams),
                               views=1, author="Fixture", description="QA", thumbnail_url="")

    sys.argv[1:] = sys.argv[2:]
    with patch.object(VideoFetcher, "get_video_obj", staticmethod(fetch)), \
            patch.object(ThumbnailHandler, "download_thumbnail", return_value=None):
        runpy.run_path("source/yt_ripper.py", run_name="__main__")


class CliSurface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests.qa_retry_http import Origin, generate

        with tempfile.TemporaryDirectory() as tmp:
            media = generate(Path(tmp))
        server = ThreadingHTTPServer(("127.0.0.1", 0), Origin)
        cls.addClassCleanup(server.server_close)
        server.media, server.requests, server.plan = media, [], [{}]
        cls.origin = json.dumps([server.server_port, {k: len(v) for k, v in media.items()}])
        thread = threading.Thread(target=server.serve_forever, args=(.05,), daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(server.shutdown)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(ROOT / "source", self.root / "source", ignore=shutil.ignore_patterns("__pycache__"))
        self.config = self.root / "config"
        self.custom = self.config / "presets" / "custom"
        self.custom.mkdir(parents=True)
        self.output = self.root / "Música 東京"
        self.default = self.config / f"default_settings_{getpass.getuser()}.json"
        self.default.write_text(json.dumps({"default_download_directory": str(self.output),
                                            "current_preset": "default", "note": "keep"}))

    def cli(self, *args, stdin=""):
        env = dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root),
                   PYTHONUTF8="1", QA_ORIGIN=self.origin)
        return subprocess.run([sys.executable, str(Path(__file__).resolve()), "--fixture", *args],
                              cwd=self.root, env=env, input=stdin, encoding="utf-8",
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)

    def test_numeric_save_destination(self):
        for slot in ("2", "0", "1"):
            with self.subTest(slot=slot):
                path = self.custom / f"{slot}__custom_preset.json"
                path.write_text(json.dumps({"current_preset": f"studio-{slot}", "note": "keep"}))
                before = {p: p.read_bytes() for p in self.config.rglob("*.json")}
                result = self.cli(FIRST, "-i", "-o", str(self.output / slot), "-sc", slot)
                self.assertEqual(result.returncode, 0, result.stdout)
                changed = [p for p, original in before.items() if p.read_bytes() != original]
                self.assertEqual(changed, [path], result.stdout)
                saved = json.loads(path.read_bytes())
                self.assertEqual(saved["current_preset"], f"studio-{slot}")
                self.assertEqual(saved["note"], "keep")
                self.assertEqual(saved["default_download_directory"], str(self.output / slot))

    def test_loaded_custom_save_one_preserves_source(self):
        source = self.custom / "2__custom_preset.json"
        source.write_bytes(b'{"current_preset":"original"}')
        target = self.custom / "1__custom_preset.json"
        target.touch()
        result = self.cli(FIRST, "-i", "-lp", "2", "-sc", "1", "-r", "720p")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(source.read_bytes(), b'{"current_preset":"original"}', result.stdout)
        self.assertEqual(json.loads(target.read_bytes())["preferred_resolution"], "720p")

    def test_explicit_boolean_save_and_reload(self):
        before = self.default.read_bytes()
        result = self.cli(FIRST, "-i", "-sc", "false", "-r", "720p")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(before, self.default.read_bytes())
        result = self.cli(FIRST, "-i", "-sc", "true", "-r", "720p")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(json.loads(self.default.read_bytes())["note"], "keep")
        result = self.cli(FIRST, "-i", "-sp", "true")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("preferred_resolution: 720p", result.stdout)

    def test_failed_or_invalid_save_exits_nonzero(self):
        path = self.custom / "3__custom_preset.json"
        blocked = self.custom / "4__custom_preset.json"
        blocked.mkdir()
        for target in ("bad", "4", "3"):
            with self.subTest(target=target):
                path.write_bytes(b'{"broken":')
                result = self.cli(FIRST, "-i", "-sc", target)
                self.assertEqual(path.read_bytes(), b'{"broken":')
                self.assertTrue(blocked.is_dir())
                self.assertIn("Video title: Alpha", result.stdout)
                self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_apostrophe_in_output_path(self):
        output = self.root / "O'Brien Music"
        result = self.cli(FIRST, "-a", "true", "-a3", "true", "-o", str(output))
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue((output / "Alpha.mp3").is_file())

    def test_bad_quote_does_not_end_interactive_session(self):
        result = self.cli("-l", stdin='"unfinished\n--help\nexit\n')
        self.assertNotIn("Traceback", result.stdout)
        self.assertIn("usage:", result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_invalid_inputs(self):
        for args in (("-f", "missing.txt"), (FIRST, "-f", "unused.csv"),
                     (FIRST, "-lp", "unknown"), ("--invalid-flag",)):
            with self.subTest(args=args):
                result = self.cli(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Traceback", result.stdout)
                self.assertFalse(self.output.exists())

    def test_split_video_and_audio(self):
        from tests.qa_retry_http import decode

        result = self.cli(FIRST, "-sr", "true")
        self.assertEqual(result.returncode, 0, result.stdout)
        path = self.output / "Alpha.mp4"
        decode(path)
        streams = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                           "stream=codec_type", "-of", "csv=p=0", path], text=True)
        self.assertCountEqual(streams.splitlines(), ["audio", "video"])
        self.assertEqual(list(self.output.iterdir()), [path])

    def test_csv_batch_prepare_and_decode(self):
        from tests.qa_retry_http import decode

        batch = self.root / "input list.csv"
        batch.write_text(f'params: -a true -a3 true -sr true\n{FIRST},"one, two"\n{SECOND},second\n',
                         encoding="utf-8-sig")
        self.output.mkdir()
        (self.output / "Alpha.mp3").touch()
        other = self.output / "Alpha.m4a"
        other.touch()
        result = self.cli("-f", str(batch), "-at", "false", "--prepare-tagging", "true", "-sc", "2")
        self.assertEqual(result.returncode, 0, result.stdout)
        for name in ("Alpha.mp3", "Beta.mp3"):
            decode(self.output / name)
        self.assertEqual(other.read_bytes(), b"")
        self.assertFalse(list(self.output.glob(".ytripper-*")))
        report, = self.output.glob("*.csv")
        with report.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([row["video_url"] for row in rows], [FIRST, SECOND])
        self.assertEqual([row["download_status"] for row in rows], ["downloaded"] * 2)
        paths = [Path(row["final_output_path"]) for row in rows]
        self.assertEqual(paths, [self.output / "Alpha.mp3", self.output / "Beta.mp3"])
        self.assertEqual(len(list(self.root.rglob("pending/*.json"))), 2)
        saved = json.loads((self.custom / "2__custom_preset.json").read_bytes())
        self.assertFalse(saved["audio_only"] or saved["audio_mp3"] or saved["save_results"])
        self.assertTrue(saved["prepare_tagging"])


if __name__ == "__main__" and sys.argv[1:2] == ["--fixture"]:
    fixture_cli()
