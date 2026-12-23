"""Opt-in integrity checks using real files, CLI subprocesses and a local web server."""
import csv
import json
import shutil
import socket
import subprocess
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from mutagen.easyid3 import EasyID3
from mutagen.mp4 import MP4

from tests import qa_release_retest as release
from tests import qa_recovery as qa


class Integrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        release.ReleaseRetest.setUpClass()

    def setUp(self):
        self.case = release.ReleaseRetest()
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        self.fx = self.case.fx
        self.queue = self.fx.queue
        self.worker = self.fx.worker

    def test_duplicates_in_parallel(self):
        for extension in ("mp3", "m4a"):
            with self.subTest(extension=extension):
                self.fx.opts.audio_mp3 = extension == "mp3"
                items = [self.fx.item("Repeat") for _ in range(3)]
                with patch.object(self.fx.jobs, "_start_tagging"):
                    detail = self.fx.web(self.fx.app(items))
                self.assertEqual(len(detail.items), 3)
                paths = [Path(i.tagging_package_path) for i in detail.items]
                self.assertEqual(len(set(paths)), 3)
                media = Path(detail.items[0].output_path)
                self.assertEqual(media.suffix, "." + extension)
                with patch.object(self.worker.tag_writer, "write_candidate",
                                  wraps=self.worker.tag_writer.write_candidate) as writes:
                    with ThreadPoolExecutor(3) as pool:
                        results = list(pool.map(self.worker.process_package_file, paths))
                    writes.assert_called_once()
                self.assertEqual({p.parent.name for p in results}, {"done"})
                rows = qa.rows(detail.summary.results_path)
                self.assertEqual(len(rows), 3)
                self.assertEqual(len({r["job_id"] for r in rows}), 3)
                self.assertTrue(all(r["written_title"] == "Repeat" and r["tag_state"] == "written"
                                    for r in rows))
                actual = EasyID3(media)["title"] if extension == "mp3" else MP4(media)["©nam"]
                self.assertEqual(actual, ["Repeat"])
                qa.decode(media)

    def test_replay_rejects_changed_row_identity(self):
        self.case.blocked_report()
        report = self.case.report
        report.chmod(0o600)
        original, = qa.rows(report)
        for key in ("video_url", "final_output_path"):
            with self.subTest(key=key):
                with report.open("w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(original))
                    writer.writeheader()
                    writer.writerow({**original, key: original[key] + "-different"})
                before = report.read_bytes()
                self.assertEqual(self.case.retry().returncode, 1)
                self.assertEqual(report.read_bytes(), before)
                self.assertEqual(self.case.path.read_bytes(), self.case.written)
                self.assertEqual(self.case.status(), "report update failed")

    def test_retry_rejects_ambiguous_duplicate_job_id(self):
        self.case.blocked_report()
        report = self.case.report
        report.chmod(0o600)
        original, = qa.rows(report)
        # A spreadsheet merge has duplicated an ID. Verify both possible orders.
        conflict = {**original, "video_url": "https://youtu.be/BaW_jenozKc",
                    "source_title": "Preserve this other entry"}
        for matching_last in (False, True):
            with self.subTest(matching_last=matching_last):
                with report.open("w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(original))
                    writer.writeheader()
                    writer.writerows([conflict, original] if matching_last else [original, conflict])
                before = report.read_bytes()
                retry = self.case.retry()
                self.assertEqual((retry.returncode, len(qa.rows(report))), (1, 2), retry.stdout)
                self.assertEqual(report.read_bytes(), before)
                self.assertEqual(self.case.status(), "report update failed")

    def test_retention_while_replay_moves_through_queue(self):
        self.case.blocked_report()
        done, = self.queue.list_state_files("done")
        payload = self.queue.read_package(done)
        payload["lifecycle"]["last_transition_at"] = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
        self.queue.write_package(done, payload)
        self.case.report.chmod(0o600)
        self.queue.requeue_failed_packages(job_id=self.case.tag_id)
        pending, = self.queue.list_state_files("pending")
        self.worker._apply_retention_policy()
        self.assertTrue(done.is_file())
        self.queue.move_package(pending, "processing")
        self.worker._apply_retention_policy()
        self.assertTrue(done.is_file())
        self.worker.process_package_file(pending, resume=True)
        self.assertEqual(qa.rows(self.case.report)[0]["tag_state"], "written")
        self.assertEqual(self.case.path.read_bytes(), self.case.written)
        self.worker._apply_retention_policy()
        self.assertFalse(done.exists())

    def test_interruption_with_mismatched_receipt(self):
        self.case.pending_web("Original")
        save = self.queue.write_package

        def interrupt(path, payload):
            if payload["state"] == "written":
                raise SystemExit("stop after receipt")
            return save(path, payload)

        with patch.object(self.queue, "write_package", side_effect=interrupt):
            with self.assertRaises(SystemExit):
                self.worker.process_package_file(self.case.package)
        before = self.case.path.read_bytes()
        record, = (self.queue.base_dir / "media-identity").glob("*.json")
        data = json.loads(record.read_text())
        data["write_receipt"]["identity"]["session_id"] = "different-session"
        record.write_text(json.dumps(data))
        with patch.object(self.worker.tag_writer, "write_candidate") as write:
            self.worker.process_package_file(self.case.package, resume=True)
            write.assert_not_called()
        self.assertEqual(self.case.status(), "review")
        self.assertEqual(self.case.path.read_bytes(), before)
        self.assertEqual(qa.rows(self.case.report)[0]["tag_state"], "review")

    def test_in_place_copy_during_tagging(self):
        # A file manager copying onto an existing path may keep its inode.
        for moment in ("queued", "before", "after"):
            with self.subTest(moment=moment):
                item = self.fx.item(moment)
                result = self.fx.get(item)
                media = result.output_path
                replacement = self.fx.root / (moment + "-other.mp3")
                subprocess.run([
                    "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=250:d=2",
                    "-metadata", "artist=Curated", "-metadata", "title=Mine", str(replacement)
                ], check=True)
                write = self.worker.tag_writer.write_candidate
                inode = media.stat().st_ino

                def copy_during_processing(*args, **kwargs):
                    if moment == "before":
                        shutil.copyfile(replacement, media)
                    outcome = write(*args, **kwargs)
                    if moment == "after":
                        shutil.copyfile(replacement, media)
                    return outcome

                if moment == "queued":
                    shutil.copyfile(replacement, media)
                with patch.object(self.worker.tag_writer, "write_candidate", side_effect=copy_during_processing):
                    self.worker.process_package_file(result.tagging_package_path)
                self.assertEqual(media.stat().st_ino, inode)
                initial = EasyID3(media)["title"]
                again = self.fx.get(item)
                if again.tagging_package_path:
                    self.worker.process_package_file(again.tagging_package_path)
                self.assertEqual((initial, again.success, EasyID3(media)["title"]), (["Mine"], False, ["Mine"]))
                self.assertEqual(media.read_bytes(), replacement.read_bytes())

    def test_browser_shows_real_review_skip_and_write(self):
        import uvicorn
        from playwright.sync_api import expect, sync_playwright
        from web.api_app import create_app

        self.case.pending_web("Legacy", "Interrupted", "Written")
        detail = self.fx.jobs.get_job_detail(self.case.job)
        legacy, interrupted, written = [Path(i.tagging_package_path) for i in detail.items]
        payload = self.queue.read_package(legacy)
        payload.pop("media_sha256")
        self.queue.write_package(legacy, payload)
        self.worker.process_package_file(legacy)
        with patch("autotagging.runtime_tagging.worker.remember_download", side_effect=SystemExit()):
            with self.assertRaises(SystemExit):
                self.worker.process_package_file(interrupted)
        self.worker.process_package_file(interrupted, resume=True)
        self.worker.process_package_file(written)
        self.assertEqual({r["tag_state"] for r in qa.rows(self.case.report)}, {"review", "skipped", "written"})
        app = create_app(download_job_service=self.fx.jobs)
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(.05)
                self.assertTrue(server.started)
                with sync_playwright() as pw:
                    browser = pw.chromium.launch()
                    page = browser.new_page()
                    page.goto(f"http://127.0.0.1:{sock.getsockname()[1]}/")
                    for _ in range(2):
                        page.locator(".job-card").first.click()
                        entries = page.locator("#job-detail-output .detail-block").nth(1).locator("li")
                        expect(entries).to_have_count(3)
                        for label, status, reason in (
                            ("Legacy", "skipped", "missing original media digest"),
                            ("Interrupted", "review", "Manual review required"),
                            ("Written", "done", "Tags written"),
                        ):
                            row = entries.filter(has_text="OK | " + label)
                            expect(row).to_be_visible()
                            expect(row).to_contain_text("Tagging " + status)
                            expect(row).to_contain_text(reason)
                        page.reload()
                    browser.close()
            finally:
                server.should_exit = True
                thread.join(8)
                self.assertFalse(thread.is_alive())
