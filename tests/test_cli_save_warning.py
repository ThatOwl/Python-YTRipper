import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source"))

from cli.cli_command import CommandCLI
from utility import preferences
from utility.utils import DownloadResult


class SaveWarning(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.default = root / "default.json"
        self.default.write_bytes(b'{"audio_only":false}')
        self.slots = tuple(root / f"{n}.json" for n in range(10))
        self.slots[2].write_bytes(b'{"broken":')
        self.slots[3].write_bytes(b'{"note":"keep"}')
        self.enterContext(patch.multiple(preferences, PATH_TO_DEFAULT_PREFERENCES=self.default,
                                         PATHS_TO_CUSTOM_PRESETS=self.slots))
        self.cli = CommandCLI()
        self.info = self.enterContext(patch.object(self.cli.media_info_service, "get_info_lines",
                                                   return_value=["Fixture title"]))
        self.download = self.enterContext(patch.object(self.cli.ytd, "download",
                                                       return_value=[DownloadResult(success=True, errors=[])]))
        url = "https://www.youtube.com/watch?v=aaaaaaaaaaa"
        batch = root / "batch.txt"
        batch.write_text(f"params: -a true\n{url}\n")
        self.commands = [([url, "-i"], "Fixture title"), ([url], "Starting Download"),
                         (["-f", str(batch)], "1 succeeded, 0 failed")]

    def invoke(self, args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            status = self.cli.run(args)
        return status, out.getvalue(), err.getvalue()

    def profiles(self):
        return {p.name: p.read_bytes() for p in self.default.parent.glob("*.json")}

    def test_failed_save_warns_once_and_preserves_output_and_files(self):
        before = self.profiles()
        for args, output in self.commands:
            for value, target, reason in (("bad", "bad", "Unknown save-config"),
                                          ("2", str(self.slots[2]), "JSON"),
                                          ("3", str(self.slots[3]), "disk full")):
                with self.subTest(args=args, value=value), \
                        patch("utility.atomic_json.json.dump", side_effect=OSError("disk full")):
                    status, stdout, stderr = self.invoke([*args, "-sc", value])
                    self.assertEqual(status, 0)
                    self.assertIn(output, stdout)
                    self.assertNotIn("saved", stdout.lower())
                    self.assertEqual(len(stderr.splitlines()), 1)
                    self.assertIn("warning", stderr.lower())
                    self.assertIn("settings were not saved", stderr.lower())
                    self.assertIn(target, stderr)
                    self.assertIn(reason, stderr)
                    self.assertEqual(self.profiles(), before)

    def test_failed_primary_keeps_its_status(self):
        self.info.side_effect = ValueError("unavailable")
        self.download.return_value = [DownloadResult(success=False, errors=["failed"])]
        for args, _ in self.commands:
            with self.subTest(args=args):
                status, _, stderr = self.invoke([*args, "-sc", "2"])
                self.assertEqual(status, 1)
                self.assertIn("settings were not saved", stderr.lower())

    def test_disabled_and_successful_saves_do_not_warn_or_leak_batch_options(self):
        for args, _ in self.commands:
            for flags in ([], ["-sc", "false"], ["-sc", "3"]):
                with self.subTest(args=args, flags=flags):
                    before = self.profiles()
                    status, stdout, stderr = self.invoke([*args, *flags])
                    self.assertEqual((status, stderr), (0, ""))
                    if flags == ["-sc", "3"]:
                        self.assertIn("Config saved", stdout)
                        saved = json.loads(self.slots[3].read_bytes())
                        self.assertFalse(saved["audio_only"])
                        self.assertEqual(saved["note"], "keep")
                    else:
                        self.assertEqual(self.profiles(), before)
        self.assertTrue(self.download.call_args.kwargs["options"].audio_only)
