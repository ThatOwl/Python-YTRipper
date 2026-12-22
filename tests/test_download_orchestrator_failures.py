import io
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch
from urllib.error import HTTPError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "source"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

if "pytubefix" not in sys.modules:
    pytubefix_stub = types.ModuleType("pytubefix")
    pytubefix_stub.YouTube = type("YouTube", (), {})
    pytubefix_stub.Playlist = type("Playlist", (), {})
    pytubefix_stub.Stream = type("Stream", (), {})

    pytubefix_exceptions_stub = types.ModuleType("pytubefix.exceptions")
    for name in (
        "LiveStreamError",
        "RegexMatchError",
        "VideoPrivate",
        "VideoRegionBlocked",
        "AgeCheckRequiredAccountError",
        "AgeCheckRequiredError",
        "VideoUnavailable",
    ):
        setattr(pytubefix_exceptions_stub, name, type(name, (Exception,), {}))

    sys.modules["pytubefix"] = pytubefix_stub
    sys.modules["pytubefix.exceptions"] = pytubefix_exceptions_stub

if "ffmpeg" not in sys.modules:
    ffmpeg_stub = types.ModuleType("ffmpeg")

    def _ffmpeg_unavailable(*args, **kwargs):
        raise AssertionError("ffmpeg should not be used in this regression test")

    ffmpeg_stub.input = _ffmpeg_unavailable
    ffmpeg_stub.output = _ffmpeg_unavailable
    sys.modules["ffmpeg"] = ffmpeg_stub

from application.download_orchestrator import DownloadOrchestrator
from domain.stream_downloader import _download_ranges, RetryableStreamError
from utility.utils import DownloadOptions, DownloadResult


class _ExplodingVideo:
    watch_url = "https://www.youtube.com/watch?v=boom"

    @property
    def title(self):
        raise RuntimeError("This request was detected as a bot")


