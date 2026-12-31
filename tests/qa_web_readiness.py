"""Independent WEB-03 checks. Run alone with Chromium, FFmpeg and FFprobe."""
import json
import os
import shutil
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import expect

from tests import qa_web_acceptance
from tests.qa_web_jobs import VIDEO, WebFixture


class Readiness(WebFixture):
    server_tabs = qa_web_acceptance.WebAcceptance.server_tabs

    def valid_url(self, page):
        expect(page.locator("#download-dir")).to_be_enabled()
        page.locator("#url").evaluate("""(el, value) => {
            el.value = value;
            el.dispatchEvent(new Event('input'));
        }""", VIDEO)
        expect(page.locator("#download-btn")).to_be_enabled()

    def check(self, page):
        with page.expect_response("**/api/readiness") as response:
            page.click("#readiness-btn")
        self.assertEqual(response.value.status, 200)
        expect(page.locator("#readiness-btn")).to_be_enabled()
        return response.value.json()

    def test_real_asset_404_and_recovery(self):
        from web import api_app

        assets = self.root / "assets"
        shutil.copytree(api_app.ASSET_DIR, assets)
        with patch.object(api_app, "ASSET_DIR", assets), self.server_tabs() as (tab, _):
            names = {"app.css", "app.js", "draft.js", "presets.js", "ui.js"}
            page = tab.context.browser.new_page()
            responses = {}
            def record(response):
                path = urlsplit(response.url).path
                if path.startswith("/assets/"):
                    responses[path.split("/")[-1]] = response.status

            page.on("response", record)
            page.goto(tab.url)
            self.valid_url(page)
            self.assertEqual(responses, dict.fromkeys(names, 200))
            session = page.context.new_cdp_session(page)
            session.send("Network.setCacheDisabled", {"cacheDisabled": True})
            for name in sorted(names):
                with self.subTest(asset=name):
                    target = assets / name
                    content = target.read_bytes()
                    responses.clear()
                    target.unlink()
                    try:
                        page.reload()
                        expect(page.locator("#startup-error")).to_be_visible()
                        expect(page.locator("#download-btn")).to_be_disabled()
                        self.assertEqual(responses[name], 404)
                    finally:
                        target.write_bytes(content)
                    responses.clear()
                    page.reload()
                    self.valid_url(page)
                    self.assertEqual(responses, dict.fromkeys(names, 200))
                    expect(page.locator("#startup-error")).to_be_hidden()
            self.assertFalse(self.service.list_jobs())

    def test_control_bounds_theme_and_reflow(self):
        with self.server_tabs() as (tab, _):
            for width, height in ((1366, 768), (390, 844), (320, 640)):
                page = tab.context.browser.new_page(viewport={"width": width, "height": height},
                                                    is_mobile=width < 500, color_scheme="light")
                page.goto(tab.url)
                for theme in ("light", "dark"):
                    with self.subTest(width=width, theme=theme):
                        if theme == "dark":
                            page.click("#theme-toggle-btn")
                            page.goto(tab.url)
                        expect(page.locator("html")).to_have_attribute("data-theme", theme)
                        expect(page.locator("#health-summary")).to_have_text("App checks passed")
                        self.valid_url(page)
                        self.assertEqual(page.evaluate("scrollY"), 0)
                        bounds = []
                        for control in ("url", "output-select", "download-dir", "download-btn"):
                            item = page.locator("#" + control)
                            expect(item).to_be_enabled()
                            expect(item).to_be_visible()
                            box = item.bounding_box()
                            bounds.append(round(box["y"] + box["height"]))
                            self.assertGreaterEqual(min(box["x"], box["y"]), 0)
                            self.assertLessEqual(box["x"] + box["width"], width)
                            self.assertLessEqual(box["y"] + box["height"], height, bounds)
                            if control == "url":
                                item.focus()
                            else:
                                page.keyboard.press("Tab")
                                expect(item).to_be_focused()
                        print(width, height, theme, bounds)
                page.fill("#download-dir", str(self.root / ("長" * 140)))
                for zoom in ("100%", "150%", "200%"):
                    with self.subTest(width=width, zoom=zoom):
                        page.evaluate("z => document.documentElement.style.zoom = z", zoom)
                        self.assertEqual(page.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                page.close()

    @unittest.skipUnless(os.name == "posix", "uses executable symlinks in a temporary PATH")
    def test_one_missing_tool_at_a_time(self):
        tools = {name: shutil.which(name) for name in ("ffmpeg", "ffprobe")}
        self.assertTrue(all(tools.values()), tools)
        with self.server_tabs() as (page, _):
            self.valid_url(page)
            for missing, present in (("ffmpeg", "ffprobe"), ("ffprobe", "ffmpeg")):
                folder = self.root / missing
                folder.mkdir()
                (folder / present).symlink_to(tools[present])
                with self.subTest(missing=missing), patch.dict(os.environ, PATH=str(folder)):
                    page.reload()
                    self.valid_url(page)
                    expect(page.locator("#health-warning")).to_contain_text(missing + " is missing")
                    report = self.check(page)
                    self.assertFalse(report["ok"])
                    self.assertEqual([i["name"] for i in report["items"] if not i["ok"]],
                                     [missing + "_binary"])
                    expect(page.locator("#readiness-status")).to_contain_text(missing + " is missing")
                    expect(page.locator("#download-btn")).to_be_disabled()
                    (folder / missing).symlink_to(tools[missing])
                    self.assertTrue(self.check(page)["ok"])
                    expect(page.locator("#download-btn")).to_be_enabled()
                    page.click("#diagnostics-btn")
                    page.click("#health-refresh-btn")
                    expect(page.locator("#health-warning")).to_be_hidden()

    @unittest.skipUnless(os.name == "posix" and os.geteuid() != 0, "needs non-root POSIX permissions")
    def test_saved_and_draft_permissions_and_retry(self):
        locked = self.root / "locked"
        locked.mkdir()
        good = self.root / "Música 東京"
        locked.chmod(0o500)
        self.addCleanup(locked.chmod, 0o700)
        with self.assertRaises(PermissionError):
            (locked / "control").touch()
        with self.server_tabs() as (page, _):
            self.valid_url(page)
            entry = page.locator("#download-dir")
            start = page.locator("#download-btn")
            saved = dict(self.options, default_download_directory=str(locked))
            self.default.write_text(json.dumps(saved))
            page.click("#diagnostics-btn")
            page.click("#health-refresh-btn")
            expect(page.locator("#health-warning")).to_contain_text(str(locked))
            page.click("#diagnostics-btn")
            entry.fill(str(good))
            self.assertFalse(good.exists())
            self.assertTrue(self.check(page)["ok"])
            self.assertEqual(list(good.iterdir()), [])
            expect(start).to_be_enabled()
            with page.expect_response(lambda r: r.request.method == "POST" and
                                      r.url.endswith("/api/jobs")) as submission:
                start.click()
            self.assertEqual(submission.value.json()["download_dir"], str(good))
            self.finish_jobs()
            self.assertEqual(self.calls[0][1]["default_download_directory"], str(good))
            self.default.write_text(json.dumps(dict(self.options, default_download_directory=str(good))))
            before = self.default.read_bytes()
            page.click("#diagnostics-btn")
            page.click("#health-refresh-btn")
            expect(page.locator("#health-warning")).to_be_hidden()
            page.click("#diagnostics-btn")
            entry.fill(str(locked))
            self.assertFalse(self.check(page)["ok"])
            expect(page.locator("#readiness-status")).to_contain_text(str(locked))
            expect(start).to_be_disabled()
            expect(entry).to_have_value(str(locked))
            locked.chmod(0o700)
            self.assertTrue(self.check(page)["ok"])
            expect(start).to_be_enabled()
            self.assertEqual(list(locked.iterdir()), [])
            self.assertEqual(self.default.read_bytes(), before)
            self.assertEqual(len(self.service.list_jobs()), 1)

    @staticmethod
    def release(page, held):
        route, response = held
        with page.expect_response(lambda r: r.request == route.request) as delivered:
            route.fulfill(response=response)
        delivered.value.finished()
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")

    def test_ready_reply_after_edit_and_newer_check(self):
        with self.server_tabs() as (page, _):
            self.valid_url(page)
            entry = page.locator("#download-dir")
            status = page.locator("#readiness-status")
            blocked = self.root / "file"
            blocked.touch()
            current = self.root / "current"
            entry.fill(str(blocked))
            held = []
            page.route("**/api/readiness", lambda route: held.append((route, route.fetch())), times=1)
            page.click("#readiness-btn")
            for _ in range(100):
                if held:
                    break
                page.wait_for_timeout(20)
            old, = held
            self.assertFalse(old[1].json()["ok"])
            expect(page.locator("#download-btn")).to_be_disabled()
            entry.fill(str(current))
            page.select_option("#output-select", "webm")
            self.assertTrue(self.check(page)["ok"])
            expect(status).to_contain_text(str(current))
            self.release(page, old)
            expect(status).to_contain_text(str(current))
            expect(status).to_contain_text("passed")
            expect(entry).to_have_value(str(current))
            expect(page.locator("#output-select")).to_have_value("webm")
            expect(page.locator("#download-btn")).to_be_enabled()
            self.assertFalse(self.service.list_jobs())

    def test_older_poll_after_start_keeps_focused_job(self):
        # Hold a real, empty history response, then deliver it after the
        # acceptance refresh. The next interval must not mask focus loss.
        with self.server_tabs() as (page, _):
            self.valid_url(page)
            held = []
            page.route("**/api/jobs", lambda route: held.append((route, route.fetch())), times=1)
            for _ in range(200):
                if held:
                    break
                page.wait_for_timeout(20)
            old, = held
            self.assertEqual(old[1].json(), [])
            with page.expect_response(lambda r: r.request.method == "POST" and
                                      r.url.endswith("/api/jobs")) as submitted:
                page.click("#download-btn")
            job_id = submitted.value.json()["job_id"]
            expect(page.locator("#start-status")).to_contain_text(job_id)
            card = page.locator(f'[data-job-id="{job_id}"]')
            expect(card).to_be_visible()
            expect(page.locator("#job-detail-output summary")).to_be_visible()
            card.focus()
            expect(card).to_be_focused()
            self.release(page, old)
            self.finish_jobs()
            self.assertEqual(len(self.calls), 1)
            self.assertEqual(self.service.list_jobs()[0].job_id, job_id)
            state = (card.count(), page.evaluate("document.activeElement.dataset.jobId"))
            message = page.locator("#jobs-output").inner_text()
            expect(page.locator("#start-status")).to_contain_text(job_id)
            expect(card).to_be_visible(timeout=5000)
            self.assertEqual(state, (1, job_id), message)
            expect(card).to_be_focused()

    def test_long_path_keeps_focus_through_health_and_history_poll(self):
        with self.server_tabs() as (page, _):
            self.valid_url(page)
            field = page.locator("#download-dir")
            path = str(self.root / ("música" * 25))
            field.fill(path)
            field.evaluate("(el) => el.setSelectionRange(3, 10)")
            with page.expect_response("**/api/health", timeout=14000) as health:
                with page.expect_response("**/api/jobs", timeout=5000) as history:
                    pass
            self.assertTrue(health.value.json()["ok"])
            self.assertEqual(history.value.json(), [])
            expect(field).to_be_focused()
            expect(field).to_have_value(path)
            self.assertEqual(field.evaluate("el => [el.selectionStart,el.selectionEnd]"), [3, 10])
            self.assertFalse(Path(path).exists())
            self.assertFalse((self.root / "web").exists())
            self.assertFalse((self.root / "default").exists())

    @unittest.skipUnless(os.name == "posix" and os.geteuid() != 0, "needs non-root POSIX permissions")
    def test_write_access_lost_after_successful_check(self):
        from domain.video_fetcher import VideoFetcher
        from infrastructure.url_handler import URLHandler

        target = self.root / "revoked"
        target.mkdir()
        self.addCleanup(target.chmod, 0o700)
        video = SimpleNamespace(watch_url=VIDEO, title="Local fixture", length=1)
        # Use the normal job and staging paths. Only remote lookup is replaced.
        with patch.object(self.service, "_download_runner", None), \
                patch.object(URLHandler, "is_accessible", return_value=True), \
                patch.object(VideoFetcher, "get_video_obj", return_value=video), \
                self.server_tabs() as (page, _):
            self.valid_url(page)
            page.fill("#download-dir", str(target))
            self.assertTrue(self.check(page)["ok"])
            target.chmod(0o500)
            with page.expect_response(lambda r: r.request.method == "POST" and
                                      r.url.endswith("/api/jobs")) as submitted:
                page.click("#download-btn")
            job_id = submitted.value.json()["job_id"]
            self.assertTrue(self.service.wait_for_job(job_id, timeout=6))
            detail = self.service.get_job_detail(job_id)
            self.assertEqual(detail.summary.status, "failed")
            self.assertIn("Permission denied", detail.items[0].error)
            self.assertFalse(detail.items[0].tagging_package_path)
            self.assertEqual(list(target.iterdir()), [])
            expect(page.locator("#job-detail-output")).to_contain_text("Permission denied")
            self.assertFalse(self.check(page)["ok"])
            expect(page.locator("#download-btn")).to_be_disabled()
