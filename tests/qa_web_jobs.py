"""HTTP parsing and two Chromium tabs against one app, with no live downloads."""
import json
import os
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source"))

from application.download_job_service import DownloadJobService
from application.health_check_service import HealthCheckService
from application.job_event_store import JobEventStore
from application.job_store import JobStore
from utility import preferences
from utility.utils import DownloadOptions
from web.api_app import create_app

VIDEO = "https://youtu.be/BaW_jenozKc"


class WebFixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.default = self.root / "default.json"
        self.audio = self.root / "audio.json"
        self.options = DownloadOptions(default_download_directory=str(self.root / "default")).to_dict()
        self.default.write_text(json.dumps(self.options))
        self.audio.write_text(json.dumps(dict(
            self.options, current_preset="audio_high", audio_only=True, preferred_audio_quality="high",
            autotag=True, save_results=True, default_download_directory=str(self.root / "B"),
        )))
        self.custom = tuple(self.root / f"{n}.json" for n in range(10))
        self.custom[0].write_text(json.dumps(dict(self.options, current_preset="slot_zero", extra=[7])))
        self.custom[1].touch()
        self.custom[9].write_bytes(b"broken")
        for key, value in (("PATH_TO_DEFAULT_PREFERENCES", self.default),
                           ("PATHS_TO_CUSTOM_PRESETS", self.custom),
                           ("PATHS_TO_IMMUTABLE_PRESETS", {"ah": self.audio})):
            override = patch.object(preferences, key, value)
            override.start()
            self.addCleanup(override.stop)

        self.gate = threading.Event()
        self.calls = []

        def run(url, options):
            self.gate.wait(10)
            self.calls.append((url, options.to_dict()))
            return []

        self.service = DownloadJobService(
            job_store=JobStore(base_dir=self.root / "jobs"),
            event_store=JobEventStore(event_log_path=self.root / "events"),
            download_runner=run,
        )
        self.addCleanup(self.finish_jobs)
        self.client = TestClient(create_app(download_job_service=self.service))
        self.addCleanup(self.client.close)

    def finish_jobs(self):
        self.gate.set()
        for job in self.service.list_jobs():
            self.assertTrue(self.service.wait_for_job(job.job_id, timeout=3))

    @contextmanager
    def tabs(self):
        submissions = []

        def intercept(route):
            request = route.request
            path = urlsplit(request.url).path
            if path == "/api/health":
                return route.fulfill(json={"ok": True, "checks": []})
            response = self.client.request(
                request.method, path, content=request.post_data, headers={"content-type": "application/json"},
            )
            if request.method in ("POST", "PUT") and path != "/api/url/inspect":
                submissions.append((path, request.post_data_json, response.json()))
            route.fulfill(status=response.status_code, content_type=response.headers["content-type"], body=response.content)

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context()
            context.route("**/*", intercept)
            a, b = context.new_page(), context.new_page()
            for page in [a, b]:
                page.goto("http://qa.invalid/")
                expect(page.locator("#download-dir")).to_have_value(self.options["default_download_directory"])
            try:
                yield a, b, submissions
            finally:
                browser.close()


