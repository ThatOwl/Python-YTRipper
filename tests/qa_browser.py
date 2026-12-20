"""Reproduce out-of-order inspection in Chromium without a server or YouTube."""

import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from source.web.html_shell import render_index_html


class BrowserSmoke(unittest.TestCase):
    def test_slow_inspection_cannot_invalidate_new_url(self):
        first = "https://youtu.be/aqz-KE-bpKQ"
        second = "https://youtu.be/BaW_jenozKc"
        pending = []

        def intercept(route):
            path = urlsplit(route.request.url).path
            if path == "/":
                route.fulfill(content_type="text/html", body=render_index_html())
            elif path == "/api/url/inspect":
                data = route.request.post_data_json
                if data["remote_check"]:
                    pending.append(route)
                else:
                    route.fulfill(json={"url": data["url"], "looks_like_youtube_url": True})
            else:
                route.fulfill(json=[] if path in ("/api/jobs", "/api/presets") else {})

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.route("**/*", intercept)
            page.goto("http://qa.invalid/")
            field = page.locator("#url")
            start = page.locator("#download-btn")
            field.fill(first)
            expect(start).to_be_enabled()
            with page.expect_request("**/api/url/inspect"):
                page.locator("#inspect-btn").click()
            field.fill(second)
            expect(start).to_be_enabled()
            self.assertEqual(len(pending), 1)
            self.assertEqual(pending[0].request.post_data_json["url"], first)
            with page.expect_response("**/api/url/inspect"):
                pending[0].fulfill(json={"url": first, "looks_like_youtube_url": True, "title": "First"})
            page.wait_for_load_state("networkidle")
            self.assertEqual(field.input_value(), second)
            self.assertTrue(start.is_enabled(), page.locator("#inspect-state-body").inner_text())
            browser.close()
