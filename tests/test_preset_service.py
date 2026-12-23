"""Preset storage regressions without optional browser or HTTP dependencies."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source"))

from application.preset_service import PresetService
from application.session_config_service import SessionConfigService
from utility import preferences
from utility.utils import DownloadOptions


class PresetStorage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "default.json"
        override = patch.object(preferences, "PATH_TO_DEFAULT_PREFERENCES", self.path)
        override.start()
        self.addCleanup(override.stop)
        self.service = PresetService(SessionConfigService())

    def test_startup_rechecks_missing_default_under_lock(self):
        self.path.write_bytes(b'{"audio_only":true,"other":"keep"}')
        with patch.object(Path, "exists", side_effect=[False, True]):
            result = preferences.read_preferences()
        self.assertTrue(result["audio_only"])
        self.assertEqual(self.path.read_bytes(), b'{"audio_only":true,"other":"keep"}')

    def test_cli_and_legacy_storage_failure_preserves_document(self):
        self.path.write_bytes(b'{"other":1,"current_preset":"original"}')
        with patch("utility.atomic_json.json.dump", side_effect=OSError("disk full")):
            self.assertFalse(preferences.write_preferences({"audio_only": True}))
        self.assertEqual(self.path.read_bytes(), b'{"other":1,"current_preset":"original"}')
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertTrue(preferences.write_preferences({"current_preset": "source", "audio_only": True}))
        self.assertEqual(json.loads(self.path.read_bytes()),
                         {"other": 1, "current_preset": "original", "audio_only": True})

    def test_invalid_nonempty_default_is_preserved(self):
        self.path.write_bytes(b"not JSON")
        self.assertFalse(preferences.write_preferences(preferences.DEFAULT_PREFS))
        target = self.service.load("default")
        self.assertTrue(target["requires_confirmation"])
        with self.assertRaises(ValueError):
            self.service.save("default", DownloadOptions(), target["revision"])
        self.assertEqual(self.path.read_bytes(), b"not JSON")

    def test_normalization_warns_without_touching_source(self):
        raw = b'{"audio_only":"yes","preferred_video_quality":[],"save_results":"oops","preferred_abr":"128k"}'
        self.path.write_bytes(raw)
        target = self.service.load("default")
        self.assertTrue(target["options"]["audio_only"])
        self.assertEqual(target["options"]["preferred_abr"], "128kbps")
        self.assertTrue(target["requires_confirmation"])
        self.assertIn("preferred_video_quality", target["warnings"][0])
        self.assertEqual(self.path.read_bytes(), raw)

    def test_missing_target_conflicts_if_created_before_save(self):
        target = self.service.load("default")
        self.assertFalse(self.path.exists())
        self.path.touch()
        with self.assertRaises(preferences.PresetConflict):
            self.service.save("default", DownloadOptions(), target["revision"])
        self.assertEqual(self.path.read_bytes(), b"")

    def test_slot_identity_survives_save_as_or_is_repaired_from_catalog(self):
        slot = self.path.parent / "slot.json"
        with patch.object(preferences, "PATHS_TO_CUSTOM_PRESETS", (slot,)):
            for identity, expected in ((None, "0"), (" ", "0"), (1, "0"), ("default", "default"), ("mix", "mix")):
                with self.subTest(identity=identity):
                    slot.write_text(json.dumps({"current_preset": identity, "extra": 7}))
                    target = self.service.load("0")
                    self.assertEqual(target["requires_confirmation"], expected == "0")
                    self.assertEqual(target["options"]["current_preset"], expected)
                    saved = self.service.save("0", DownloadOptions(current_preset="source"),
                                              target["revision"], confirm_replace=True)
                    self.assertEqual(saved, self.service.load("0"))
                    self.assertEqual(saved["options"]["current_preset"], expected)
                    self.assertEqual(json.loads(slot.read_bytes())["extra"], 7)
