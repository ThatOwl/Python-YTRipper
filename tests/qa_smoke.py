"""Offline branch probes. Run separately with python -m unittest tests.qa_smoke -v.

The main discovery suite installs module stubs. These checks use the real
pytubefix query implementation and FFmpeg. See QA_SMOKE.md for open failures.
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from mutagen.easyid3 import EasyID3
from pytubefix.query import StreamQuery

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source"))

from application.download_orchestrator import DownloadOrchestrator
from application.session_config_service import SessionConfigService
from autotagging.runtime_tagging.package_builder import TaggingQueueStore
from autotagging.runtime_tagging.worker import TaggingWorker
from domain.stream_selector import StreamSelector
from utility.utils import DownloadOptions, StreamSelectionError


def audio(kbps):
    return SimpleNamespace(
        type="audio", itag=kbps, abr=f"{kbps}kbps", audio_codec="aac",
        mime_type="audio/mp4", includes_audio_track=True, includes_video_track=False,
    )


def video(height, fps, progressive=False):
    return SimpleNamespace(
        type="video", resolution=f"{height}p", fps=fps, is_progressive=progressive,
        is_adaptive=not progressive, itag=height * 1000 + fps * 2 + int(progressive),
    )


def clip(*streams, title="Example"):
    return SimpleNamespace(
        title=title, watch_url="https://youtu.be/aqz-KE-bpKQ", streams=StreamQuery(streams),
    )


class StreamChoices(unittest.TestCase):
    def test_documented_numeric_fps_matches_boolean_alias(self):
        opts = DownloadOptions()
        for value, expected in [("60", 60), ("true", 60), ("30", 30), ("false", 30), ("any", 0)]:
            with self.subTest(value=value):
                self.assertEqual(SessionConfigService.parse_fps_preference(value, opts), expected)

    def test_audio_quality_and_exact_bitrate(self):
        item = clip(audio(128), audio(48), audio(96))
        for quality, abr, expected in [
            ("", "", 128), ("low", "", 48), ("medium", "", 96),
            ("high", "48kbps", 48), ("low", "320kbps", 48),
        ]:
            with self.subTest(quality=quality, abr=abr):
                opts = DownloadOptions(preferred_audio_quality=quality, preferred_abr=abr)
                self.assertEqual(StreamSelector.select_stream_audio(item, opts).abr, f"{expected}kbps")

    def test_video_quality_and_fps_fallback(self):
        item = clip(video(1080, 60), video(360, 30), video(720, 30))
        for quality, fps, expected in [
            ("low", 0, "360p"), ("medium", 0, "720p"), ("high", 30, "720p"),
            ("", 60, "1080p"),
        ]:
            with self.subTest(quality=quality, fps=fps):
                opts = DownloadOptions(preferred_video_quality=quality, preferred_fps=fps)
                self.assertEqual(StreamSelector.select_stream_video(item, opts).resolution, expected)
        only = video(360, 30, progressive=True)
        self.assertIs(StreamSelector.select_stream_video(clip(only), DownloadOptions(preferred_fps=60)), only)

    def test_empty_lists_raise_selection_errors(self):
        for select in (StreamSelector.select_stream_audio, StreamSelector.select_stream_video):
            with self.subTest(select=select.__name__), self.assertRaises(StreamSelectionError):
                select(clip(), DownloadOptions())

    def test_prefer_30_at_exact_resolution(self):
        opts = DownloadOptions(preferred_resolution="720p", preferred_fps=30)
        item = clip(video(720, 24), video(720, 30), video(720, 60))
        self.assertEqual(StreamSelector.select_stream_video(item, opts).fps, 30)

    def test_dash_first_at_equal_resolution(self):
        opts = DownloadOptions(preferred_resolution="360p")
        item = clip(video(360, 30, progressive=True), video(360, 30))
        self.assertTrue(StreamSelector.select_stream_video(item, opts).is_adaptive)

    def test_web_max_resolution_when_exact_size_missing(self):
        # Interpret the Web UI's "Max resolution" as an upper bound.
        opts = DownloadOptions(preferred_resolution="480p")
        item = clip(video(360, 30), video(1080, 30))
        self.assertEqual(StreamSelector.select_stream_video(item, opts).resolution, "360p")


class DownloadFlow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.queue = TaggingQueueStore(self.root / "queue")
        self.fetcher = Mock()
        self.app = DownloadOrchestrator(
            tagging_queue_store=self.queue, vid_fetcher=self.fetcher,
            thumbnail_handler=Mock(download_thumbnail=Mock(return_value=None)),
        )

    def test_empty_fragment_is_not_a_completed_mp3(self):
        (self.root / "Example.m4a").touch()
        opts = DownloadOptions(audio_only=True, audio_mp3=True, prepare_tagging=True)
        # With no streams a retry must fail and must not queue a phantom success.
        result = self.app.download_single(opts, self.root, video_obj=clip())
        self.assertFalse(result.success, result.output_path)
        self.assertFalse(list((self.queue.base_dir / "pending").glob("*.json")))

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs FFmpeg")
    def test_playlist_continues_and_tags_converted_audio(self):
        tone = self.root / "tone.m4a"
        subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", str(tone),
        ], check=True)
        stream = audio(96)
        stream.download = Mock(return_value=str(tone))
        good = clip(stream, title="Second")
        good.metadata = {"music": {"artist": "Studio", "song": "Tone"}}
        self.fetcher.get_playlist_obj.return_value = SimpleNamespace(
            title="Mix", videos=[clip(title="Missing"), good],
        )
        opts = DownloadOptions(audio_only=True, audio_mp3=True, autotag=True, no_dir_date=True)
        results = self.app.download_playlist("https://youtube.com/playlist?list=PLdemo", self.root, opts)
        self.assertEqual([r.success for r in results], [False, True])
        output = self.root / "Mix" / "Second.mp3"
        self.assertEqual(results[1].output_path, output)
        worker = TaggingWorker(queue_store=self.queue, musicbrainz_enricher=Mock())
        self.assertTrue(worker.process_next_pending_package())
        self.assertFalse(worker.process_next_pending_package())
        tags = EasyID3(output)
        self.assertEqual(tags["artist"], ["Studio"])
        self.assertEqual(tags["title"], ["Tone"])
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(output), "-f", "null", "-"], check=True)
