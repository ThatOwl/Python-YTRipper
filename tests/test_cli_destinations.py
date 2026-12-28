import argparse
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source"))

from application.session_runtime_service import SessionRuntimeService
from cli.cli_command import CommandCLI
from utility import preferences


class SaveDestinations(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.default = self.root / "default.json"
        self.slots = tuple(self.root / f"{i}.json" for i in range(10))
        self.fixed = self.root / "ah.json"
        self.enterContext(patch.multiple(
            preferences, PATH_TO_DEFAULT_PREFERENCES=self.default,
            PATHS_TO_CUSTOM_PRESETS=self.slots, PATHS_TO_IMMUTABLE_PRESETS={"ah": self.fixed},
        ))
        for path in (self.default, self.fixed, *self.slots):
            path.write_text(json.dumps({"current_preset": path.stem, "extra": 7}))
        self.cli = CommandCLI()

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.glob("*.json")}

    def test_only_selected_profile_changes(self):
        for i, target in enumerate(self.slots):
            for source in (None, self.slots[(i + 1) % 10], self.fixed):
                self.cli.loaded_preset_path = source
                for arg, expected in ((str(i), target), (None, None), ("false", None),
                                      ("true", source if source in self.slots else self.default)):
                    with self.subTest(slot=i, source=source, arg=arg):
                        before = self.snapshot()
                        directory = str(self.root / f"{i}-{source and source.stem}-{arg}")
                        self.cli.options.default_download_directory = directory
                        self.cli._save_config_if_requested(argparse.Namespace(save_config=arg))
                        if expected:
                            saved = preferences.read_preferences(path=expected)
                            self.assertEqual(saved["default_download_directory"], directory)
                            self.assertEqual(saved["current_preset"], expected.stem)
                            self.assertEqual(json.loads(expected.read_bytes())["extra"], 7)
                            before[expected] = expected.read_bytes()
                        self.assertEqual(self.snapshot(), before)

    def test_legacy_web_numeric_strings_keep_boolean_aliases(self):
        runtime = SessionRuntimeService()
        for source in ("default", "2"):
            runtime.load_preset(source)
            target = self.default if source == "default" else self.slots[2]
            before = self.snapshot()
            for arg in ("0", "false"):
                self.assertIsNone(runtime.save_config(arg))
                self.assertEqual(self.snapshot(), before)
            for arg in ("1", "true", *"23456789"):
                expected = target if arg in ("1", "true") else self.slots[int(arg)]
                self.assertEqual(runtime.save_config(arg), expected)
                before[expected] = expected.read_bytes()
                self.assertEqual(self.snapshot(), before)
