"""Opt-in recovery, late-save and report tests against the unchanged 226c134 fixture."""
import csv
import json
import multiprocessing
import os
import shutil
from pathlib import Path
from unittest.mock import Mock, patch

from mutagen.easyid3 import EasyID3

from tests import qa_candidate_media as baseline
from tests import qa_recovery as qa
from autotagging.runtime_tagging import media_identity as identity


def process(queue, package, stop):
    worker = qa.TaggingWorker(queue_store=qa.TaggingQueueStore(queue), musicbrainz_enricher=Mock())
    install = identity._install_if_absent

    def installing(source, target):
        install(source, target)
        if stop == "installed" and target.name == "Song.mp3":
            os._exit(74)
        if stop == "retained" and target.name == "media.original":
            os._exit(75)

    with patch.object(identity, "_install_if_absent", side_effect=installing):
        worker.process_package_file(package)


class Media(baseline.Fixture):
    def checked_worker(self, stop=None):
        c = self.case
        child = multiprocessing.get_context("spawn").Process(
            target=process, args=(c.queue.base_dir, c.package, stop))
        child.start()
        child.join(25)
        if child.is_alive():
            child.kill()
            child.join()
        self.assertEqual(child.exitcode, {None: 0, "installed": 74, "retained": 75}[stop])

    def external(self):
        path = self.case.root / "other.mp3"
        shutil.copyfile(self.case.path, path)
        tags = EasyID3(path)
        tags["title"] = "Editor saved"
        tags.save()
        qa.decode(path)
        return path

    def interrupt(self, moment, filename):
        c = self.case
        self.checked_worker(moment)
        backup, = c.path.parent.glob(".ytripper-*/" + filename)
        self.assertEqual(backup.read_bytes(), self.original)
        before = c.path.read_bytes(), c.path.stat().st_mtime_ns
        with patch.object(c.worker.tag_writer, "write_candidate") as write:
            result = c.worker.process_package_file(c.package, resume=True)
            write.assert_not_called()
        self.assertEqual(c.queue.read_package(result)["state"], "review")
        self.assertEqual(qa.rows(c.report)[0]["tag_state"], "review")
        self.assertEqual((c.path.read_bytes(), c.path.stat().st_mtime_ns), before)
        self.assertEqual(backup.read_bytes(), self.original)
        qa.decode(c.path)


class Installed(Media):
    def test_interruption_after_install(self):
        self.interrupt("installed", "Song.mp3")

    def test_truncate_after_install(self):
        self.verify_failed_install(replace=False)

    def test_replace_after_install(self):
        self.verify_failed_install(replace=True)

    def verify_failed_install(self, replace):
        c = self.case
        install = identity._install_if_absent
        other = self.external()
        expected = other.read_bytes() if replace else b""
        record, = (c.queue.base_dir / "media-identity").glob("*.json")
        before = record.read_bytes()

        def damage(source, target):
            install(source, target)
            if target == c.path:
                if replace:
                    other.replace(target)
                else:
                    target.write_bytes(b"")

        with patch.object(identity, "_install_if_absent", side_effect=damage):
            final = c.worker.process_package_file(c.package)
        self.assertEqual(final.parent.name, "failed")
        self.assertEqual(qa.rows(c.report)[0]["tag_state"], "failed")
        self.assertEqual(c.path.read_bytes(), expected)
        self.assertEqual(record.read_bytes(), before)
        backup, = c.path.parent.glob(".ytripper-*/Song.mp3")
        self.assertEqual(backup.read_bytes(), self.original)
        self.assertIn(str(backup), " ".join(c.queue.read_package(final)["errors"]))
        aside = c.root / "preserved.mp3"
        c.path.rename(aside)
        shutil.copyfile(backup, c.path)
        self.successful_retry()
        self.assertEqual(aside.read_bytes(), expected)
        self.assertEqual(backup.read_bytes(), self.original)


class Retained(Media):
    def test_interruption_after_retention_before_receipt(self):
        self.interrupt("retained", "media.original")

    def test_delete_sharing_save_after_worker_process_exit(self):
        c = self.case
        other = self.external()
        edited = other.read_bytes()
        other.unlink()
        with baseline.open_editor(c.path) as editor:
            self.checked_worker()
            self.assertEqual(c.status(), "done")
            final, = c.queue.list_state_files("done")
            result = c.queue.read_package(final)["write_result"]
            backup = Path(result["recovery_path"])
            self.assertEqual(backup.name, "media.original")
            self.assertEqual(backup.read_bytes(), self.original)
            self.assertTrue(os.path.samestat(backup.stat(), os.fstat(editor.fileno())))
            record, = (c.queue.base_dir / "media-identity").glob("*.json")
            self.assertEqual(json.loads(record.read_bytes())["write_receipt"]["result"], result)
            before = c.path.read_bytes(), c.report.read_bytes(), record.read_bytes()
            editor.seek(0)
            editor.write(edited)
            editor.truncate()
            editor.flush()
            os.fsync(editor.fileno())
        self.assertEqual(c.status(), "done")
        self.assertEqual((c.path.read_bytes(), c.report.read_bytes(), record.read_bytes()), before)
        self.assertEqual(qa.rows(c.report)[0]["tag_state"], "written")
        self.assertEqual(EasyID3(c.path)["title"], ["Song"])
        self.assertEqual(backup.read_bytes(), edited)
        self.assertEqual(EasyID3(backup)["title"], ["Editor saved"])
        qa.decode(backup)
        qa.decode(c.path)
        self.assertIn(final, c.queue.apply_retention_policy(done_max_count=0)["done"])
        self.assertEqual(backup.read_bytes(), edited)

    def test_duplicate_then_new_session(self):
        c = self.case
        data = c.queue.read_package(c.package)
        first = c.worker.process_package_file(c.package)
        recovery = Path(c.queue.read_package(first)["write_result"]["recovery_path"])
        self.assertEqual(recovery.read_bytes(), self.original)
        data["job_id"] = "second-occurrence"
        second = c.package.with_name("second-occurrence.json")
        c.queue.write_package(second, data)
        with patch.object(c.worker.tag_writer, "write_candidate") as write:
            done = c.worker.process_package_file(second)
            write.assert_not_called()
        self.assertEqual(c.queue.read_package(done)["write_result"]["recovery_path"], str(recovery))
        self.assertEqual(list(c.path.parent.glob(".ytripper-*/media.original")), [recovery])
        before = c.path.read_bytes()
        data.update(job_id="another-session", session_id="new", media_sha256=identity.media_digest(c.path))
        third = c.package.with_name("another-session.json")
        c.queue.write_package(third, data)
        done = c.worker.process_package_file(third)
        newer = Path(c.queue.read_package(done)["write_result"]["recovery_path"])
        self.assertNotEqual(newer, recovery)
        self.assertEqual(newer.read_bytes(), before)
        self.assertEqual(recovery.read_bytes(), self.original)
        self.assertEqual(len(list(c.path.parent.glob(".ytripper-*/media.original"))), 2)


