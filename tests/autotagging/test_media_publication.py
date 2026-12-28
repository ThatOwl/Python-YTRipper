import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "source"))

from autotagging.core.tag_writer import TagWriteResult
from autotagging.runtime_tagging.media_identity import media_digest, remember_download, verified_digest
from autotagging.runtime_tagging.package_builder import TaggingQueueStore
from autotagging.runtime_tagging.worker import TaggingWorker


class MediaPublication(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "song.mp3"
        self.path.write_bytes(b"input")
        self.queue = self.root / "queue"
        self.writer = Mock()
        self.worker = TaggingWorker(queue_store=TaggingQueueStore(base_dir=self.queue),
                                    tag_writer=self.writer)
        self.payload = dict(job_id="id", session_id="session", source={"url": "url"},
                            requested_actions=["autotag"], final_output_path=str(self.path),
                            media_sha256=media_digest(self.path),
                            resolved_tags={"title": "Title", "write_allowed": True})
        remember_download(self.queue, self.path, "url", self.payload["media_sha256"])
        self.writer.write_candidate.side_effect = self.write

    def write(self, handle, candidate):
        self.assertEqual(Path(handle.name).suffix, ".mp3")
        handle.write(b"tagged")
        handle.flush()
        return TagWriteResult(True, "ok", ["title"])

    def test_external_copy_survives_and_cannot_be_reused(self):
        for moment in ("queued", "before", "after"):
            with self.subTest(moment=moment):
                self.path.write_bytes(b"input")

                def edit(handle, candidate):
                    if moment == "before":
                        self.path.write_bytes(b"external")
                    result = self.write(handle, candidate)
                    if moment == "after":
                        self.path.write_bytes(b"external")
                    return result

                if moment == "queued":
                    self.path.write_bytes(b"external")
                self.writer.write_candidate.side_effect = edit
                with self.assertRaises(ValueError):
                    self.worker._maybe_write_tags(self.payload.copy())
                self.assertEqual(self.path.read_bytes(), b"external")
                with self.assertRaises(ValueError):
                    verified_digest(self.queue, self.path, "url")
                self.assertEqual(set(self.root.iterdir()), {self.queue, self.path})

    def test_receipt_failure_requires_review(self):
        with patch("autotagging.runtime_tagging.worker.remember_download", side_effect=OSError("full")):
            result, state = self.worker._maybe_write_tags(self.payload)
        self.assertEqual(state, "review")
        self.assertFalse(result["write_result"]["success"])
        self.assertEqual(self.path.read_bytes(), b"tagged")
        with self.assertRaises(ValueError):
            verified_digest(self.queue, self.path, "url")

    def test_reject_links_and_read_only_input(self):
        alias = self.root / "other.mp3"
        os.link(self.path, alias)
        with self.assertRaises(ValueError):
            self.worker._maybe_write_tags(self.payload)
        alias.unlink()
        self.path.chmod(0o400)
        try:
            if not os.access(self.path, os.W_OK):
                with self.assertRaises(PermissionError):
                    self.worker._maybe_write_tags(self.payload)
        finally:
            self.path.chmod(0o600)
        self.path.rename(alias)
        try:
            self.path.symlink_to(alias)
        except OSError as exc:
            self.skipTest(str(exc))
        with self.assertRaises(ValueError):
            self.worker._maybe_write_tags(self.payload)
        self.writer.write_candidate.assert_not_called()
        self.assertEqual(alias.read_bytes(), b"input")

    def test_interruption_restores_original(self):
        from autotagging.runtime_tagging import media_identity

        install = media_identity._install_if_absent

        def interrupt(source, destination):
            if source.name != self.path.name:
                raise SystemExit
            install(source, destination)

        with patch.object(media_identity, "_install_if_absent", side_effect=interrupt):
            with self.assertRaises(SystemExit):
                self.worker._maybe_write_tags(self.payload)
        self.assertEqual(self.path.read_bytes(), b"input")
        self.assertEqual(set(self.root.iterdir()), {self.queue, self.path})

    def test_concurrent_create_keeps_both_files(self):
        from autotagging.runtime_tagging import media_identity

        install = media_identity._install_if_absent

        def create(source, destination):
            if source.name != self.path.name:
                destination.write_bytes(b"external")
            install(source, destination)

        with patch.object(media_identity, "_install_if_absent", side_effect=create):
            with self.assertRaisesRegex(OSError, "Recover displaced media"):
                self.worker._maybe_write_tags(self.payload)
        self.assertEqual(self.path.read_bytes(), b"external")
        backup, = self.root.glob(".ytripper-*/song.mp3")
        self.assertEqual(backup.read_bytes(), b"input")
        with self.assertRaises(ValueError):
            verified_digest(self.queue, self.path, "url")

    def test_bad_install_keeps_original_and_allows_manual_restore_and_retry(self):
        from autotagging.runtime_tagging import media_identity

        install = media_identity._install_if_absent

        def truncate(source, destination):
            source.write_bytes(b"")
            install(source, destination)

        with patch.object(media_identity, "_install_if_absent", side_effect=truncate), \
                patch("autotagging.runtime_tagging.worker.remember_download") as receipt:
            with self.assertRaises((ValueError, OSError)) as failure:
                self.worker._maybe_write_tags(self.payload)
            receipt.assert_not_called()
        backup, = self.root.glob(".ytripper-*/song.mp3")
        self.assertIn(str(backup), str(failure.exception))
        self.assertEqual(backup.read_bytes(), b"input")
        self.assertEqual(self.path.read_bytes(), b"")
        self.path.rename(self.root / "damaged.mp3")
        self.path.write_bytes(backup.read_bytes())
        _, state = self.worker._maybe_write_tags(self.payload)
        self.assertEqual(state, "written")
        self.assertEqual(backup.read_bytes(), b"input")

    def test_replacement_after_install_survives_verification_failure(self):
        from autotagging.runtime_tagging import media_identity

        install = media_identity._install_if_absent

        def replace(source, destination):
            install(source, destination)
            competing = self.root / "external"
            competing.write_bytes(b"external")
            competing.replace(destination)

        with patch.object(media_identity, "_install_if_absent", side_effect=replace):
            with self.assertRaises((ValueError, OSError)):
                self.worker._maybe_write_tags(self.payload)
        self.assertEqual(self.path.read_bytes(), b"external")
        backup, = self.root.glob(".ytripper-*/song.mp3")
        self.assertEqual(backup.read_bytes(), b"input")

    def test_retained_original_is_recorded_and_reused_on_duplicate(self):
        first, state = self.worker._maybe_write_tags(self.payload.copy())
        self.assertEqual(state, "written")
        backup = Path(first["write_result"]["recovery_path"])
        self.assertEqual(backup.read_bytes(), b"input")
        self.assertEqual(backup.suffix, ".original")
        duplicate, state = self.worker._maybe_write_tags(self.payload.copy())
        self.assertEqual(state, "written")
        self.assertEqual(duplicate["write_result"], first["write_result"])
        self.writer.write_candidate.assert_called_once()

    @unittest.skipUnless(os.name == "posix", "requires an editor that allows rename")
    def test_old_handle_can_save_after_worker_returns(self):
        with self.path.open("r+b") as editor:
            payload, state = self.worker._maybe_write_tags(self.payload.copy())
            self.assertEqual(state, "written")
            editor.write(b"late edit")
            editor.flush()
            os.fsync(editor.fileno())
        self.assertEqual(self.path.read_bytes(), b"tagged")
        backup = Path(payload["write_result"]["recovery_path"])
        self.assertEqual(backup.read_bytes(), b"late edit")
        self.assertEqual(verified_digest(self.queue, self.path, "url"), media_digest(self.path))

    def test_edit_after_backup_digest_fails_and_keeps_external_bytes(self):
        from autotagging.runtime_tagging import media_identity

        def edit_after_check(path):
            digest = media_digest(path)
            if path.name == self.path.name and self.path.exists():
                path.write_bytes(b"other")
            return digest

        with patch.object(media_identity, "media_digest", side_effect=edit_after_check), \
                patch("autotagging.runtime_tagging.worker.remember_download") as receipt:
            with self.assertRaisesRegex(OSError, "Recover displaced media"):
                self.worker._maybe_write_tags(self.payload.copy())
            receipt.assert_not_called()
        backup, = self.root.glob(".ytripper-*/song.mp3")
        self.assertEqual(backup.read_bytes(), b"other")