class TestDownloadOrchestratorFailures(unittest.TestCase):
    def _failed_stream(self, error, *, partial=b""):
        def fail(output_path, **kwargs):
            (Path(output_path) / "Example.mp4").write_bytes(partial)
            raise error

        stream = Mock(includes_video_track=True, includes_audio_track=False)
        stream.download.side_effect = fail
        return stream

    @patch("time.sleep")
    def test_forbidden_video_retries_with_fresh_streams_and_cleans_each_attempt(self, sleep):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = types.SimpleNamespace(title="Example", watch_url="https://youtu.be/aqz-KE-bpKQ")
            streams = [self._failed_stream(HTTPError(video.watch_url, 403, "Forbidden", {}, None),
                                           partial=partial) for partial in (b"", b"partial", b"")]
            app = DownloadOrchestrator(vid_fetcher=Mock(), stream_selector=Mock(), tagging_queue_store=Mock())
            app.vid_fetcher.get_video_obj.return_value = video
            app.stream_selector.select_stream_video.side_effect = streams
            sleep.side_effect = lambda seconds: self.assertEqual(list(root.iterdir()), [])
            result = app.download_single(DownloadOptions(autotag=True), root, video_obj=video)
            self.assertFalse(result.success)
            self.assertIn("403", result.errors[0])
            self.assertEqual(sleep.call_args_list, [call(5), call(5)])
            self.assertEqual(app.vid_fetcher.get_video_obj.call_args_list, [call(video.watch_url)] * 2)
            for stream in streams:
                stream.download.assert_called_once()
                self.assertEqual(stream.download.call_args.kwargs["max_retries"], 0)
            self.assertEqual(list(root.iterdir()), [])
            app.tagging_queue_store.write_pending_package.assert_not_called()

    @patch("time.sleep")
    def test_non_retryable_failure_cleans_partial_and_keeps_other_files(self, sleep):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = types.SimpleNamespace(title="Example", watch_url="https://youtu.be/aqz-KE-bpKQ")
            other = root / "Example.m4a"
            other.touch()
            stream = self._failed_stream(PermissionError("write denied"), partial=b"partial")
            app = DownloadOrchestrator(stream_selector=Mock())
            app.stream_selector.select_stream_video.return_value = stream
            result = app.download_single(DownloadOptions(), root, video_obj=video)
            self.assertFalse(result.success)
            self.assertIn("write denied", result.errors[0])
            self.assertEqual(list(root.iterdir()), [other])
            sleep.assert_not_called()

    def test_empty_target_cleanup_preserves_links_and_nonempty_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "Example.mp4"
            target.write_bytes(b"keep")
            DownloadOrchestrator._remove_empty_target(target)
            self.assertEqual(target.read_bytes(), b"keep")
            target.write_bytes(b"")
            alias = root / "other.mp4"
            alias.hardlink_to(target)
            DownloadOrchestrator._remove_empty_target(target)
            self.assertTrue(target.samefile(alias))
            link = root / "link.mp4"
            try:
                link.symlink_to(target)
            except OSError as exc:
                self.skipTest(f"Symlinks unavailable: {exc}")
            DownloadOrchestrator._remove_empty_target(link)
            self.assertTrue(link.is_symlink())

    def test_short_second_range_stops_without_repeating_the_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            block = 9 * 1024 * 1024
            stream = Mock(filesize=block + 10, url="https://example.invalid/media?itag=140")
            stream.get_file_path.return_value = str(Path(tmp) / "media.m4a")
            with patch("domain.stream_downloader.urlopen",
                       side_effect=[io.BytesIO(b"x" * block), io.BytesIO()]) as get:
                with self.assertRaises(RetryableStreamError):
                    _download_ranges(stream, Path(tmp))
            self.assertEqual(get.call_count, 2)
            self.assertTrue(get.call_args.args[0].full_url.endswith(f"range={block}-{block + 9}"))
            stream.on_complete.assert_not_called()

    def test_invalid_or_inaccessible_url_returns_failed_result(self):
        url_handler = Mock()
        url_handler.is_youtube_url.return_value = True
        url_handler.is_accessible.return_value = False

        orchestrator = DownloadOrchestrator(
            url_handler=url_handler,
            os_handler=Mock(),
        )

        results = orchestrator.download(
            url="https://www.youtube.com/watch?v=broken",
            options=DownloadOptions(default_download_directory="/tmp/ripper-test"),
        )

        self.assertEqual(len(results), 1)
        self.assertFalse(results[0].success)
        self.assertEqual(results[0].video_url, "https://www.youtube.com/watch?v=broken")
        self.assertIn("not a valid YouTube URL or inaccessible", results[0].errors[0])

    def test_download_single_returns_failed_result_when_preparation_raises_after_label_fallback(self):
        media_assembler = Mock()
        media_assembler.expected_extension.side_effect = RuntimeError("prepare failed")
        orchestrator = DownloadOrchestrator(
            os_handler=Mock(),
            media_assembler=media_assembler,
        )

        result = orchestrator.download_single(
            options=DownloadOptions(default_download_directory="/tmp/ripper-test"),
            download_dir=Path("/tmp/ripper-test"),
            video_obj=_ExplodingVideo(),
            playlist_title="Exploding Playlist",
        )

        self.assertFalse(result.success)
        self.assertEqual(result.video_url, "https://www.youtube.com/watch?v=boom")
        self.assertEqual(result.playlist_title, "Exploding Playlist")
        self.assertEqual(result.video_title, "https://www.youtube.com/watch?v=boom")
        self.assertIn("prepare failed", result.errors[0])

    def test_download_playlist_preserves_partial_results_when_later_video_label_raises(self):
        good_video = Mock()
        good_video.title = "First Song"
        good_video.watch_url = "https://www.youtube.com/watch?v=one"

        bad_video = _ExplodingVideo()

        playlist = Mock()
        playlist.title = "Mixed Playlist"
        playlist.video_urls = []

        video_fetcher = Mock()
        video_fetcher.get_playlist_obj.return_value = playlist

        os_handler = Mock()
        os_handler.setup_playlist_dir.return_value = Path("/tmp/ripper-test/Mixed Playlist")

        orchestrator = DownloadOrchestrator(
            os_handler=os_handler,
            vid_fetcher=video_fetcher,
        )
        orchestrator.media_info_service.get_playlist_videos = Mock(return_value=[good_video, bad_video])
        orchestrator.download_single = Mock(
            side_effect=[
                DownloadResult(success=True, errors=[], video_title="First Song", video_url=good_video.watch_url),
                DownloadResult(success=False, errors=["This request was detected as a bot"], video_title=bad_video.watch_url, video_url=bad_video.watch_url),
            ]
        )

        results = orchestrator.download_playlist(
            "https://www.youtube.com/playlist?list=PL123",
            Path("/tmp/ripper-test"),
            DownloadOptions(default_download_directory="/tmp/ripper-test"),
        )

        self.assertEqual(len(results), 2)
        self.assertTrue(results[0].success)
        self.assertFalse(results[1].success)


if __name__ == "__main__":
    unittest.main()
