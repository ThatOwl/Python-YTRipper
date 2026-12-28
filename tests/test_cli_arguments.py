import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source"))

import yt_ripper
from utility import preferences


class CliArguments(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(preferences, "PATH_TO_DEFAULT_PREFERENCES", Path(tmp.name) / "prefs.json"))
        self.cli = yt_ripper.CommandCLI()
        self.enterContext(patch.object(yt_ripper, "CommandCLI", return_value=self.cli))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))

    def test_command_mode_preserves_literal_argv(self):
        for directory in ("O'Brien Music 東京", r"D:\Music\Target Folder", '"quoted"', " trailing "):
            with self.subTest(directory=directory), \
                    patch.object(sys, "argv", ["yt_ripper", "url", "-o", directory]), \
                    patch.object(self.cli, "_run_single_mode", return_value=0) as run:
                self.assertEqual(yt_ripper.main(), 0)
                self.assertEqual(run.call_args.args[0].download_directory, directory)

    def test_bad_line_keeps_session_and_help_usable(self):
        self.cli.options.preferred_resolution = "720p"
        before = self.cli.options.to_dict()
        commands = ['url -r 1080p -o "unfinished', "'unfinished", "--help", "exit"]
        with patch.object(sys, "argv", ["yt_ripper", "-l"]), \
                patch.object(yt_ripper.InteractivePrompt, "prompt", side_effect=commands), \
                patch.object(self.cli, "_run_single_mode") as run:
            self.assertEqual(yt_ripper.main(), 0)
            run.assert_not_called()
        self.assertIn("usage:", self.output.getvalue())
        self.assertEqual(self.cli.options.to_dict(), before)
        parsed = self.cli._parse_args(r'''url -o "D:\Music\O'Brien Music"''')
        self.assertEqual(parsed.download_directory, r"D:\Music\O'Brien Music")
