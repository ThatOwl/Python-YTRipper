"""Run each installer against a local Git upstream and a recording venv stub."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class InstallerCases:
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.env = dict(os.environ, HOME=str(base), XDG_CONFIG_HOME=str(base / ".config"),
                        GIT_CONFIG_GLOBAL=str(base / ".gitconfig"), GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0")
        self.remote = base / "upstream"
        self.repo = base / "my checkout"
        self.remote.mkdir()
        self.git(self.remote, "init", "-b", "feature/web")
        (self.remote / "source").mkdir()
        (self.remote / "source/yt_ripper.py").touch()
        (self.remote / "requirements.txt").touch()
        (self.remote / ".gitignore").write_text(".venv/\nconfig/history.txt\n")
        (self.remote / "config").mkdir()
        (self.remote / "config/settings.json").write_text("default")
        (self.remote / "microtools").mkdir()
        self.installer = f"microtools/install.{self.ext}"
        self.launcher = f"start_web_ui.{self.ext}"
        for path in (self.installer, self.launcher):
            shutil.copy(ROOT / path, self.remote / path)
        if self.ext == "ps1":
            helper = "microtools/windows_bootstrap.ps1"
            shutil.copy(ROOT / helper, self.remote / helper)
        self.commit(self.remote)
        self.git(base, "clone", "-o", "custom", str(self.remote), str(self.repo))
        self.git(self.repo, "branch", "-m", "local")
        self.log = base / "calls"
        self.env["CALL_LOG"] = str(self.log)
        python = self.repo / ".venv" / self.interpreter
        python.parent.mkdir(parents=True)
        python.write_text('#!/bin/sh\n[ "$1" = "-I" ] && exit 0\necho "$@" >> "$CALL_LOG"\nexit "${STUB_EXIT:-0}"\n')
        python.chmod(0o755)
        self.settings = self.repo / "config/settings.json"
        self.settings.write_text("personal")
        self.history = self.repo / "config/history.txt"
        self.history.write_text("history")

    def git(self, cwd, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
            cwd=cwd, env=self.env, text=True, stderr=subprocess.STDOUT,
        ).strip()

    def commit(self, repo):
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-m", "test")

    def run_script(self, *args, launch=False, success=True, stdin=""):
        script = self.launcher if launch else self.installer
        result = subprocess.run(
            [*self.shell, str(self.repo / script), *args], cwd=self.repo.parent,
            input=stdin, env=self.env, text=True, timeout=20,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout)

    def advance(self):
        (self.remote / "requirements.txt").write_text("new")
        self.commit(self.remote)

    def test_update_preserves_local_data_and_branch(self):
        self.advance()
        self.run_script(self.update)
        self.assertEqual(self.git(self.repo, "branch", "--show-current"), "local")
        self.assertEqual((self.repo / "requirements.txt").read_text(), "new")
        self.assertEqual(self.settings.read_text(), "personal")
        self.assertEqual(self.history.read_text(), "history")
        self.assertIn("--upgrade", self.log.read_text())
        self.assertFalse((self.repo / "config/shell_aliases.conf").exists())

    def test_conflicting_config_stops_before_pip(self):
        (self.remote / "config/settings.json").write_text("changed")
        self.commit(self.remote)
        self.git(self.repo, "config", "merge.autoStash", "true")
        self.run_script(self.update, success=False)
        self.assertEqual(self.settings.read_text(), "personal")
        self.assertFalse(self.log.exists())

    def test_ignored_history_is_protected(self):
        (self.remote / "config/history.txt").write_text("incoming")
        self.git(self.remote, "add", "-f", "config/history.txt")
        self.commit(self.remote)
        self.run_script(self.update, success=False)
        self.assertEqual(self.history.read_text(), "history")
        self.assertFalse(self.log.exists())

    def test_divergence_stops_before_pip(self):
        self.advance()
        self.commit(self.repo)
        self.run_script(self.update, success=False)
        self.assertFalse(self.log.exists())

    def test_no_upstream_and_detached_head(self):
        self.git(self.repo, "branch", "--unset-upstream")
        self.run_script(self.update, success=False)
        self.git(self.repo, "switch", "--detach")
        self.run_script(self.update, success=False)
        self.assertFalse(self.log.exists())

    def test_dependencies_only_and_pip_failure(self):
        self.advance()
        self.run_script(stdin="2\n")
        self.assertIn("--upgrade", self.log.read_text())
        self.assertEqual((self.repo / "requirements.txt").read_text(), "")
        self.env["STUB_EXIT"] = "1"
        self.run_script(self.dependencies, success=False)

    def test_launcher_git_update_is_opt_in(self):
        self.advance()
        self.env["YTRIPPER_WEB_UPDATE_REPO"] = "0"
        self.run_script(launch=True)
        self.assertEqual((self.repo / "requirements.txt").read_text(), "")
        self.env["YTRIPPER_WEB_UPDATE_REPO"] = "1"
        self.run_script(launch=True)
        self.assertEqual((self.repo / "requirements.txt").read_text(), "new")
        self.assertEqual(self.log.read_text().splitlines(), ["-m web.launcher"] * 2)

    def test_failed_launcher_update_stops_before_server(self):
        self.env["YTRIPPER_WEB_UPDATE_REPO"] = "1"
        self.git(self.repo, "branch", "--unset-upstream")
        self.run_script(launch=True, success=False)
        self.assertFalse(self.log.exists())

    def test_repair_keeps_settings_and_restores_alias_config(self):
        self.advance()
        self.run_script(*(["-Repair", "-Aliases"] if self.ext == "ps1" else []), stdin="3\n")
        self.assertTrue((self.repo / "config/shell_aliases.conf").exists())
        self.assertEqual(self.settings.read_text(), "personal")
        self.assertEqual((self.repo / "requirements.txt").read_text(), "")
        self.assertNotIn("--upgrade", self.log.read_text())

    def test_fresh_clone_failure_leaves_original_in_place(self):
        # GIT_ALLOW_PROTOCOL=file blocks the installer's HTTPS URL.
        self.run_script(stdin="4\n", success=False)
        self.assertEqual(self.settings.read_text(), "personal")
        self.assertFalse(list(self.repo.parent.glob("my checkout_backup*")))

    def test_fresh_install_keeps_previous_backups(self):
        previous = self.repo.parent / "my checkout_backup"
        previous.mkdir()
        (previous / "keep").touch()
        self.git(self.repo.parent, "config", "--global", f"url.{self.remote}.insteadOf",
                 "https://github.com/ThatOwl/Python-YTRipper.git")
        # Simulate the bootstrap interpreter creating the recording venv.
        bootstrap = self.repo.parent / ("py" if self.ext == "ps1" else "python3")
        stub = self.repo.parent / "stub"
        shutil.copy(self.repo / ".venv" / self.interpreter, stub)
        bootstrap.write_text(
            '#!/bin/sh\n[ "$2" = "-I" ] && exit 0\nfor target do :; done\n'
            f'python="$target/{self.interpreter}"\n'
            'mkdir -p "$(dirname "$python")"\ncp "$HOME/stub" "$python"\n'
        )
        bootstrap.chmod(0o755)
        self.env["PATH"] = str(self.repo.parent) + os.pathsep + self.env["PATH"]
        self.run_script(stdin="4\n")
        self.assertTrue((previous / "keep").exists())
        backup, = self.repo.parent.glob("my checkout_backup_*")
        self.assertEqual((backup / "config/settings.json").read_text(), "personal")
        self.assertEqual(self.settings.read_text(), "default")
        self.assertTrue(self.log.exists())


@unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "requires Bash and POSIX stub")
class BashInstallerTests(InstallerCases, unittest.TestCase):
    shell = ["bash"]
    ext = "sh"
    interpreter = "bin/python"
    update = "--update"
    dependencies = "--dependencies"


@unittest.skipUnless(os.name == "posix" and shutil.which("pwsh"), "requires pwsh and POSIX stub")
class PowerShellInstallerTests(InstallerCases, unittest.TestCase):
    shell = ["pwsh", "-NoProfile", "-File"]
    ext = "ps1"
    interpreter = "Scripts/python.exe"
    update = "-Update"
    dependencies = "-Dependencies"
