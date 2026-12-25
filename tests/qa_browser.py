"""Chromium request timing and draft checks without a server or YouTube."""

import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from source.utility.utils import DownloadOptions
from source.web.html_shell import ASSET_DIR, ASSET_TYPES, render_index_html


FIRST = "https://youtu.be/aqz-KE-bpKQ"
SECOND = "https://youtu.be/BaW_jenozKc"


class BrowserSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.page.route("**/*", self.intercept)
        self.options = DownloadOptions(default_download_directory="/tmp/initial").to_dict()
        self.local_pending = False
        self.fail_history = False
        self.health = {"ok": True, "items": [
            {"name": name, "message": "Available", "ok": True, "details": {"path": "/tmp/" + name}}
            for name in ("ffmpeg_binary", "ffprobe_binary", "web_runtime_directory",
                         "config_directory", "python_dependencies")
        ]}
        self.pending = []
        self.posts = []
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.field = self.page.locator("#url")
        self.start = self.page.locator("#download-btn")
        self.status = self.page.locator("#start-status")
        self.output = self.page.locator("#output-select")

    def tearDown(self):
        self.assertEqual(self.errors, [])

    @staticmethod
    def preset(options, revision="original"):
        return dict(id="default", label="Default profile", path="/tmp/default.json", kind="default",
                    writable=True, options=options, warnings=[], revision=revision, status="ready")

    def intercept(self, route):
        request = route.request
        path = urlsplit(request.url).path
        if path == "/":
            route.fulfill(content_type="text/html", body=render_index_html())
        elif path.startswith("/assets/"):
            name = path.removeprefix("/assets/")
            route.fulfill(content_type=ASSET_TYPES[name], path=ASSET_DIR / name)
        elif path == "/api/health":
            route.fulfill(json=self.health)
        elif path == "/api/session-config":
            route.fulfill(json={"options": self.options, "save_target": self.preset(self.options)})
        elif path == "/api/presets":
            route.fulfill(json=[
                {"id": "ah", "label": "Audio High", "kind": "immutable"},
                {"id": "0", "label": "Custom 0", "kind": "custom"},
            ])
        elif path.startswith("/api/presets/"):
            self.posts.append(route)
        elif path == "/api/url/inspect":
            data = request.post_data_json
            if data["remote_check"] or self.local_pending:
                self.pending.append(route)
            else:
                route.fulfill(json={"url": data["url"], "looks_like_youtube_url": True})
        elif request.method == "POST":
            self.posts.append(route)
        elif path == "/api/jobs":
            route.fulfill(status=503 if self.fail_history else 200, json=[])
        else:
            route.fulfill(json={})

    def open(self):
        self.page.goto("http://qa.invalid/")
        self.field.fill(FIRST)

    def held_route(self, routes, index=0):
        # The request event can fire one event-loop turn before the route handler.
        for _ in range(100):
            if len(routes) > index:
                return routes[index]
            self.page.wait_for_timeout(10)
        self.fail("Request was not intercepted")

    def held_inspection(self):
        self.held_route(self.pending)
        return self.pending.pop()

    def hold_request(self, path, action):
        index = len(self.posts)
        with self.page.expect_request("**" + path):
            action()
        route = self.held_route(self.posts, index)
        self.assertEqual(urlsplit(route.request.url).path, path)
        return route

    def test_cold_load_reload_and_missing_assets(self):
        self.open()
        expect(self.start).to_be_enabled()
        session = self.page.context.new_cdp_session(self.page)
        session.send("Network.setCacheDisabled", {"cacheDisabled": True})
        self.page.reload()
        expect(self.field).to_be_enabled()
        self.field.fill(SECOND)
        expect(self.start).to_be_enabled()
        for asset in ("draft.js", "app.css"):
            with self.subTest(asset=asset):
                self.page.route(f"**/assets/{asset}", lambda route: route.fulfill(status=404), times=1)
                self.page.reload()
                expect(self.page.locator("#startup-error")).to_be_visible()
                expect(self.start).to_be_disabled()

    def test_layout_keyboard_and_diagnostics(self):
        for width, height in ((1366, 768), (390, 844)):
            with self.subTest(width=width):
                self.page.set_viewport_size({"width": width, "height": height})
                self.page.goto("http://qa.invalid/")
                expect(self.field).to_be_enabled()
                # Insert text without focus or Playwright scrolling the field into view.
                self.field.evaluate("""(input, url) => {
                    input.value = url;
                    input.dispatchEvent(new Event('input'));
                }""", FIRST)
                expect(self.start).to_be_enabled()
                self.assertEqual(self.page.evaluate("window.scrollY"), 0)
                controls = [self.field, self.output, self.page.locator("#download-dir"), self.start]
                edges = []
                for control in controls:
                    expect(control).to_be_visible()
                    expect(control).to_be_enabled()
                    box = control.bounding_box()
                    self.assertGreaterEqual(min(box["x"], box["y"]), 0)
                    self.assertLessEqual(box["x"] + box["width"], width)
                    edges.append(round(box["y"] + box["height"]))
                print(f"{width} x {height} bottom edges {edges}")
                self.assertLessEqual(max(edges), height)
                self.field.focus()
                for control in controls[1:]:
                    self.page.keyboard.press("Tab")
                    expect(control).to_be_focused()
                theme = self.page.locator("html")
                before = theme.get_attribute("data-theme")
                self.assertIn(before, ("light", "dark"))
                self.page.click("#theme-toggle-btn")
                expect(theme).to_have_attribute("data-theme", "dark" if before == "light" else "light")
                self.page.click("#advanced summary")
                self.page.click("#diagnostics-btn")
                expect(self.page.locator("#health-output")).to_be_visible()
                expect(self.page.locator("#quality-select")).to_be_visible()
                self.page.click("#diagnostics-btn")
                expect(self.page.locator("#health-output")).to_be_hidden()
                expect(self.page.locator("#quality-select")).to_be_visible()
                self.page.fill("#download-dir", "/" + "long" * 150)
                self.page.evaluate("document.documentElement.style.zoom = '150%'")
                self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_draft_check_ignores_stale_success_and_failure_and_allows_retry(self):
        self.open()
        check = self.page.locator("#readiness-btn")
        status = self.page.locator("#readiness-status")
        folder = self.page.locator("#download-dir")
        expect(self.start).to_be_enabled()
        first = self.hold_request("/api/readiness", check.click)
        self.assertEqual(first.request.post_data_json, self.options)
        expect(self.start).to_be_disabled()
        folder.fill("/tmp/second")
        folder.fill("/tmp/initial")
        second = self.hold_request("/api/readiness", check.click)
        success = {"ok": True, "items": [
            {"name": "download_directory", "ok": True, "details": {"path": "/tmp/initial"}},
        ]}
        failure = {"ok": False, "items": [
            {"name": "download_directory", "ok": False, "message": "Access denied",
             "details": {"path": "/tmp/initial"}},
        ]}
        second.fulfill(json=failure)
        expect(status).to_contain_text("Access denied")
        with self.page.expect_response("**/api/readiness") as response:
            first.fulfill(json=success)
        response.value.finished()
        expect(status).to_contain_text("Access denied")
        expect(folder).to_have_value("/tmp/initial")
        expect(self.start).to_be_disabled()
        retry = self.hold_request("/api/readiness", check.click)
        retry.fulfill(json=success)
        expect(status).to_contain_text("passed")
        expect(self.start).to_be_enabled()
        late = self.hold_request("/api/readiness", check.click)
        self.page.locator("#autotag").click()
        expect(status).to_contain_text("Optional")
        with self.page.expect_response("**/api/readiness") as response:
            late.fulfill(status=503, json={"detail": "Old error"})
        response.value.finished()
        expect(status).to_contain_text("Optional")
        expect(self.start).to_be_enabled()
        current = self.hold_request("/api/readiness", check.click)
        self.assertTrue(current.request.post_data_json["autotag"])
        current.fulfill(status=503, json={"detail": "Unavailable"})
        expect(status).to_contain_text("Unavailable")
        expect(check).to_be_enabled()
        expect(self.page.locator("#autotag")).to_be_checked()

    def test_passive_warning_visible_with_diagnostics_closed(self):
        self.health = {"ok": False, "items": [
            {"name": "ffprobe_binary", "ok": False, "message": "Add ffprobe to PATH"},
            {"name": "default_download_directory", "ok": False, "message": "Choose another folder",
             "details": {"path": "/tmp/bad"}},
        ]}
        self.open()
        expect(self.page.locator("#health-output")).to_be_hidden()
        warning = self.page.locator("#health-warning")
        expect(warning).to_be_visible()
        expect(warning).to_contain_text("Add ffprobe to PATH")
        expect(warning).to_contain_text("/tmp/bad")
        self.health = {"ok": True, "items": []}
        self.page.click("#diagnostics-btn")
        self.page.click("#health-refresh-btn")
        expect(warning).to_be_hidden()

    def test_polling_preserves_focus_and_review_details(self):
        self.page.route("**/api/jobs", lambda r: r.fulfill(json=[{"job_id": "job1", "status": "completed"}]))
        self.page.route("**/api/jobs/job1", lambda r: r.fulfill(json={
            "summary": {"option_snapshot": self.options},
            "items": [{"tagging_status": "review", "tagging_reason": "Check the file"}],
            "events": [{"event_type": "completed", "message": "Done"}],
        }))
        self.open()
        expect(self.page.locator("#job-detail-output")).to_contain_text("Check the file")
        for locator in (self.field, self.page.locator(".job-card"), self.page.locator("#job-detail-output summary")):
            locator.focus()
            with self.page.expect_response("**/api/jobs/job1"):
                pass
            expect(locator).to_be_focused()
        self.page.keyboard.press("Enter")
        expect(self.page.locator("#job-detail-output pre")).to_contain_text("preferred_format")

    def test_slow_inspection_cannot_invalidate_new_url(self):
        self.open()
        expect(self.start).to_be_enabled()
        with self.page.expect_request("**/api/url/inspect"):
            self.page.click("#inspect-btn")
        self.field.fill(SECOND)
        expect(self.start).to_be_enabled()
        self.assertEqual(len(self.pending), 1)
        route = self.held_inspection()
        self.assertEqual(route.request.post_data_json["url"], FIRST)
        with self.page.expect_response("**/api/url/inspect"):
            route.fulfill(json={"url": FIRST, "looks_like_youtube_url": True, "title": "First"})
        self.page.wait_for_load_state("networkidle")
        self.assertEqual(self.field.input_value(), SECOND)
        self.assertTrue(self.start.is_enabled(), self.page.locator("#inspect-state-body").inner_text())

    def submit(self):
        return self.hold_request("/api/jobs", self.start.click)

    def test_initialization_and_conflicting_raw_preset(self):
        self.options = {}
        self.open()
        expect(self.page.locator("#url-status")).to_contain_text("Looks like")
        expect(self.start).to_be_disabled()
        self.options = DownloadOptions(audio_only=True, audio_mp3=True, donotconvert=True,
                                       prepare_tagging=True, show_preset=True).to_dict()
        self.page.click("#retry-config")
        expect(self.output).to_have_value("")
        expect(self.start).to_be_disabled()
        self.output.select_option("raw-audio")
        expect(self.start).to_be_enabled()
        expect(self.page.locator("#draft-effects")).to_contain_text("Prepare tagging only")
        self.page.fill("#download-dir", "/tmp/changed")
        expect(self.page.locator("#save-config-btn")).to_be_enabled()
        self.page.once("dialog", lambda dialog: dialog.dismiss())
        self.page.select_option("#preset-select", "ah")
        expect(self.page.locator("#preset-select")).to_have_value("default")
        route = self.submit()
        self.assertEqual(route.request.post_data_json["options"], dict(
            self.options, audio_mp3=False, default_download_directory="/tmp/changed",
        ))
        route.fulfill(status=422, json={"detail": [{"loc": ["body", "options", "preferred_fps"], "msg": "Bad FPS"}]})
        expect(self.status).to_contain_text("options.preferred_fps")

    def test_edits_during_save_and_failed_load_preserve_tab(self):
        self.options.update(donotconvert=True, prepare_tagging=True, preferred_fps=60)
        self.open()
        expect(self.output).to_have_value("raw-video")
        save_button = self.page.locator("#save-config-btn")
        self.page.fill("#download-dir", "/tmp/submitted")
        save = self.hold_request("/api/presets/default", save_button.click)
        self.assertEqual(save.request.method, "PUT")
        body = save.request.post_data_json
        self.assertEqual(body["expected_revision"], "original")
        self.assertEqual(body["options"], dict(self.options, default_download_directory="/tmp/submitted"))
        self.page.fill("#download-dir", "/tmp/keep")
        save.fulfill(json=self.preset(body["options"], "new"))
        expect(save_button).to_be_enabled()
        expect(self.page.locator("#config-form-note")).to_contain_text("Unsaved")
        retry = self.hold_request("/api/presets/default", save_button.click)
        self.assertEqual(retry.request.post_data_json["expected_revision"], "new")
        retry.fulfill(status=503, json={"detail": "Disk full"})
        expect(self.page.locator("#preset-status")).to_contain_text("Disk full")
        expect(self.page.locator("#config-form-note")).to_contain_text("Unsaved")
        self.page.once("dialog", lambda dialog: dialog.accept())
        load = self.hold_request("/api/presets/ah", lambda: self.page.select_option("#preset-select", "ah"))
        load.fulfill(status=400, json={"detail": "Load failed"})
        expect(self.page.locator("#preset-select")).to_have_value("default")
        expect(self.page.locator("#download-dir")).to_have_value("/tmp/keep")
        route = self.submit()
        self.assertEqual(route.request.post_data_json["options"], dict(
            self.options, default_download_directory="/tmp/keep",
        ))
        route.fulfill(status=503, json={"detail": "Unavailable"})
        expect(self.status).to_contain_text("Unavailable")

    def test_superseded_preset_reads_do_not_redirect_save(self):
        self.open()
        expect(self.start).to_be_enabled()
        for status in (200, 503):
            first = self.hold_request("/api/presets/ah", lambda: self.page.select_option("#preset-select", "ah"))
            second = self.hold_request("/api/presets/0", lambda: self.page.select_option("#preset-select", "0"))
            second.fulfill(json=dict(self.preset(self.options), id="0", label="Custom 0", kind="custom"))
            expect(self.page.locator("#save-target")).to_have_value("0")
            first.fulfill(status=status, json=dict(self.preset(self.options), id="ah", writable=False))
            self.page.wait_for_load_state("networkidle")
            expect(self.page.locator("#preset-select")).to_have_value("0")
            expect(self.page.locator("#preset-status")).to_be_hidden()
            save = self.hold_request("/api/presets/0", self.page.locator("#save-config-btn").click)
            save.fulfill(status=503, json={"detail": "Disk full"})
            expect(self.page.locator("#preset-status")).to_contain_text("Disk full")

    def test_preserve_webm_and_choose_audio(self):
        self.options.update(preferred_format="webm", preferred_audio_quality="low",
                            preferred_video_quality="high", prepare_tagging=True)
        self.open()
        expect(self.output).to_have_value("webm")
        self.page.fill("#download-dir", "/tmp/edited")
        route = self.submit()
        self.assertEqual(route.request.post_data_json["options"], dict(
            self.options, default_download_directory="/tmp/edited",
        ))
        route.abort()
        expect(self.status).to_contain_text("Check history")
        for choice in ("mp3", "m4a", "video"):
            self.output.select_option(choice)
            route = self.submit()
            opts = route.request.post_data_json["options"]
            self.assertEqual((opts["audio_only"], opts["audio_mp3"], opts["preferred_format"],
                              opts["donotconvert"]), (choice != "video", choice == "mp3", "", False))
            route.fulfill(status=400, json={"detail": "Rejected"})
            expect(self.start).to_be_enabled()

    def test_pending_submit_and_history_failure(self):
        self.open()
        self.page.check("#autotag")
        expect(self.page.locator("#save-results")).to_be_checked()
        expect(self.page.locator("#draft-effects")).to_contain_text("Single videos omit")
        route = self.hold_request("/api/jobs", self.start.dblclick)
        expect(self.status).to_contain_text("Submitting")
        self.field.fill(SECOND)
        self.page.fill("#download-dir", "/tmp/later")
        expect(self.page.locator("#url-status")).to_contain_text("Looks like")
        expect(self.start).to_be_disabled()
        self.assertEqual(len(self.posts), 1)
        self.assertEqual(route.request.post_data_json["url"], FIRST)
        self.assertEqual(route.request.post_data_json["options"], dict(self.options, autotag=True))
        route.fulfill(status=503, json={"detail": "Storage full"})
        expect(self.status).to_contain_text("Storage full")
        expect(self.start).to_be_enabled()
        self.fail_history = True
        retry = self.submit()
        retry.fulfill(json={"job_id": "job-123", "option_snapshot": retry.request.post_data_json["options"],
                            "download_dir": "/tmp/later"})
        expect(self.status).to_contain_text("History refresh failed")
        expect(self.status).to_contain_text("job-123")
        expect(self.page.locator("#download-dir")).to_have_value("/tmp/later")
        self.fail_history = False
        self.page.click("#refresh-jobs")
        expect(self.page.locator("#refresh-jobs")).to_be_hidden()
        expect(self.status).to_contain_text("job-123")
        expect(self.status).not_to_contain_text("History refresh failed")
        self.assertEqual(len(self.posts), 2)

    def test_no_fallback_to_legacy_server(self):
        self.open()
        for code in (404, 405):
            route = self.submit()
            route.fulfill(status=code, json={"detail": "Old server"})
            expect(self.status).to_contain_text("restart")
            expect(self.start).to_be_enabled()
        self.assertEqual([urlsplit(r.request.url).path for r in self.posts], ["/api/jobs"] * 2)

    def test_superseded_local_and_remote_success_and_failure(self):
        self.open()
        expect(self.start).to_be_enabled()
        for local in (True, False):
            for status in (200, 503):
                with self.subTest(local=local, status=status):
                    if local:
                        self.field.fill(SECOND)
                        self.local_pending = True
                        with self.page.expect_request("**/api/url/inspect"):
                            self.field.fill(FIRST)
                    else:
                        with self.page.expect_request("**/api/url/inspect"):
                            self.page.click("#inspect-btn")
                    stale = self.held_inspection()
                    self.local_pending = False
                    self.assertEqual(stale.request.post_data_json["url"], FIRST)
                    self.assertEqual(stale.request.post_data_json["remote_check"], not local)
                    self.field.fill(SECOND)
                    expect(self.start).to_be_disabled()
                    self.field.fill(FIRST)
                    expect(self.start).to_be_disabled()
                    expect(self.start).to_be_enabled()
                    with self.page.expect_request("**/api/url/inspect"):
                        self.page.click("#inspect-btn")
                    self.held_inspection().fulfill(json={
                        "url": FIRST, "looks_like_youtube_url": True, "title": "Current title",
                    })
                    expect(self.page.locator("#inspect-summary")).to_contain_text("Current title")
                    with self.page.expect_response("**/api/url/inspect"):
                        stale.fulfill(status=status, json={"url": FIRST, "looks_like_youtube_url": False,
                                                          "title": "Stale title", "detail": "Stale failure"})
                    self.page.wait_for_load_state("networkidle")
                    self.assertEqual(self.field.input_value(), FIRST)
                    self.assertTrue(self.start.is_enabled())
                    expect(self.page.locator("#url-status")).to_contain_text("Looks like")
                    expect(self.page.locator("#inspect-output")).to_contain_text("Current title")
                    expect(self.page.locator("#action-output")).to_contain_text("Current title")
