"""Opt-in real create denial inside new temporary directories only."""
import os
import re
import stat
import subprocess
import unittest
from contextlib import contextmanager
from unittest.mock import patch

from tests import qa_recovery as qa
from tests import qa_web_jobs as web
from utility import preferences


@contextmanager
def deny_creation(directory):
    if os.name == "nt":
        if os.environ.get("YTRIPPER_QA_ACL") != "1":
            raise unittest.SkipTest("Set YTRIPPER_QA_ACL=1 for disposable directory ACL checks")
        output = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"])
        sid = "*" + re.search(rb"S-1-[0-9-]+", output).group().decode("ascii")
        # No recursion or inheritance. Deny creating files and subdirectories here.
        subprocess.run(["icacls", str(directory), "/deny", sid + ":(WD,AD)"], check=True)
        try:
            yield
        finally:
            subprocess.run(["icacls", str(directory), "/remove:d", sid], check=True)
    else:
        if os.geteuid() == 0:
            raise unittest.SkipTest("requires non-root POSIX user")
        mode = stat.S_IMODE(directory.stat().st_mode)
        directory.chmod(0o500)
        try:
            yield
        finally:
            directory.chmod(mode)


class Access(web.WebFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.multiple(preferences, WEB_GUI_RUNTIME_DIR=self.root, CONFIG_DIR=self.root))
        self.dest = self.root / "output"
        self.jobs = self.root / "jobs"
        self.dest.mkdir()
        self.jobs.mkdir(exist_ok=True)
        self.options.update(default_download_directory=str(self.dest), audio_only=True,
                            audio_mp3=True, autotag=False, save_results=False)
        fx = qa.Recovery()
        self.addCleanup(fx.doCleanups)
        fx.setUp()
        fx.media = qa.generate(fx.root)

        def download(url, options):
            return [fx.app().download_single(options, self.dest, video_obj=fx.item())]

        self.service._download_runner = download

    def submit(self):
        return self.client.post("/api/jobs", json={"url": web.VIDEO, "options": self.options})

    def assert_job(self, response, expected):
        self.assertEqual(response.status_code, 200, response.text)
        job = response.json()["job_id"]
        self.assertTrue(self.service.wait_for_job(job, timeout=15))
        detail = self.service.get_job_detail(job)
        self.assertEqual(detail.summary.status, expected, detail)

    def verify_access(self, directory, check):
        sentinel = directory / "keep.txt"
        sentinel.write_bytes(b"keep")
        before = set(self.root.rglob("*"))
        with deny_creation(directory):
            with self.assertRaises(PermissionError):
                (directory / "control").touch()
            self.assertEqual(self.client.get("/api/health").status_code, 200)
            self.assertEqual(set(self.root.rglob("*")), before)
            result = self.client.post("/api/readiness", json=self.options).json()
            self.assertFalse(result["ok"], result)
            self.assertEqual([i["name"] for i in result["items"] if not i["ok"]], [check], result)
            self.assertEqual(set(self.root.rglob("*")), before)
            response = self.submit()
            if directory == self.jobs:
                self.assertEqual(response.status_code, 503, response.text)
                self.assertFalse(self.service.list_jobs())
                self.assertEqual(set(self.root.rglob("*")), before)
            else:
                self.assert_job(response, "failed")
                self.assertEqual(list(self.dest.iterdir()), [sentinel])
        result = self.client.post("/api/readiness", json=self.options).json()
        self.assertTrue(result["ok"], result)
        self.assert_job(self.submit(), "completed")
        qa.decode(self.dest / "Song.mp3")
        self.assertEqual(sentinel.read_bytes(), b"keep")

    def test_denied_job_storage(self):
        self.verify_access(self.jobs, "web_runtime_directory")

    def test_denied_destination(self):
        self.verify_access(self.dest, "download_directory")
