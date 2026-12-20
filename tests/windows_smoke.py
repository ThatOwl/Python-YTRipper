"""Opt-in native Windows smoke tests. Uses pip and disposable NTFS folders only."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request

ROOT = Path(__file__).resolve().parents[1]
PS = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass"]


@unittest.skipUnless(os.name == "nt", "requires native Windows")
class WindowsSmoke(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        self.repo = home / "Path [demo]"
        self.repo.mkdir()
        for folder in ("source", "microtools", "config/presets"):
            shutil.copytree(ROOT / folder, self.repo / folder, ignore=shutil.ignore_patterns("__pycache__"))
        for path in [*ROOT.glob("start*.ps1"), ROOT / "start_web_ui.cmd", ROOT / "requirements.txt"]:
            shutil.copy(path, self.repo)
        self.env = dict(os.environ, HOME=str(home), USERPROFILE=str(home),
                        YTRIPPER_WEB_OPEN_BROWSER="0", YTRIPPER_WEB_UPDATE_REPO="0",
                        YTRIPPER_WEB_HOST="127.0.0.1", YTRIPPER_WEB_UPDATE="1",
                        YTRIPPER_WEB_RELOAD="0", PSExecutionPolicyPreference="Restricted")
        self.env.pop("PYTHONPATH", None)
        self.env.pop("PYTHONHOME", None)
        self.python = self.repo / ".venv-windows/Scripts/python.exe"

    def run_checked(self, *args, success=True):
        result = subprocess.run(args, cwd=self.repo, env=self.env, input="", text=True,
                                errors="replace", stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=240)
        self.assertEqual(result.returncode == 0, success, result.stdout)
        return result.stdout

    @contextmanager
    def deny_creation(self, path):
        self.assertTrue(path.resolve().is_relative_to(self.repo.parent.resolve()))
        sid = self.run_checked(*PS, "-Command", "[Security.Principal.WindowsIdentity]::GetCurrent().User.Value").strip()
        self.run_checked("icacls", path, "/deny", f"*{sid}:(WD,AD)")
        try:
            with self.assertRaises(PermissionError):
                (path / "probe").touch()
            yield
        finally:
            self.run_checked("icacls", path, "/remove:d", f"*{sid}")

    def test_setup_errors(self):
        with self.deny_creation(self.repo):
            output = self.run_checked("cmd.exe", "/d", "/c", "start_web_ui.cmd", success=False)
            self.assertIn("folder you can write", " ".join(output.split()))
        self.assertIn("Git checkout", self.run_checked(*PS, "-File", "microtools/install.ps1",
                                                       "-Update", success=False))
        self.env["PATH"] = os.pathsep.join([os.environ["SystemRoot"] + r"\System32",
                                           str(Path(shutil.which("powershell.exe")).parent)])
        output = self.run_checked("cmd.exe", "/d", "/c", "start_web_ui.cmd", success=False)
        self.assertIn("Install Python", output)

    def test_cli(self):
        (self.repo / ".venv").mkdir()
        for launcher in ("start_w_args.ps1", "start_autotagger_w_args.ps1"):
            self.run_checked(sys.executable, "-m", "venv", self.python.parents[1])
            self.assertIn("usage", self.run_checked(*PS, "-File", launcher, "--help").lower())
            # Set aside this test environment so each CLI starts without packages.
            self.python.parents[1].rename(self.repo / launcher.replace(".ps1", "-env"))

    def test_repair(self):
        (self.repo / ".venv").mkdir()
        self.python.parents[1].mkdir()
        profile = self.repo / "dummy profile"
        profile.mkdir()
        self.env["TEST_ROOT"] = str(self.repo)
        command = (r"$PROFILE = Join-Path $env:TEST_ROOT 'dummy profile\profile.ps1'; "
                   r"& (Join-Path $env:TEST_ROOT 'microtools\install.ps1') -Repair")
        self.run_checked(*PS, "-Command", command)
        self.assertTrue(self.python.is_file())
        self.assertFalse((profile / "profile.ps1").exists())
        with self.deny_creation(profile):
            output = self.run_checked(*PS, "-Command", command + " -Aliases")
            self.assertIn("Optional PowerShell aliases", output)
        self.run_checked(*PS, "-Command", command + " -Aliases")
        self.run_checked(*PS, "-Command", command + " -Aliases")
        self.assertEqual((profile / "profile.ps1").read_text().count("shell_aliases.ps1"), 1)

    @contextmanager
    def server(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.env["YTRIPPER_WEB_PORT"] = str(port)
        client = build_opener(ProxyHandler({}))

        def api(path, data=None):
            body = json.dumps(data).encode() if data is not None else None
            request = Request(f"http://127.0.0.1:{port}/api/{path}", body,
                              {"Content-Type": "application/json"})
            with client.open(request, timeout=5) as response:
                return json.load(response)

        with tempfile.TemporaryFile() as log:
            proc = subprocess.Popen(["cmd.exe", "/d", "/c", "start_web_ui.cmd"],
                                    cwd=self.repo, env=self.env, stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 180
                while proc.poll() is None and time.monotonic() < deadline:
                    try:
                        api("health")
                        break
                    except HTTPError:
                        raise
                    except OSError:
                        time.sleep(0.5)
                else:
                    log.seek(0)
                    self.fail(log.read().decode(errors="replace"))
                yield api
            finally:
                if proc.poll() is None:
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], check=True,
                                   stdout=subprocess.DEVNULL)
                proc.wait(timeout=10)

    def test_web_restart_and_denied_writes(self):
        sentinel = self.repo / ".venv/bin/python"
        sentinel.parent.mkdir(parents=True)
        sentinel.write_text("WSL")
        (self.repo / "start_web_ui.ps1:Zone.Identifier").write_text("[ZoneTransfer]\nZoneId=3\n")
        self.env["YTRIPPER_WEB_UPDATE"] = "0"
        output = self.run_checked("cmd.exe", "/d", "/c", "start_web_ui.cmd", success=False)
        self.assertIn("Cannot load Uvicorn", output)
        self.env["YTRIPPER_WEB_UPDATE"] = "1"
        with self.server() as api:
            self.assertEqual(sentinel.read_text(), "WSL")
            checks = {i["name"]: i for i in api("health")["items"]}
            for name in ("config_directory", "web_runtime_directory", "default_download_directory"):
                self.assertTrue(checks[name]["ok"], checks)
            api("session-config", {"updates": {"audio_only": True}})
            saved = api("presets/save", {"save_config": "true"})
            preset = api("presets/load", {"preset_id": "0"})
            self.assertEqual(Path(preset["options"]["default_download_directory"]).drive.upper(), "D:")
            self.run_checked(self.python, "-c",
                             "import sys; sys.path.insert(0, 'source'); "
                             "from application.job_store import JobStore; "
                             "from application.state_models import JobSummary; "
                             "JobStore().save_summary(JobSummary(job_id='test', status='completed'))")
        self.env["YTRIPPER_WEB_UPDATE"] = "0"
        with self.server() as api:
            self.assertTrue(api("session-config")["options"]["audio_only"])
            self.assertEqual(api("jobs")[0]["job_id"], "test")
            settings = Path(saved["path"])
            self.assertEqual(settings.parent, self.repo / "config")
            settings.rename(settings.with_suffix(".bak"))
            with self.deny_creation(self.repo / "config"), \
                 self.deny_creation(self.repo / "runtime/web-gui"), \
                 self.deny_creation(self.repo / "runtime/web-gui/jobs"), \
                 self.deny_creation(Path(checks["default_download_directory"]["details"]["path"])):
                checks = {i["name"]: i for i in api("health")["items"]}
                for name in ("config_directory", "web_runtime_directory", "default_download_directory"):
                    self.assertFalse(checks[name]["ok"], checks)
                with self.assertRaises(HTTPError) as error:
                    api("presets/save", {"save_config": "true"})
                self.assertEqual(error.exception.code, 400)
                error.exception.close()
                with self.assertRaises(HTTPError) as error:
                    api("jobs/download", {"url": "https://youtu.be/example"})
                self.assertEqual(error.exception.code, 503)
                error.exception.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
