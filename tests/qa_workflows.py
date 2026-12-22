"""Offline recovery and data integrity checks. Run separately from discovery."""

import csv
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from mutagen.easyid3 import EasyID3
from mutagen.mp4 import MP4

from tests.qa_smoke import audio, clip, video
from application.download_job_service import DownloadJobService
from application.download_orchestrator import DownloadOrchestrator
from application.health_check_service import HealthCheckService
from application.job_event_store import JobEventStore
from application.job_store import JobStore
from application.state_models import JobDetail, JobSummary
from autotagging.runtime_tagging.package_builder import TaggingQueueStore
from autotagging.runtime_tagging.results_report import TaggingResultsReport
from autotagging.runtime_tagging.worker import TaggingWorker
from autotagging.standalone.local_directory import LocalDirectoryTagger
from infrastructure.os_interactions import OSInteractions
from utility import preferences
from utility.utils import DownloadOptions


class WorkflowChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.queue = TaggingQueueStore(self.root / "queue")
        self.fetcher = Mock()
        self.download = DownloadOrchestrator(
            vid_fetcher=self.fetcher, tagging_queue_store=self.queue,
            thumbnail_handler=Mock(download_thumbnail=Mock(return_value=None)),
        )
        self.opts = DownloadOptions(
            default_download_directory=str(self.root), no_dir_date=True,
            audio_only=True, audio_mp3=True, autotag=True, save_results=True,
        )
        self.worker = TaggingWorker(queue_store=self.queue, musicbrainz_enricher=Mock())

    def tone(self, name, *, duration=1, frequency=440):
        if not shutil.which("ffmpeg"):
            self.skipTest("requires FFmpeg")
        path = self.root / name
        subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency={frequency}:duration={duration}",
            "-metadata", "artist=Original", "-metadata", "title=Old", str(path),
        ], check=True)
        return path

    def track(self, source_name="source.m4a"):
        stream = audio(96)
        stream.download = Mock(return_value=str(self.tone(source_name)))
        item = clip(stream)
        item.metadata = {"music": {"artist": "Replacement", "song": "Incoming"}}
        return item

    def test_batch_input_formats(self):
        urls = ["https://youtu.be/BaW_jenozKc", "https://youtu.be/aqz-KE-bpKQ"]
        for suffix in ("txt", "csv"):
            with self.subTest(suffix=suffix):
                path = self.root / f"batch.{suffix}"
                path.write_text("param: -a true\n" + "\n".join(urls), encoding="utf-8")
                self.assertEqual(OSInteractions.load_batch_urls(path), (urls, "-a true"))

    def test_quoted_batch_with_and_without_params(self):
        path = self.root / "batch.csv"
        urls = ["https://youtu.be/BaW_jenozKc", "https://youtu.be/aqz-KE-bpKQ"]
        for params in ("", '-o "Music, New"'):
            with path.open("w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.writer(handle, quoting=csv.QUOTE_ALL)
                if params:
                    writer.writerow(["params: " + params])
                for url in urls:
                    writer.writerow([url, "artist, title"])
            self.assertEqual(OSInteractions.load_batch_urls(path), (urls, params))

    def test_partial_playlist_retry_and_verified_duplicate(self):
        folder = self.root / "Mix"
        folder.mkdir()
        fragment = folder / "Example.m4a"
        fragment.touch()
        missing = clip(title="Missing")
        missing.watch_url = "https://youtu.be/BaW_jenozKc"
        item = self.track()
        self.fetcher.get_playlist_obj.return_value = SimpleNamespace(title="Mix", videos=[missing, item])
        results = self.download.download_playlist("https://youtube.com/playlist?list=PLdemo", self.root, self.opts)
        self.assertEqual([r.success for r in results], [False, True])
        report = self.root / "results.csv"
        OSInteractions.save_download_results(results, self.root, report_path=report)
        with report.open(encoding="utf-8") as handle:
            self.assertCountEqual([row["download_status"] for row in csv.DictReader(handle)],
                                  ["download_failed", "downloaded"])
        self.assertEqual(len(self.queue.list_state_files("pending")), 1)
        self.assertEqual(fragment.read_bytes(), b"")
        output = folder / "Example.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(output), "-f", "null", "-"], check=True)
        duplicate = self.download.download_single(self.opts, folder, video_obj=clip())
        self.assertTrue(duplicate.success, duplicate.errors)
        self.assertEqual(duplicate.output_path, output)
        self.assertEqual(len(self.queue.list_state_files("pending")), 2)

    def test_raw_audio_is_verified_and_never_replaces_existing_file(self):
        self.opts.donotconvert = True
        source = self.tone("tone.m4a")
        stream = audio(96)

        def transfer(output_path, **kwargs):
            destination = Path(output_path) / "Example.m4a"
            return shutil.copyfile(source, destination)

        stream.download = Mock(side_effect=transfer)
        item = clip(stream)
        result = self.download.download_single(self.opts, self.root, video_obj=item)
        self.assertTrue(result.success, result.errors)
        self.assertEqual(result.output_path.read_bytes(), source.read_bytes())
        result.output_path.write_bytes(b"keep")
        retry = self.download.download_single(self.opts, self.root, video_obj=item)
        self.assertFalse(retry.success)
        self.assertEqual(result.output_path.read_bytes(), b"keep")

    @patch("time.sleep")
    def test_empty_audio_then_403_retries_with_one_shared_limit(self, sleep):
        target = self.root / "Example.mp3"
        target.touch()
        stream = audio(96)

        def empty(output_path, **kwargs):
            path = Path(output_path) / "Example.m4a"
            path.touch()
            return path

        stream.download = Mock(side_effect=empty)
        denied = audio(96)
        denied.download = Mock(side_effect=HTTPError("https://example.invalid", 403, "Forbidden", {}, None))
        self.fetcher.get_video_obj.side_effect = [clip(denied), self.track()]
        result = self.download.download_single(self.opts, self.root, video_obj=clip(stream))
        self.assertTrue(result.success, result.errors)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(result.output_path, target)
        self.assertGreater(target.stat().st_size, 0)
        self.assertEqual(len(self.queue.list_state_files("pending")), 1)
        self.assertFalse(list(self.root.glob(".ytripper-*")))

    @patch("time.sleep")
    def test_empty_mp4_and_forbidden_stream_recover_in_one_job(self, sleep):
        title = "L.P. Rhythm - Versatile (tiktok version, slowed+low honour/mog sound)"
        output = self.root / (title.replace("/", "") + ".mp4")
        output.touch()
        self.opts.audio_only = self.opts.audio_mp3 = False
        self.opts.autotag = False
        self.opts.prepare_tagging = True
        source = self.root / "source.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=160x90:d=1",
                        "-c:v", "libx264", str(source)], check=True)
        sound = self.tone("source.m4a")
        first, fresh = video(90, 25), video(90, 25)
        for stream in (first, fresh):
            stream.includes_video_track = True
            stream.includes_audio_track = False
            stream.video_codec = "h264"

        def forbidden(output_path, **kwargs):
            (Path(output_path) / output.name).touch()
            raise HTTPError("https://example.invalid", 403, "Forbidden", {}, None)

        first.download = Mock(side_effect=forbidden)
        fresh.download = Mock(side_effect=lambda output_path, **kw: shutil.copyfile(source, Path(output_path) / output.name))
        soundtrack = audio(96)
        soundtrack.download = Mock(side_effect=lambda output_path, **kw: shutil.copyfile(sound, Path(output_path) / sound.name))
        self.fetcher.get_video_obj.return_value = clip(fresh, soundtrack, title=title)
        result = self.download.download_single(self.opts, self.root, video_obj=clip(first, title=title))
        self.assertTrue(result.success, result.errors)
        sleep.assert_called_once_with(5)
        self.assertEqual(result.output_path, output)
        self.assertEqual(len(self.queue.list_state_files("pending")), 1)
        self.assertFalse(list(self.root.glob(".ytripper-*")))
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(output),
                        "-map", "0:v", "-map", "0:a", "-f", "null", "-"], check=True)

    def test_invalid_exact_target_is_preserved(self):
        path = self.root / "Example.mp3"
        path.write_bytes(b"unrelated data")
        result = self.download.download_single(self.opts, self.root, video_obj=self.track())
        self.assertFalse(result.success)
        self.assertEqual(path.read_bytes(), b"unrelated data")
        self.assertFalse(self.queue.list_state_files("pending"))

    def test_duplicate_after_tag_write_requires_original_url_and_bytes(self):
        item = self.track()
        result = self.download.download_single(self.opts, self.root, video_obj=item)
        self.assertTrue(self.worker.process_next_pending_package())
        before = result.output_path.read_bytes()
        other = clip()
        other.watch_url = "https://youtu.be/BaW_jenozKc"
        self.assertFalse(self.download.download_single(self.opts, self.root, video_obj=other).success)
        self.assertFalse(self.queue.list_state_files("pending"))
        self.assertTrue(self.download.download_single(self.opts, self.root, video_obj=item).success)
        self.assertEqual(result.output_path.read_bytes(), before)
        tags = EasyID3(result.output_path)
        tags["title"] = ["Manual change"]
        tags.save()
        self.assertFalse(self.download.download_single(self.opts, self.root, video_obj=item).success)

    def test_replaced_audio_is_not_tagged_by_pending_worker(self):
        result = self.download.download_single(self.opts, self.root, video_obj=self.track())
        replacement = self.tone("replacement.mp3")
        before = replacement.read_bytes()
        replacement.replace(result.output_path)
        self.worker.process_next_pending_package()
        self.assertEqual(result.output_path.read_bytes(), before)
        self.assertEqual(len(self.queue.list_state_files("failed")), 1)

    def test_video_request_leaves_existing_audio_alone(self):
        old = self.tone("Example.mp3")
        before = old.read_bytes()
        self.opts.audio_only = self.opts.audio_mp3 = False
        item = self.track()  # No video stream to satisfy this request.
        result = self.download.download_single(self.opts, self.root, video_obj=item)
        self.worker.process_next_pending_package()
        self.assertEqual(dict(EasyID3(old)), {"artist": ["Original"], "title": ["Old"]})
        self.assertEqual(old.read_bytes(), before)
        self.assertFalse(result.success)

    def test_existing_unrelated_recording_keeps_its_tags(self):
        # A matching filename and compatible codec do not establish provenance.
        for duration in (1, 12):
            with self.subTest(existing_seconds=duration):
                old = self.tone(f"Example {duration}.mp3", duration=duration, frequency=250)
                before = old.read_bytes()
                item = self.track(f"source-{duration}.m4a")
                item.title = old.stem
                item.length = 1
                result = self.download.download_single(self.opts, self.root, video_obj=item)
                self.worker.process_next_pending_package()
                self.assertEqual(dict(EasyID3(old)), {"artist": ["Original"], "title": ["Old"]})
                self.assertEqual(old.read_bytes(), before)
                if duration == 12:
                    self.assertFalse(result.success and result.output_path == old)

    def test_health_flags_missing_ffprobe(self):
        service = HealthCheckService(
            which_fn=lambda name: None if name == "ffprobe" else str(self.root / name),
            import_spec_fn=lambda name: object(),
        )
        with patch.object(preferences, "CONFIG_DIR", self.root / "config"), \
             patch.object(preferences, "WEB_GUI_RUNTIME_DIR", self.root / "runtime"), \
             patch.object(service.os, "read_preferences", return_value={"default_download_directory": str(self.root)}):
            health = service.run_startup_checks()
        self.assertFalse(health.ok)
        self.assertIn("ffprobe", str([i.to_dict() for i in health.items if not i.ok]).lower())

    def test_retry_after_restoring_moved_media(self):
        result = self.download.download_single(self.opts, self.root, video_obj=self.track())
        self.assertTrue(result.success, result.errors)
        away = result.output_path.rename(self.root / "moved.mp3")
        self.assertTrue(self.worker.process_next_pending_package())
        job = result.tagging_job_id
        self.assertEqual(len(self.queue.requeue_failed_packages(job_id=job, dry_run=True)), 1)
        self.assertEqual(len(self.queue.list_state_files("failed")), 1)
        away.rename(result.output_path)
        self.assertEqual(len(self.queue.requeue_failed_packages(job_id=job)), 1)
        self.assertTrue(self.worker.process_next_pending_package())
        self.assertEqual(EasyID3(result.output_path)["title"], ["Incoming"])
        self.assertEqual(self.queue.list_state_payloads("done")[0]["state"], "written")
        self.assertFalse(self.worker.process_next_pending_package())

    def test_batch_report_preserves_worker_result_in_both_orders(self):
        for worker_first in (False, True):
            with self.subTest(worker_first=worker_first):
                report = self.root / f"{worker_first}.csv"
                item = self.track()
                item.title = f"Track {worker_first}"
                result = self.download.download_single(
                    self.opts, self.root, video_obj=item, results_report_path=report,
                )
                self.assertTrue(result.success, result.errors)
                if worker_first:
                    self.assertTrue(self.worker.process_next_pending_package())
                TaggingResultsReport().upsert_download_results([result], report_path=report)
                if not worker_first:
                    self.assertTrue(self.worker.process_next_pending_package())
                self.assertEqual(EasyID3(result.output_path)["title"], ["Incoming"])
                with report.open(encoding="utf-8", newline="") as handle:
                    row, = csv.DictReader(handle)
                self.assertEqual(row["tag_state"], "written")
                self.assertEqual(row["written_title"], "Incoming")

    def test_wrong_report_is_never_rewritten(self):
        report = self.root / "batch.csv"
        before = b"video_url,source_title,download_status\nhttps://youtu.be/aqz-KE-bpKQ,Example,downloaded\n"
        report.write_bytes(before)
        try:
            LocalDirectoryTagger().apply_csv(report)
        except ValueError:
            pass  # Rejecting an incompatible schema is a safe outcome.
        self.assertEqual(report.read_bytes(), before)

    def test_csv_review_preserves_later_edits_and_handles_unicode(self):
        path = self.tone("Björk - Jóga.m4a")
        report = self.root / "review.csv"
        tool = LocalDirectoryTagger()
        tool.scan_directory(self.root, report_csv=report, include_tagged=True, enrich=False)
        with report.open(encoding="utf-8", newline="") as handle:
            row, = csv.DictReader(handle)
        row.update(apply_mode="write", title_to_write="Jóga", artist_to_write="Björk",
                   album_to_write="Álbum")
        with report.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)
        edited = MP4(path)
        edited["©nam"] = ["Manual change"]
        edited.save()
        self.assertEqual(tool.apply_csv(report)["rows_written"], 1)
        self.assertEqual(MP4(path)["©nam"], ["Manual change"])
        self.assertEqual(MP4(path)["©alb"], ["Álbum"])
        self.assertEqual(tool.apply_csv(report)["rows_skipped"], 1)
        tool.apply_csv_with_overwrite_mode(report, overwrite_mode="all")
        self.assertEqual(MP4(path)["©nam"], ["Jóga"])
        self.assertEqual(MP4(path)["©ART"], ["Björk"])

    def test_damaged_history_does_not_block_pending_audio(self):
        result = self.download.download_single(self.opts, self.root, video_obj=self.track())
        self.assertTrue(result.success, result.errors)
        history = self.queue.ensure_queue_dirs()["done"] / "incomplete.json"
        history.write_text('{"state":', encoding="utf-8")
        self.worker.idle_timeout = 0
        self.assertEqual(self.worker.run_until_idle(), 1)
        self.assertEqual(EasyID3(result.output_path)["title"], ["Incoming"])

    def test_empty_mp3_is_not_a_successful_tag_write(self):
        invalid = self.root / "Artist - Empty.mp3"
        invalid.touch()
        tool = LocalDirectoryTagger()
        report = self.root / "review.csv"
        tool.scan_directory(self.root, report_csv=report, enrich=False)
        outcome = tool.apply_csv(report)
        self.assertEqual(outcome["rows_written"], 0)
        self.assertEqual(invalid.stat().st_size, 0)

    def test_apply_csv_reports_missing_file_to_shell(self):
        report = self.root / "review.csv"
        with report.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["path", "apply_mode", "title_to_write"])
            writer.writerow([self.root / "gone.mp3", "write", "Missing"])
        script = Path(__file__).resolve().parents[1] / "source" / "run_tagging_worker.py"
        run = subprocess.run(
            [sys.executable, str(script), "apply-csv", "--csv", str(report)],
            cwd=self.root, capture_output=True, text=True, timeout=10,
        )
        self.assertIn("rows_errored=1", run.stdout)
        self.assertNotEqual(run.returncode, 0)

    def web_service(self):
        return DownloadJobService(
            job_store=JobStore(self.root / "jobs"),
            event_store=JobEventStore(self.root / "events.jsonl"),
        )

    def web_playlist(self):
        service = self.web_service()
        self.fetcher.get_playlist_obj.return_value = SimpleNamespace(
            title="Mix", videos=[clip(title="Missing"), self.track()],
        )
        # Exercise the default web runner, substituting only a local media source and queue.
        with patch.object(self.download.urlh, "is_accessible", return_value=True), patch(
            "application.download_orchestrator.DownloadOrchestrator", return_value=self.download,
        ):
            job = service.start_url_job(url="https://youtube.com/playlist?list=PLdemo", options=self.opts)
            self.assertTrue(service.wait_for_job(job.job_id, timeout=10))
        detail = service.get_job_detail(job.job_id)
        self.assertEqual(detail.summary.status, "partial")
        self.assertEqual([item.success for item in detail.items], [False, True])
        return detail

    def test_web_playlist_records_saved_results(self):
        self.opts.autotag = False
        detail = self.web_playlist()
        reports = list(self.root.rglob("*.csv"))
        self.assertEqual(len(reports), 1)
        self.assertEqual(Path(detail.summary.results_path), reports[0])
        with reports[0].open(encoding="utf-8", newline="") as handle:
            self.assertEqual(len(list(csv.DictReader(handle))), 2)

    def test_web_playlist_records_real_directory(self):
        self.opts.autotag = False
        detail = self.web_playlist()
        self.assertTrue((self.root / "Mix" / "Example.mp3").is_file())
        self.assertEqual(detail.summary.playlist_dir, str(self.root / "Mix"))

    def test_web_autotag_processes_explicit_metadata(self):
        detail = self.web_playlist()
        path = Path(detail.items[1].output_path)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if self.queue.list_state_files("done"):
                break
            time.sleep(0.1)
        self.assertEqual(len(self.queue.list_state_files("pending")), 0)
        self.assertEqual(EasyID3(path)["title"], ["Incoming"])

    def test_web_worker_updates_partial_report_and_leaves_other_jobs_pending(self):
        other = self.track("earlier.m4a")
        other.title = "Earlier"
        earlier = self.download.download_single(self.opts, self.root, video_obj=other)
        before = earlier.output_path.read_bytes()
        detail = self.web_playlist()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            with Path(detail.summary.results_path).open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            if any(row["tag_state"] == "written" for row in rows):
                break
            time.sleep(0.05)
        self.assertCountEqual([row["download_status"] for row in rows], ["downloaded", "download_failed"])
        written, = [row for row in rows if row["tag_state"] == "written"]
        self.assertEqual(written["written_title"], "Incoming")
        self.assertEqual(self.queue.list_state_files("pending"), [earlier.tagging_package_path])
        self.assertEqual(earlier.output_path.read_bytes(), before)

    def test_web_prepare_only_without_report_keeps_package_pending(self):
        self.opts.save_results = self.opts.autotag = False
        self.opts.prepare_tagging = True
        detail = self.web_playlist()
        self.assertFalse(detail.summary.results_path)
        self.assertFalse(list(self.root.rglob("*.csv")))
        self.assertEqual(len(self.queue.list_state_files("pending")), 1)

    def test_web_restart_does_not_show_dead_job_as_running(self):
        self.web_service().job_store.save_detail(JobDetail(summary=JobSummary(
            job_id="interrupted", status="running", started_at="2026-01-01T00:00:00+00:00",
        )))
        restarted = self.web_service()
        self.assertTrue(restarted.wait_for_job("interrupted", timeout=0))
        self.assertNotEqual(restarted.get_job_summary("interrupted").status, "running")
