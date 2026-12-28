"""Opt-in candidate checks on generated files. No live lookups."""
import csv
import multiprocessing
import os
import shutil
import unittest
from unittest.mock import Mock, patch

from mutagen.easyid3 import EasyID3

from tests import qa_release_retest as release
from tests import qa_recovery as qa
from autotagging.runtime_tagging import media_identity as identity


def stop_with_displaced_original(queue, package):
    worker = qa.TaggingWorker(queue_store=qa.TaggingQueueStore(queue), musicbrainz_enricher=Mock())
    with patch.object(identity, "_install_if_absent", side_effect=lambda *args: os._exit(73)):
        worker.process_package_file(package)


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        release.ReleaseRetest.setUpClass()

    def setUp(self):
        self.case = c = release.ReleaseRetest()
        self.addCleanup(c.doCleanups)
        c.setUp()
        c.pending_web("Song")
        self.original = c.path.read_bytes()

    def successful_retry(self):
        c = self.case
        retry = c.retry()
        self.assertEqual(retry.returncode, 0, (retry.stdout, retry.stderr))
        self.assertFalse(c.queue.list_state_files("failed"))
        row, = qa.rows(c.report)
        self.assertEqual((row["job_id"], row["tag_state"], row["written_title"]),
                         (c.tag_id, "written", "Song"))
        self.assertEqual(EasyID3(c.path)["title"], ["Song"])
        qa.decode(c.path)


class Replay(Fixture):
    def test_conflict_repair_and_retry(self):
        c = self.case
        with patch.object(c.worker.results_report, "update_from_package",
                          side_effect=PermissionError("report unavailable")):
            c.worker.process_package_file(c.package)
        self.assertEqual(c.status(), "report update failed")
        written = c.path.read_bytes(), c.path.stat().st_mtime_ns
        clean = c.report.read_bytes()
        original, = qa.rows(c.report)
        conflict = {**original, "video_url": "https://youtu.be/BaW_jenozKc"}
        for pair in ((conflict, original), (original, conflict), (original, original)):
            with c.report.open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=list(original))
                writer.writeheader()
                writer.writerows(pair)
            before = c.report.read_bytes()
            retry = c.retry()
            self.assertEqual(retry.returncode, 1, (retry.stdout, retry.stderr))
            self.assertEqual(c.report.read_bytes(), before)
            marker, = c.queue.list_state_files("failed")
            self.assertTrue(c.queue.read_package(marker)["report_only"])
            self.assertEqual((c.path.read_bytes(), c.path.stat().st_mtime_ns), written)
        c.report.write_bytes(clean)
        self.successful_retry()
        self.assertEqual((c.path.read_bytes(), c.path.stat().st_mtime_ns), written)


class Publication(Fixture):
    def test_kill_restore_and_retry(self):
        c = self.case
        child = multiprocessing.get_context("spawn").Process(
            target=stop_with_displaced_original, args=(c.queue.base_dir, c.package))
        child.start()
        child.join(20)
        if child.is_alive():
            child.kill()
            child.join()
        self.assertEqual(child.exitcode, 73)
        self.assertFalse(c.path.exists())
        backup, = c.path.parent.glob(".ytripper-*/" + c.path.name)
        self.assertEqual(backup.read_bytes(), self.original)
        result = c.worker.process_package_file(c.package, resume=True)
        self.assertEqual(result.parent.name, "failed")
        self.assertFalse(c.path.exists())
        self.assertEqual(backup.read_bytes(), self.original)
        shutil.copyfile(backup, c.path)
        self.successful_retry()
        self.assertEqual(backup.read_bytes(), self.original)

    @unittest.skipUnless(os.name == "nt", "requires native Windows sharing modes")
    def test_open_handle_release_and_retry(self):
        c = self.case
        with c.path.open("rb") as reader:
            result = c.worker.process_package_file(c.package)
            self.assertEqual(result.parent.name, "failed")
            self.assertEqual(reader.read(), self.original)
            self.assertEqual(c.path.read_bytes(), self.original)
            self.assertFalse(list(c.path.parent.glob(".ytripper-*")))
            self.assertEqual(qa.rows(c.report)[0]["tag_state"], "failed")
        self.successful_retry()

    def test_receipt_unavailable(self):
        c = self.case
        with patch("autotagging.runtime_tagging.worker.remember_download",
                   side_effect=OSError("storage full")):
            result = c.worker.process_package_file(c.package)
        payload = c.queue.read_package(result)
        self.assertEqual((payload["state"], c.status()), ("review", "review"))
        self.assertEqual(qa.rows(c.report)[0]["tag_state"], "review")
        self.assertEqual(EasyID3(c.path)["title"], ["Song"])
        with self.assertRaises(ValueError):
            identity.verified_digest(c.queue.base_dir, c.path, payload["source"]["url"])

    def test_failed_install_restores_and_retries(self):
        c = self.case
        install = identity._install_if_absent

        def fail_edit(source, dest):
            if source.name != c.path.name:
                raise PermissionError("install denied")
            install(source, dest)

        with patch.object(identity, "_install_if_absent", side_effect=fail_edit):
            result = c.worker.process_package_file(c.package)
        self.assertEqual(result.parent.name, "failed")
        self.assertEqual(c.path.read_bytes(), self.original)
        self.assertFalse(list(c.path.parent.glob(".ytripper-*")))
        self.successful_retry()