class ReportRepair(baseline.Fixture):
    def test_url(self):
        self.repair(video_url="https://youtu.be/BaW_jenozKc")

    def test_output_path(self):
        self.repair(final_output_path=str(self.case.path.with_name("not-this.mp3")))

    def repair(self, **changes):
        c = self.case
        seeded = c.report.read_bytes()
        original, = qa.rows(c.report)
        with c.report.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(original))
            writer.writeheader()
            writer.writerow({**original, **changes})
        conflict = c.report.read_bytes()
        c.worker.process_package_file(c.package)
        self.assertEqual(c.report.read_bytes(), conflict)
        self.assertEqual(c.status(), "report update failed")
        self.assertEqual(EasyID3(c.path)["title"], ["Song"])
        before = c.path.read_bytes(), c.path.stat().st_mtime_ns
        result = c.retry()
        self.assertEqual(result.returncode, 1, (result.stdout, result.stderr))
        self.assertEqual(c.report.read_bytes(), conflict)
        marker, = c.queue.list_state_files("failed")
        self.assertTrue(c.queue.read_package(marker)["report_only"])
        self.assertEqual((c.path.read_bytes(), c.path.stat().st_mtime_ns), before)
        c.report.write_bytes(seeded)
        self.successful_retry()
        self.assertEqual((c.path.read_bytes(), c.path.stat().st_mtime_ns), before)
        row, = qa.rows(c.report)
        for key in ("job_id", "video_url", "final_output_path"):
            self.assertEqual(row[key], original[key])

class UntaggedConflict(baseline.Fixture):
    def test_unrelated_untagged_row_at_same_path_survives(self):
        # A replaced report may contain a different, untagged download at the same path.
        c = self.case
        other_csv = c.root / "other.csv"
        download = qa.DownloadResult(success=True, errors=[], video_title="Another source",
                                     video_url="https://youtu.be/BaW_jenozKc", output_path=c.path)
        qa.TaggingResultsReport().upsert_download_results([download], report_path=other_csv)
        other, = qa.rows(other_csv)
        self.assertFalse(other["job_id"])
        other_csv.replace(c.report)
        c.worker.process_package_file(c.package)
        self.assertEqual(EasyID3(c.path)["title"], ["Song"])
        self.assertIn(other, qa.rows(c.report), f"Conflicting untagged row lost. Status {c.status()}")


class Storage(baseline.Fixture):
    def test_repeat_download_across_sessions(self):
        c = self.case
        item = c.fx.item("Repeat")
        sessions = set()
        copies = {}
        with patch.object(c.worker.tag_writer, "write_candidate",
                          wraps=c.worker.tag_writer.write_candidate) as writes:
            for _ in range(3):
                result = c.fx.get(item)
                self.assertTrue(result.success)
                sessions.add(result.tagging_session_id)
                before = result.output_path.read_bytes()
                count = writes.call_count
                done = c.worker.process_package_file(result.tagging_package_path)
                path = Path(c.queue.read_package(done)["write_result"]["recovery_path"])
                if writes.call_count > count:
                    self.assertNotIn(path, copies)
                    copies[path] = before
                self.assertIn(path, copies)
                self.assertEqual(len(list(c.root.glob(".ytripper-*/media.original"))), writes.call_count)
        self.assertEqual(len(sessions), 3)
        self.assertEqual(item.streams[0].download.call_count, 1)
        qa.decode(result.output_path)
        for path, data in copies.items():
            self.assertEqual(path.read_bytes(), data)
        print(f"Three sessions, one transfer, {writes.call_count} rewrites, "
              f"{len(copies)} backups totaling {sum(map(len, copies.values()))} bytes, "
              f"{result.output_path.stat().st_size} published bytes")


class MatchingUntagged(baseline.Fixture):
    def test_same_url_and_path_can_be_claimed(self):
        c = self.case
        original, = qa.rows(c.report)
        other = c.root / "other.csv"
        download = qa.DownloadResult(success=True, errors=[], video_title="Song",
                                     video_url=original["video_url"], output_path=c.path)
        qa.TaggingResultsReport().upsert_download_results([download], report_path=other)
        other.replace(c.report)
        c.worker.process_package_file(c.package)
        row, = qa.rows(c.report)
        self.assertEqual((row["job_id"], row["tag_state"]), (c.tag_id, "written"))
