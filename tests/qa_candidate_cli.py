"""Opt-in CLI acceptance. Requires tests/qa_cli_surface.py from f962261."""
import json
import os
from pathlib import Path
import unittest

from tests import qa_cli_surface as cli
from tests.qa_retry_http import decode


class Commands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cli.CliSurface.setUpClass()
        cls.addClassCleanup(cli.CliSurface.doClassCleanups)

    def setUp(self):
        self.fx = cli.CliSurface()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()

    def profiles(self):
        return {p: p.read_bytes() for p in self.fx.config.rglob("*") if p.is_file()}

    def test_numeric_matrix(self):
        paths = {str(n): self.fx.custom / f"{n}__custom_preset.json" for n in range(10)}
        paths["ah"] = self.fx.custom.parent / "immutable" / "ah__audio_high.json"
        paths["ah"].parent.mkdir()
        for key, path in paths.items():
            path.write_text(json.dumps(dict(current_preset=f"QA-{key}", extra=[key])))
        for n in range(10):
            key = str(n)
            target = paths[key]
            for source in (None, str((n + 1) % 10), "ah"):
                with self.subTest(key=key, source=source):
                    load = ["-lp", source] if source else []
                    output = self.fx.output / f"{source}-to-{key}"
                    before = self.profiles()
                    result = self.fx.cli(cli.FIRST, "-i", *load, "-o", str(output), "-sc", key)
                    self.assertEqual(result.returncode, 0, result.stdout)
                    saved = json.loads(target.read_bytes())
                    self.assertEqual(saved.get("default_download_directory"), str(output), result.stdout)
                    self.assertEqual((saved["current_preset"], saved["extra"]), (f"QA-{key}", [key]))
                    before[target] = target.read_bytes()
                    self.assertEqual(self.profiles(), before)
                    reload = self.fx.cli(cli.FIRST, "-i", "-lp", key, "-sp", "true")
                    self.assertEqual(reload.returncode, 0, reload.stdout)
                    self.assertIn(str(output), reload.stdout)
                    self.assertEqual(self.profiles(), before)

    def test_unsafe_slots(self):
        zero = self.fx.custom / "0__custom_preset.json"
        one = self.fx.custom / "1__custom_preset.json"
        zero.write_bytes(b'{"broken":')
        try:
            one.symlink_to(self.fx.default)
        except OSError as exc:
            self.skipTest(str(exc))
        before = self.profiles()
        for arg in ("0", "1", "false", "０"):
            with self.subTest(arg=arg):
                self.fx.cli(cli.FIRST, "-i", "-sc", arg, "-r", "720p")
                self.assertEqual(self.profiles(), before)
                self.assertTrue(one.is_symlink())

    def test_argv_and_prompt(self):
        target = self.fx.output / "O'Brien Music"
        result = self.fx.cli(cli.FIRST, "-a", "true", "-a3", "true", "-o", str(target))
        self.assertEqual(result.returncode, 0, result.stdout)
        decode(target / "Alpha.mp3")
        commands = [f"{cli.FIRST} -i -r 720p", f'{cli.FIRST} -r 1080p -o "bad',
                    f"{cli.FIRST} -r 480p -o 'bad", "--help",
                    f'{cli.FIRST} -i -o "D:\\Music\\O\'Brien Music" -sc true', "exit"]
        result = self.fx.cli("-l", stdin="\n".join(commands) + "\n")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("Traceback", result.stdout)
        self.assertIn("usage:", result.stdout)
        self.assertGreaterEqual(result.stdout.count("Invalid command"), 2, result.stdout)
        saved = json.loads(self.fx.default.read_bytes())
        self.assertEqual(saved["preferred_resolution"], "720p")
        expected = Path(r"D:\Music\O'Brien Music")
        if os.name != "nt" and Path("/mnt").exists():
            expected = Path("/mnt/d/Music/O'Brien Music")
        self.assertEqual(Path(saved["default_download_directory"]), expected.resolve())


class LegacyAPI(unittest.TestCase):
    def test_numeric_boolean_aliases(self):
        import tempfile
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from utility import preferences
        from web.api_app import create_app

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        default, immutable = root / "default.json", root / "ah.json"
        slots = [root / f"{n}.json" for n in range(10)]
        self.enterContext(patch.multiple(
            preferences, PATH_TO_DEFAULT_PREFERENCES=default,
            PATHS_TO_CUSTOM_PRESETS=slots, PATHS_TO_IMMUTABLE_PRESETS={"ah": immutable}))
        paths = [default, immutable, *slots]
        for path in paths:
            path.write_text(json.dumps({"current_preset": path.stem, "note": path.name}))
        client = self.enterContext(TestClient(create_app()))
        for origin in ("default", "2", "ah"):
            client.post("/api/presets/load", json={"preset_id": origin}).raise_for_status()
            for arg in (*"0123456789", "true", "false"):
                with self.subTest(origin=origin, arg=arg):
                    before = {path: path.read_bytes() for path in paths}
                    directory = str(root / f"{origin}-to-{arg}")
                    client.post("/api/session-config", json={
                        "updates": {"default_download_directory": directory}}).raise_for_status()
                    response = client.post("/api/presets/save", json={"save_config": arg})
                    response.raise_for_status()
                    target = None
                    if arg in ("true", "1"):
                        target = slots[2] if origin == "2" else default
                    elif arg not in ("false", "0"):
                        target = slots[int(arg)]
                    self.assertEqual(response.json()["path"], str(target or ""))
                    if target:
                        data = json.loads(target.read_bytes())
                        self.assertEqual(data["default_download_directory"], directory)
                        self.assertEqual(data["note"], target.name)
                        before[target] = target.read_bytes()
                    self.assertEqual({path: path.read_bytes() for path in paths}, before)
