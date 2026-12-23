"""Independent follow-ups to the blocker fixes. Run apart from media-stub discovery."""
import csv
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen

from mutagen.easyid3 import EasyID3
from mutagen.mp4 import MP4
from tests import qa_recovery as qa
from tests import qa_retry_http as wire


class ReleaseRetest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as root:
            cls.media = qa.generate(Path(root))

    def setUp(self):
        self.fx = qa.Recovery()
        self.fx.media = self.media
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()
        self.root = self.fx.root
        self.queue = self.fx.queue
        self.worker = self.fx.worker

    def pending_web(self, *names):
        # Keep downloader results and package references, controlling claim timing.
        items = [self.fx.item(name, url=f"https://youtu.be/artist{n:05}") for n, name in enumerate(names)]
        with patch.object(self.fx.jobs, "_start_tagging"):
            detail = self.fx.web(self.fx.app(items))
        self.assertEqual(detail.summary.status, "completed")
        self.assertEqual([i.tagging_status for i in detail.items], ["pending"] * len(names))
        self.job = detail.summary.job_id
        self.report = Path(detail.summary.results_path)
        self.path = Path(detail.items[0].output_path)
        self.package = Path(detail.items[0].tagging_package_path)
        self.tag_id = self.queue.read_package(self.package)["job_id"]

    def status(self):
        return self.fx.jobs.get_job_detail(self.job).items[0].tagging_status

    def blocked_report(self):
        if os.name != "posix" or os.geteuid() == 0:
            self.skipTest("requires non-root POSIX user")
        self.pending_web("Song")
        original = self.report.read_bytes()
        self.report.chmod(0o400)
        self.worker.process_package_file(self.package)
        self.assertEqual(self.report.read_bytes(), original)
        self.assertEqual(EasyID3(self.path)["title"], ["Song"])
        self.assertEqual(self.status(), "report update failed")
        self.written = self.path.read_bytes()

    def retry(self):
        return subprocess.run([
            sys.executable, "source/run_tagging_worker.py", "retry-run",
            "--queue-dir", str(self.queue.base_dir), "--job-id", self.tag_id,
        ], capture_output=True, text=True, timeout=15)

    def test_cli_retry_after_access_restored(self):
        self.blocked_report()
        self.report.chmod(0o600)
        retry = self.retry()
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(self.status(), "done")
        self.assertFalse(self.queue.list_state_files("failed"))
        row, = qa.rows(self.report)
        self.assertEqual((row["job_id"], row["tag_state"], row["written_title"]),
                         (self.tag_id, "written", "Song"))
        self.assertEqual(self.path.read_bytes(), self.written)

    def test_retry_while_still_read_only_fails_in_shell(self):
        self.blocked_report()
        retry = self.retry()
        self.assertEqual(self.status(), "report update failed")
        self.assertEqual(self.path.read_bytes(), self.written)
        self.assertNotEqual(retry.returncode, 0, retry.stdout)

    def test_retry_preserves_replacement_csv(self):
        self.blocked_report()
        other = self.root / "other.csv"
        before = b"catalogue_number,notes\nX029,Keep this entry\n"
        other.write_bytes(before)
        other.replace(self.report)
        self.retry()
        self.assertEqual(self.path.read_bytes(), self.written)
        self.assertEqual(self.report.read_bytes(), before)
        self.assertEqual(self.status(), "report update failed")

    def test_retry_preserves_other_valid_results_report(self):
        self.blocked_report()
        other = self.root / "other.csv"
        qa.stress_row((other, 7, False))
        before = other.read_bytes()
        other.replace(self.report)
        self.assertNotEqual(self.retry().returncode, 0)
        self.assertEqual(self.report.read_bytes(), before)
        self.assertEqual(self.path.read_bytes(), self.written)
        self.assertEqual(self.status(), "report update failed")

    def test_mixed_report_retries_propagate_failure(self):
        self.pending_web("One", "Two")
        with patch.object(self.worker.results_report, "update_from_package", side_effect=PermissionError()):
            for package in self.queue.list_state_files("pending"):
                self.worker.process_package_file(package)
        first, second = qa.rows(self.report)
        with self.report.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(first))
            writer.writeheader()
            writer.writerow(first)
        session = self.queue.list_state_payloads("failed")[0]["session_id"]
        retry = subprocess.run([
            sys.executable, "source/run_tagging_worker.py", "retry-run", "--queue-dir", str(self.queue.base_dir),
            "--session-id", session,
        ], capture_output=True, text=True, timeout=15)
        self.assertEqual(retry.returncode, 1, retry.stderr)
        row, = qa.rows(self.report)
        self.assertEqual(row["tag_state"], "written")
        marker, = self.queue.list_state_payloads("failed")
        self.assertEqual(marker["job_id"], second["job_id"])

    def test_report_retry_after_done_retention(self):
        self.blocked_report()
        # Age only the saved result past the 7-day limit. Its retry marker
        # stays within the 30-day failed-package retention window.
        done, = self.queue.list_state_files("done")
        payload = self.queue.read_package(done)
        payload["lifecycle"]["last_transition_at"] = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
        self.queue.write_package(done, payload)
        self.worker.idle_timeout = 0
        self.worker.run_until_idle()
        self.report.chmod(0o600)
        self.retry()
        self.assertEqual(self.path.read_bytes(), self.written)
        self.assertEqual(qa.rows(self.report)[0]["tag_state"], "written")

    def test_identical_playlist_entries_share_tag_outcome(self):
        detail = self.fx.web(self.fx.app([self.fx.item(), self.fx.item()]))
        for _ in range(80):
            current = self.fx.jobs.get_job_detail(detail.summary.job_id)
            if all(item.tagging_status not in ("pending", "processing") for item in current.items):
                break
            time.sleep(.05)
        self.assertEqual(len(current.items), 2)
        self.assertEqual(EasyID3(current.items[0].output_path)["title"], ["Song"])
        rows = qa.rows(detail.summary.results_path)
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["download_status"] for row in rows}, {"downloaded"})
        self.assertIn("written", [row["tag_state"] for row in rows])
        self.assertNotIn("failed", [row["tag_state"] for row in rows])
        self.assertFalse(self.queue.list_state_files("failed"))

    def test_optional_caption_timeout_keeps_explicit_music_metadata(self):
        class NoCaptions(SimpleNamespace):
            @property
            def captions(self):
                raise TimeoutError("watch page did not respond")

        item = NoCaptions(**vars(self.fx.item()))
        detail = self.fx.web(self.fx.app([item]))
        self.assertEqual(detail.summary.status, "completed")
        qa.decode(Path(detail.items[0].output_path))
        for _ in range(80):
            row, = qa.rows(detail.summary.results_path)
            if row["tag_state"]:
                break
            time.sleep(.05)
        self.assertEqual(row["tag_state"], "written")
        self.assertEqual(EasyID3(detail.items[0].output_path)["title"], ["Song"])

    def test_interruption_after_tag_write_before_queue_save(self):
        self.pending_web("Song")
        persist = self.queue.write_package

        def stop_before_save(path, payload):
            if payload["state"] == "written":
                raise SystemExit("simulate process exit before saving outcome")
            return persist(path, payload)

        with patch.object(self.queue, "write_package", side_effect=stop_before_save):
            with self.assertRaises(SystemExit):
                self.worker.process_package_file(self.package)
        self.assertEqual(self.status(), "processing")
        self.assertEqual(EasyID3(self.path)["title"], ["Song"])
        before = self.path.read_bytes()
        restarted = qa.DownloadJobService(
            job_store=self.fx.jobs.job_store, event_store=self.fx.jobs.event_store,
        )
        for _ in range(80):
            status = restarted.get_job_detail(self.job).items[0].tagging_status
            if status in ("done", "written", "failed", "review"):
                break
            time.sleep(.05)
        self.assertEqual(self.path.read_bytes(), before)
        row, = qa.rows(self.report)
        self.assertIn(row["tag_state"], ("written", "review"), row["tag_reason"])

    def test_ambiguous_interruption_requires_review_without_rewriting(self):
        self.pending_web("Song")
        with patch("autotagging.runtime_tagging.worker.remember_download", side_effect=SystemExit()):
            with self.assertRaises(SystemExit):
                self.worker.process_package_file(self.package)
        before = self.path.read_bytes()
        with patch.object(self.worker.tag_writer, "write_candidate") as write:
            self.worker.process_package_file(self.package, resume=True)
            write.assert_not_called()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(qa.rows(self.report)[0]["tag_state"], "review")
        item = self.fx.jobs.get_job_detail(self.job).items[0]
        self.assertEqual(item.tagging_status, "review")
        self.assertIn("review", item.tagging_reason)

    def test_m4a_repeated_recording_is_written_once(self):
        self.fx.opts.audio_mp3 = False
        self.pending_web("Song")
        # A second occurrence uses the same source, destination and tagging session.
        duplicate = self.queue.read_package(self.package)
        duplicate["job_id"] = "another-occurrence"
        other = self.package.with_name("another-occurrence.json")
        self.queue.write_package(other, duplicate)
        with patch.object(self.worker.tag_writer, "write_candidate",
                          wraps=self.worker.tag_writer.write_candidate) as write:
            self.worker.process_package_file(self.package)
            self.worker.process_package_file(other)
            write.assert_called_once()
        self.assertEqual(MP4(self.path)["©nam"], ["Song"])
        self.assertEqual([r["tag_state"] for r in qa.rows(self.report)], ["written", "written"])
        qa.decode(self.path)

    def test_replace_during_tagging(self):
        for when in ("before write", "after write"):
            with self.subTest(when=when):
                item = self.fx.item(when)
                result = self.fx.get(item)
                path = result.output_path
                replacement = self.root / "curated.mp3"
                subprocess.run([
                    "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=250:d=2",
                    "-metadata", "artist=Curated", "-metadata", "title=Mine", str(replacement)
                ], check=True)
                before = replacement.read_bytes()
                write = self.worker.tag_writer.write_candidate

                def replace_at_boundary(*args, **kwargs):
                    if when == "before write":
                        replacement.replace(path)
                    outcome = write(*args, **kwargs)
                    if when == "after write":
                        replacement.replace(path)
                    return outcome

                with patch.object(self.worker.tag_writer, "write_candidate", side_effect=replace_at_boundary):
                    self.worker.process_package_file(result.tagging_package_path)
                initial = EasyID3(path)["title"]
                duplicate = self.fx.get(item)
                if duplicate.tagging_package_path:
                    self.worker.process_package_file(duplicate.tagging_package_path)
                self.assertEqual((initial, duplicate.success, EasyID3(path)["title"]),
                                 (["Mine"], False, ["Mine"]))
                self.assertEqual(path.read_bytes(), before)

    def test_skipped_legacy_item_has_visible_review_status(self):
        self.pending_web("Song")
        legacy = self.queue.read_package(self.package)
        legacy.pop("media_sha256")
        self.queue.write_package(self.package, legacy)
        before = self.path.read_bytes()
        self.worker.process_package_file(self.package)
        self.assertEqual(self.path.read_bytes(), before)
        done, = self.queue.list_state_payloads("done")
        self.assertIn("manual review", done["write_result"]["status"])
        self.assertEqual(qa.rows(self.report)[0]["tag_state"], "skipped")
        self.assertRegex(self.status(), "skipped|review")

    def test_failure_after_writing_temporary_csv(self):
        self.pending_web("Song")
        before = self.report.read_bytes()
        replace = Path.replace

        def deny(path, target):
            if target == self.report:
                raise PermissionError("destination busy")
            return replace(path, target)

        with patch.object(Path, "replace", deny):
            self.worker.process_package_file(self.package)
        self.assertEqual(self.report.read_bytes(), before)
        self.assertFalse(list(self.report.parent.glob("*.tmp")))
        self.assertEqual(self.status(), "report update failed")
        self.assertEqual(self.retry().returncode, 0)
        self.assertEqual(qa.rows(self.report)[0]["written_title"], "Song")

    def test_short_second_range_restarts_or_exhausts(self):
        # Extend a valid M4A with an ISO BMFF free-space box. The first
        # range is complete, the second loses its last byte on faulty URLs.
        block = 9 * 1024 * 1024
        data = self.media["a"] + block.to_bytes(4, "big") + b"free" + bytes(block - 8)
        client = wire.TransferChecks()
        client.media = {"a": data}
        for plan, success in ((["partial", 200], True), (["partial"] * 3, False)):
            spans = []

            class Origin(wire.Origin):
                def do_GET(handler):
                    query = parse_qs(urlsplit(handler.path).query)
                    n = int(query["attempt"][0])
                    span = query["range"][0]
                    start, end = map(int, span.split("-"))
                    spans.append((n, start, end))
                    handler.server.requests.append((n, "a", span, time.monotonic()))
                    chunk = data[start:end + 1]
                    handler.send_response(200)
                    handler.send_header("Content-Length", str(len(chunk)))
                    handler.end_headers()
                    if start and plan[n - 1] == "partial":
                        chunk = chunk[:-1]
                    handler.wfile.write(chunk)

            with self.subTest(plan=plan), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(wire, "Origin", Origin):
                client.exercise(Path(tmp), "short second range", plan, success)
                self.assertEqual(Counter(n for n, _, _ in spans), {n: 2 for n in range(1, len(plan) + 1)})
                self.assertEqual([(a, b) for _, a, b in spans],
                                 [(0, block - 1), (block, len(data) - 1)] * len(plan))

    def test_restart_with_standalone_worker_holding_claim(self):
        self.pending_web("One", "Two")
        other = self.fx.get(self.fx.item("Unrelated"))
        before = other.output_path.read_bytes()
        claimed, release = threading.Event(), threading.Event()
        write = self.worker._maybe_write_tags

        def pause(payload):
            claimed.set()
            if not release.wait(25):
                raise TimeoutError("test synchronization")
            return write(payload)

        def fetch_status():
            port = (self.root / "port").read_text()
            with urlopen(f"http://127.0.0.1:{port}/api/jobs/{self.job}", timeout=2) as response:
                return [item["tagging_status"] for item in json.load(response)["items"]]

        # The existing server fixture skips its own pause when this flag exists.
        (self.root / "in-worker").touch()
        with ThreadPoolExecutor(1) as pool, patch.object(self.worker, "_maybe_write_tags", pause):
            owner = pool.submit(self.worker.process_package_file, self.package)
            self.assertTrue(claimed.wait(5))
            proc = subprocess.Popen([sys.executable, "-m", "tests.qa_web_shutdown", str(self.root)])
            try:
                for _ in range(120):
                    try:
                        statuses = fetch_status()
                        break
                    except OSError:
                        time.sleep(.1)
                else:
                    self.fail("web restart did not serve job detail")
                self.assertEqual(statuses[0], "processing")
                release.set()
                owner.result(timeout=5)
                for _ in range(80):
                    statuses = fetch_status()
                    if statuses == ["done", "done"]:
                        break
                    time.sleep(.1)
                self.assertEqual(statuses, ["done", "done"])
                self.assertEqual(len(self.queue.list_state_files("done")), 2)
                self.assertEqual(self.queue.list_state_files("pending"), [other.tagging_package_path])
                self.assertFalse(self.queue.list_state_files("failed"))
                self.assertEqual(other.output_path.read_bytes(), before)
                self.assertCountEqual([row["written_title"] for row in qa.rows(self.report)], ["One", "Two"])
                for payload in self.queue.list_state_payloads("done"):
                    self.assertEqual(EasyID3(payload["final_output_path"])["title"], [payload["source"]["title"]])
            finally:
                release.set()
                (self.root / "stop").touch()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                    proc.wait(timeout=5)
                    raise