class JobRequests(WebFixture):
    def test_asset_route_is_limited_and_launcher_marker_is_early(self):
        self.assertIn(b"Python-YTRipper Web UI", self.client.get("/").content[:4096])
        for asset in ("app.js", "draft.js", "presets.js", "ui.js", "app.css"):
            response = self.client.get("/assets/" + asset)
            self.assertEqual(response.status_code, 200)
            mime = "text/css" if asset.endswith(".css") else "text/javascript"
            self.assertEqual(response.headers["content-type"].split(";")[0], mime)
            self.assertTrue(response.content)
        for path in ("app.py", "html_shell.py", "app.js.map", "%2E%2E%2Fapi_app.py", "missing.js"):
            self.assertEqual(self.client.get("/assets/" + path).status_code, 404)


    def test_readiness_uses_only_the_draft_destination(self):
        health = HealthCheckService(which_fn=lambda name: f"/bin/{name}", import_spec_fn=lambda name: object())
        app = create_app(health_service=health, download_job_service=self.service)
        runtime = self.root / "runtime"
        good = self.root / "good"
        bad = self.root / "not-a-directory"
        bad.touch()
        with TestClient(app) as client, patch.object(preferences, "WEB_GUI_RUNTIME_DIR", runtime), \
             patch.object(preferences, "CONFIG_DIR", self.root), patch.dict(os.environ, QA_ROOT=str(self.root)):
            self.assertEqual(client.post("/api/readiness", json={}).status_code, 422)
            self.assertFalse(runtime.exists())
            for saved, active in ((bad, good), (good, bad)):
                with self.subTest(saved=saved):
                    original = json.dumps(dict(self.options, default_download_directory=str(saved)))
                    self.default.write_text(original)
                    self.assertEqual(client.get("/api/health").json()["ok"], saved == good)
                    options = dict(self.options, default_download_directory=f"$QA_ROOT/{active.name}")
                    result = client.post("/api/readiness", json=options).json()
                    self.assertEqual(result["ok"], active == good, result)
                    item = next(i for i in result["items"] if i["name"] == "download_directory")
                    self.assertEqual(item["details"]["path"], str(active.resolve()))
                    self.assertEqual(item["ok"], active == good)
                    self.assertEqual(self.default.read_text(), original)
            self.assertEqual(list(good.iterdir()), [])
            self.assertEqual(list((runtime / "jobs").iterdir()), [])
            self.assertFalse(self.service.list_jobs())

    def test_tab_owns_job(self):
        with self.tabs() as (a, b, submissions):
            destination = str(self.root / "A")
            a.fill("#download-dir", destination)
            a.click("#advanced summary")
            a.select_option("#abr-select", "128k")
            b.select_option("#preset-select", "ah")
            expect(b.locator("#download-dir")).to_have_value(str(self.root / "B"))
            self.assertEqual(self.client.get("/api/session-config").json()["options"], self.options)
            expect(b.locator("#save-config-btn")).to_be_disabled()
            b.select_option("#save-target", "1")
            b.click("#save-config-btn")
            expect(b.locator("#preset-status")).to_contain_text("Saved Custom Preset 1")
            self.assertEqual(self.client.get("/api/session-config").json()["options"], self.options)
            b.click("#apply-session-btn")
            expect(b.locator("#preset-status")).to_contain_text("Applied")
            before = self.client.get("/api/session-config").json()
            self.assertTrue(before["options"]["audio_only"])
            files = {path: path.read_bytes() for path in (self.default, self.audio, self.custom[1])}
            submissions.clear()

            a.fill("#url", VIDEO)
            a.click("#download-btn")
            expect(a.locator("#start-status")).to_contain_text(destination)
            a.fill("#download-dir", str(self.root / "later"))
            a.select_option("#output-select", "mp3")
            self.finish_jobs()
            [(path, body, job)] = submissions
            self.assertEqual(path, "/api/jobs")
            requested = dict(self.options, default_download_directory=destination, preferred_abr="128k")
            self.assertEqual(body, {"url": VIDEO, "options": requested})
            effective = dict(requested, preferred_abr="128kbps")
            self.assertEqual(job["download_dir"], destination)
            self.assertEqual(job["option_snapshot"], effective)
            stored = self.service.job_store.get_detail(job["job_id"])
            self.assertEqual(stored.summary.option_snapshot, effective)
            self.assertEqual(self.calls, [(VIDEO, effective)])
            self.assertEqual(before, self.client.get("/api/session-config").json())
            for path, data in files.items():
                self.assertEqual(path.read_bytes(), data)

            a.click("#save-config-btn")
            expect(a.locator("#preset-status")).to_contain_text("Saved Default profile")
            self.assertEqual(json.loads(self.default.read_bytes())["default_download_directory"], str(self.root / "later"))
            self.assertEqual(self.custom[1].read_bytes(), files[self.custom[1]])
            b.fill("#download-dir", str(self.root / "edited"))
            b.fill("#url", VIDEO)
            b.click("#download-btn")
            expect(b.locator("#start-status")).to_contain_text(str(self.root / "edited"))
            self.assertEqual(submissions[-1][1]["options"], dict(
                before["options"], default_download_directory=str(self.root / "edited"),
            ))

    def test_invalid_requests_never_dispatch(self):
        valid = dict(url=VIDEO, options=self.options)
        cases = [({"url": VIDEO}, "options"), (dict(valid, extra=1), "extra")]
        for url in (42, "", "https://example.com/watch?v=abc", "ftp://youtu.be/abc",
                    "https://youtube.com/watch", "https://youtube.com/channel/foo", "https://[bad"):
            cases.append((dict(valid, url=url), "url"))
        for key in self.options:
            incomplete = self.options.copy()
            del incomplete[key]
            cases.append((dict(valid, options=incomplete), key))
        for key, value in (
            ("other", True), ("autotag", "false"), ("audio_only", 1), ("preferred_fps", True),
            ("preferred_fps", 24), ("preferred_fps", "30"), ("preferred_abr", "121k"),
            ("preferred_resolution", "8k"), ("preferred_video_quality", "ultra"),
            ("preferred_audio_quality", "none"), ("visible_loglevel", "verbose"),
            ("default_download_directory", " "), ("preferred_format", "flac"),
        ):
            cases.append((dict(valid, options=dict(self.options, **{key: value})), key))
        for conflict in (dict(audio_mp3=True), dict(preferred_format="mp3"),
                         dict(audio_only=True, preferred_format="webm"),
                         dict(audio_only=True, audio_mp3=True, preferred_format="m4a"),
                         dict(audio_only=True, audio_mp3=True, donotconvert=True),
                         dict(preferred_format="mp4", donotconvert=True)):
            cases.append((dict(valid, options=dict(self.options, **conflict)), "options"))
        for body, field in cases:
            with self.subTest(body=body):
                response = self.client.post("/api/jobs", json=body)
                self.assertEqual(response.status_code, 422, response.text)
                self.assertIn(field, response.json()["detail"][0]["loc"])
        self.assertEqual(self.service.list_jobs(), [])
        self.assertFalse((self.root / "events").exists())
        self.assertFalse(self.service._threads)
        self.assertFalse(self.calls)

    def test_normalization_and_legacy_route(self):
        self.gate.set()
        self.client.post("/api/session-config", json={"updates": {"audio_only": True}})
        options = dict(self.options, preferred_format="webm", preferred_abr="128k",
                       default_download_directory="~/destination", autotag=True)
        with patch.dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root)):
            response = self.client.post("/api/jobs", json={
                "url": "https://www.youtube.com/playlist?list=PLabc", "options": options,
            })
        self.assertEqual(response.status_code, 200, response.text)
        job = response.json()
        self.assertEqual(job["job_kind"], "playlist")
        self.assertEqual(job["option_snapshot"], dict(
            options, default_download_directory=str(self.root / "destination"),
            preferred_abr="128kbps", save_results=True,
        ))
        legacy = self.client.post("/api/jobs/download", json={"url": VIDEO}).json()
        self.assertEqual(legacy["option_snapshot"], dict(self.options, audio_only=True))
        self.assertEqual(len(self.client.get("/api/jobs").json()), 2)
