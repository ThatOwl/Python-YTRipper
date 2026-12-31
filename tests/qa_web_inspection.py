"""Inspect URL through Chromium and Uvicorn, independent of discovery.

Default runs replace only external lookups. Set YTRIPPER_QA_LIVE=1 to
also inspect public metadata. No test requests a media download.
"""
import json
import os
import time
import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

from playwright.sync_api import expect
from pytubefix.query import StreamQuery

from tests import qa_web_acceptance
from tests.qa_web_jobs import VIDEO, WebFixture
from domain.video_fetcher import VideoFetcher
from infrastructure.url_handler import URLHandler


PLAYLIST = "https://www.youtube.com/playlist?list=PLK-wX9rC-lPPgFaXPQuyVX-WfW8EWHA_3"
TITLE = "Smoke <demo> & 東京"
INSPECT = "**/api/url/inspect"


def remote(response):
    return response.url.endswith("/api/url/inspect") and response.request.post_data_json["fetch_info"]


class Inspection(WebFixture):
    server_tabs = qa_web_acceptance.WebAcceptance.server_tabs

    @contextmanager
    def fixture(self):
        video = SimpleNamespace(title=TITLE, length=13, views=100, author="Fixture author",
                                description="Local only", thumbnail_url="", streams=StreamQuery([]))
        playlist = SimpleNamespace(title="Six fixtures", videos=[
            SimpleNamespace(title=f"Track {n}", length=20 + n) for n in range(1, 7)
        ])
        errors = []
        with patch.object(URLHandler, "is_accessible", return_value=True) as self.reachable, \
                patch.object(VideoFetcher, "get_video_obj", return_value=video) as self.video, \
                patch.object(VideoFetcher, "get_playlist_obj", return_value=playlist), \
                self.server_tabs() as (page, _):
            page.context.on("weberror", lambda exc: errors.append(str(exc.error)))
            yield page
            self.assertEqual(errors, [])
            self.assertEqual(self.service.list_jobs(), [])
            self.assertEqual(self.calls, [])

    def enter(self, page, url=VIDEO):
        with page.expect_response(INSPECT) as validation:
            page.fill("#url", url)
        self.assertEqual(validation.value.request.post_data_json,
                         dict(url=url, remote_check=False, fetch_info=False))
        self.assertTrue(validation.value.json()["supported"])
        expect(page.locator("#inspect-btn")).to_be_enabled()
        expect(page.locator("#download-btn")).to_be_enabled()

    def inspect(self, page, url=VIDEO, *, key=False, timeout=5000):
        button = page.get_by_role("button", name="Inspect URL", exact=True)
        with page.expect_response(remote, timeout=timeout) as response:
            if key:
                button.press("Enter")
            else:
                button.click()
        result = response.value
        self.assertEqual(result.request.post_data_json,
                         dict(url=url, remote_check=True, fetch_info=True))
        self.assertEqual(result.status, 200)
        payload = result.json()
        expect(page.locator("#inspector")).to_have_js_property("open", True)
        page.wait_for_function("""expected => {
            const raw = document.querySelector('#inspect-output').textContent;
            return raw.startsWith('{') && JSON.parse(raw).url === expected.url &&
                   JSON.parse(raw).info_fetched === expected.info_fetched;
        }""", arg=payload)
        self.assertEqual(json.loads(page.locator("#inspect-output").text_content()), payload)
        expect(page.locator("#download-btn")).to_be_enabled()
        return payload

    def test_video_keyboard_then_playlist_and_invalid_edit(self):
        with self.fixture() as page:
            page.select_option("#output-select", "webm")
            self.enter(page)
            self.reachable.assert_not_called()
            self.video.assert_not_called()
            result = self.inspect(page, key=True)
            self.assertTrue(result["info_fetched"])
            expect(page.locator("#inspect-summary strong")).to_have_text(TITLE)
            expect(page.locator("#inspect-readable")).to_contain_text("Fixture author")
            page.click("#inspector details summary")
            expect(page.locator("#inspect-output")).to_be_visible()
            self.enter(page, PLAYLIST)
            expect(page.locator("#inspect-output")).to_be_empty()
            expect(page.locator("#inspect-readable")).to_be_empty()
            result = self.inspect(page, PLAYLIST)
            self.assertEqual(result["item_count"], 6)
            expect(page.locator("#inspect-summary")).to_contain_text("Six fixtures")
            expect(page.locator("#inspect-summary")).to_contain_text("Items: 6")
            expect(page.locator(".inspect-preview-list li")).to_have_count(6)
            expect(page.locator(".inspect-preview-list li").last).to_contain_text("Track 6")
            page.fill("#url", "https://example.invalid/")
            expect(page.locator("#inspect-btn")).to_be_disabled()
            expect(page.locator("#download-btn")).to_be_disabled()
            expect(page.locator("#inspect-summary")).not_to_contain_text("Six fixtures")
            expect(page.locator("#output-select")).to_have_value("webm")

    def test_success_feedback_in_viewport(self):
        # to_be_visible alone passes for content below the fold. Measure before
        # any locator action that would automatically scroll to the result.
        with self.fixture() as tab:
            for width, height, zoom in ((1366, 768, 100), (390, 844, 100), (375, 667, 100),
                                        (360, 740, 100), (1280, 500, 100), (1366, 768, 150)):
                with self.subTest(viewport=(width, height), zoom=zoom):
                    mobile = width < 500
                    page = tab.context.browser.new_page(viewport={"width": width, "height": height},
                                                        is_mobile=mobile, has_touch=mobile)
                    try:
                        page.goto(tab.url)
                        page.evaluate("z => document.documentElement.style.zoom = z + '%'", zoom)
                        self.enter(page)
                        button = page.locator("#inspect-btn")
                        expect(button).to_be_in_viewport(ratio=1)
                        if mobile:
                            button.tap()
                        else:
                            button.click()
                        expect(page.locator("#inspect-summary")).to_contain_text(TITLE)
                        feedback = page.evaluate("""() => {
                            const result = {};
                            for (const id of ['action-output', 'inspect-summary', 'inspect-state-pill']) {
                                const element = document.getElementById(id);
                                if (!element.checkVisibility() || !element.textContent.trim()) continue;
                                const box = element.getBoundingClientRect();
                                result[id] = [Math.round(box.top), Math.round(box.bottom)];
                            }
                            return result;
                        }""")
                        print(width, height, zoom, feedback, flush=True)
                        self.assertTrue(any(0 <= top < bottom <= height
                                            for top, bottom in feedback.values()), feedback)
                    finally:
                        page.close()

    def test_unreachable_is_not_a_ready_preview(self):
        with self.fixture() as page:
            self.reachable.return_value = False
            self.enter(page)
            result = self.inspect(page)
            self.assertFalse(result["remotely_accessible"])
            self.assertFalse(result["info_fetched"])
            self.video.assert_not_called()
            expect(page.locator("#inspect-summary")).to_contain_text("Not reachable")
            self.assertNotEqual(page.locator("#inspect-state-pill").inner_text(), "Preview ready")
            self.assertNotIn("ok", page.locator("#action-output").get_attribute("class").split())

    def test_inspection_failure_then_retry_without_edits(self):
        with self.fixture() as page:
            self.enter(page)
            self.video.side_effect = RuntimeError("Fixture unavailable")
            failure = self.inspect(page)
            self.assertFalse(failure["info_fetched"])
            expect(page.locator("#action-output")).to_contain_text("Fixture unavailable")
            expect(page.locator("#inspect-state-pill")).to_have_text("Inspection issue")
            self.video.side_effect = None
            self.assertTrue(self.inspect(page)["info_fetched"])
            expect(page.locator("#inspect-summary")).to_contain_text(TITLE)
            expect(page.locator("#inspect-state-pill")).to_have_text("Preview ready")

    def test_pending_inspection_feedback_and_repeat_click(self):
        with self.fixture() as page:
            self.enter(page)
            pending = []
            page.route(INSPECT, lambda route: pending.append((route, route.fetch())), times=1)
            button = page.locator("#inspect-btn")
            with page.expect_request(INSPECT):
                button.click()
            for _ in range(100):
                if pending:
                    break
                page.wait_for_timeout(20)
            (route, response), = pending
            self.assertTrue(response.json()["info_fetched"])
            try:
                # The original response has not yet been delivered to the UI.
                with self.subTest(check="pending feedback"):
                    self.assertTrue(button.is_disabled() or button.get_attribute("aria-busy") == "true"
                                    or button.inner_text() != "Inspect URL"
                                    or page.locator("#action-output").is_visible(),
                                    "No pending state while inspection is outstanding")
                if button.is_enabled():
                    button.click()
            finally:
                route.fulfill(response=response)
            expect(page.locator("#inspect-summary")).to_contain_text(TITLE)
            self.assertEqual(self.reachable.call_count, 1, "Duplicate remote check")

    def test_server_failure_is_visible_then_retry_succeeds(self):
        with self.fixture() as page:
            self.enter(page)
            page.route(INSPECT, lambda route: route.fulfill(status=503, json={"detail": "Retry later"}),
                       times=1)
            page.click("#inspect-btn")
            expect(page.locator("#action-output")).to_contain_text("Retry later")
            expect(page.locator("#inspect-state-pill")).to_have_text("Inspection issue")
            expect(page.locator("#download-btn")).to_be_enabled()
            self.assertTrue(self.inspect(page)["info_fetched"])
            expect(page.locator("#inspect-summary")).to_contain_text(TITLE)
            expect(page.locator("#action-output")).not_to_contain_text("Retry later")

    @unittest.skipUnless(os.environ.get("YTRIPPER_QA_LIVE") == "1", "opt-in YouTube metadata check")
    def test_live_video_and_playlist(self):
        with self.server_tabs() as (page, _):
            for url, playlist in (("https://youtu.be/aqz-KE-bpKQ", False), (PLAYLIST, True)):
                with self.subTest(playlist=playlist):
                    self.enter(page, url)
                    start = time.monotonic()
                    result = self.inspect(page, url, timeout=90000)
                    print("playlist", playlist, "elapsed", round(time.monotonic() - start, 2),
                          "items", result["item_count"], flush=True)
                    self.assertTrue(result["info_fetched"], result["error"])
                    self.assertTrue(result["title"])
                    self.assertEqual(result["is_playlist"], playlist)
                    self.assertGreater(result["item_count"], 0)
                    expect(page.locator("#inspect-summary")).to_contain_text(result["title"])
                    if playlist:
                        expect(page.locator(".inspect-preview-list li")).to_have_count(
                            min(result["item_count"], 6))
            self.assertEqual(self.service.list_jobs(), [])