def open_editor(path):
    if os.name != "nt":
        return path.open("r+b")
    # Simulate an editor which permits rename while retaining write access.
    import ctypes
    from ctypes import wintypes
    import msvcrt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.restype = wintypes.HANDLE
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    # GENERIC_READ | GENERIC_WRITE, share read/write/delete, OPEN_EXISTING
    handle = create(str(path), 0xC0000000, 7, None, 3, 0, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDWR | os.O_BINARY)
    except OSError:
        kernel.CloseHandle(wintypes.HANDLE(handle))
        raise
    return os.fdopen(fd, "r+b")


class PublicationBoundaries(Fixture):
    def assert_original_recoverable(self):
        path = self.case.path
        candidates = [path, *path.parent.glob(".ytripper-*/" + path.name)]
        sizes = {str(p.relative_to(path.parent)): p.stat().st_size for p in candidates if p.exists()}
        self.assertTrue(any(p.is_file() and p.read_bytes() == self.original for p in candidates),
                        f"Lost {len(self.original)} original bytes. Remaining copies: {sizes}")

    def test_stage_truncated_before_install(self):
        c = self.case
        install = identity._install_if_absent

        def truncate_stage(source, dest):
            if source.name != c.path.name:
                source.write_bytes(b"")
            install(source, dest)

        with patch.object(identity, "_install_if_absent", side_effect=truncate_stage):
            final = c.worker.process_package_file(c.package)
        self.assertEqual(final.parent.name, "failed")
        self.assertEqual(qa.rows(c.report)[0]["tag_state"], "failed")
        self.assert_original_recoverable()

    def test_old_handle_before_last_backup_check(self):
        self.old_handle_edit(late=False)

    def test_old_handle_after_last_backup_check(self):
        self.old_handle_edit(late=True)

    def old_handle_edit(self, late):
        c = self.case
        digest = identity.media_digest
        other = c.root / "editor.mp3"
        shutil.copyfile(c.path, other)
        tags = EasyID3(other)
        tags["title"] = "External edit"
        tags.save()
        qa.decode(other)
        edited = other.read_bytes()
        other.unlink()
        with open_editor(c.path) as editor:
            def at_check(backup):
                if backup.name != c.path.name or backup.parent == c.path.parent or not c.path.exists():
                    return digest(backup)
                if late:
                    result = digest(backup)
                editor.seek(0)
                editor.write(edited)
                editor.truncate()
                editor.flush()
                os.fsync(editor.fileno())
                return result if late else digest(backup)

            with patch.object(identity, "media_digest", side_effect=at_check):
                final = c.worker.process_package_file(c.package)
            editor.seek(0)
            self.assertEqual(editor.read(), edited)
        paths = [c.path, *c.path.parent.glob(".ytripper-*/" + c.path.name)]
        self.assertTrue(any(p.read_bytes() == edited for p in paths),
                        f"Lost flushed external edit. Package {final.parent.name}, CSV {qa.rows(c.report)[0]['tag_state']}")
        self.assertEqual(final.parent.name, "failed")


class FirstReportUpdate(Fixture):
    def test_changed_url_before_first_update(self):
        self.check_identity(video_url="https://youtu.be/BaW_jenozKc")

    def test_changed_path_before_first_update(self):
        self.check_identity(final_output_path=str(self.case.path.with_name("Other.mp3")))

    def check_identity(self, **changes):
        c = self.case
        original, = qa.rows(c.report)
        with c.report.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(original))
            writer.writeheader()
            writer.writerow({**original, **changes})
        before = c.report.read_bytes()
        c.worker.process_package_file(c.package)
        self.assertEqual(EasyID3(c.path)["title"], ["Song"])
        self.assertEqual(c.report.read_bytes(), before, f"Job status: {c.status()}")
        self.assertEqual(c.status(), "report update failed")
        marker, = c.queue.list_state_files("failed")
        self.assertTrue(c.queue.read_package(marker)["report_only"])
