"""Named preset HTTP and browser checks using only disposable files."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect

from tests.qa_web_jobs import WebFixture
from utility import preferences


class PresetRequests(WebFixture):
    def files(self):
        return {p.name: p.read_bytes() for p in self.root.iterdir() if p.is_file()}

    def load(self, name):
        response = self.client.get(f"/api/presets/{name}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def save(self, target, options, **extra):
        return self.client.put("/api/presets/" + target["id"], json={
            "options": options, "expected_revision": target["revision"], **extra,
        })

    def test_catalog_round_trip_and_identity(self):
        initial = self.client.get("/api/session-config").json()
        self.assertEqual(initial["save_target"], self.load("default"))
        audio = self.load("ah")
        self.assertFalse(audio["writable"])
        options = dict(audio["options"], save_results=False, preferred_abr="128k")
        for key, path, identity, status in (
            ("default", self.default, "default", "ready"),
            ("0", self.custom[0], "slot_zero", "ready"),
            ("1", self.custom[1], "1", "empty"),
            ("2", self.custom[2], "2", "missing"),
        ):
            with self.subTest(key=key):
                before = self.files()
                target = self.load(key)
                self.assertEqual(target["status"], status)
                self.assertEqual(before, self.files())
                result = self.save(target, options)
                self.assertEqual(result.status_code, 200, result.text)
                saved = result.json()
                self.assertEqual(saved, self.load(key))
                self.assertNotEqual(saved["revision"], target["revision"])
                self.assertEqual(saved["options"], dict(options, current_preset=identity,
                                                        save_results=True, preferred_abr="128kbps"))
                expected = saved["options"].copy()
                if key == "0":
                    expected["extra"] = [7]
                self.assertEqual(json.loads(path.read_bytes()), expected)
                before[path.name] = path.read_bytes()
                self.assertEqual(self.files(), before)
                self.assertEqual(self.client.get("/api/session-config").json()["options"], initial["options"])

    def test_only_named_writable_targets_and_complete_drafts(self):
        before = self.files()
        self.assertEqual(self.save(self.load("ah"), self.options).status_code, 403)
        target = self.load("default")
        for key in ("10", "true", "00", "defaults", "audio.json", "unknown", "..%2Fdefault.json"):
            self.assertEqual(self.save(dict(target, id=key), self.options).status_code, 404)
        for options in ({"audio_only": True}, dict(self.options, audio_only="false"),
                        dict(self.options, extra=True), dict(self.options, audio_mp3=True)):
            self.assertEqual(self.save(target, options).status_code, 422)
        for extra in (dict(confirm_replace="true"), dict(path=str(self.default)), dict(expected_revision=5)):
            self.assertEqual(self.save(target, self.options, **extra).status_code, 422)
        self.assertEqual(self.client.put("/api/presets/default", json={"options": self.options}).status_code, 422)
        self.assertEqual(before, self.files())

    def test_invalid_content_needs_explicit_confirmation(self):
        path = self.custom[9]
        for raw in (b"\xff", b" ", b"broken", b"[]", b'{"a":1,"a":2}', b'{"audio_only":"maybe","extra":4}'):
            with self.subTest(raw=raw):
                path.write_bytes(raw)
                before = self.files()
                target = self.load("9")
                self.assertTrue(target["warnings"])
                self.assertTrue(target["requires_confirmation"])
                self.assertEqual(self.save(target, self.options).status_code, 422)
                self.assertEqual(before, self.files())
                self.assertEqual(self.save(target, self.options, confirm_replace=True).status_code, 200)
                self.assertFalse(self.load("9")["requires_confirmation"])
                if b"extra" in raw:
                    self.assertEqual(json.loads(path.read_bytes())["extra"], 4)

    def test_competing_writes_and_external_edits(self):
        target = self.load("0")
        with ThreadPoolExecutor(max_workers=2) as pool:
            writes = [pool.submit(self.save, target, dict(self.options, preferred_fps=fps)) for fps in (30, 60)]
            responses = [future.result(timeout=5) for future in writes]
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        self.assertEqual(self.load("0"), next(r.json() for r in responses if r.status_code == 200))
        for edit in ("whitespace", "delete", "recreate"):
            target = self.load("0")
            if edit == "whitespace":
                self.custom[0].write_bytes(self.custom[0].read_bytes() + b" ")
            elif edit == "delete":
                self.custom[0].unlink()
            else:
                self.custom[0].touch()
            before = self.files()
            self.assertEqual(self.save(target, self.options).status_code, 409)
            self.assertEqual(before, self.files())

    def test_edit_while_staging_and_legacy_writers(self):
        target = self.load("0")
        dump = json.dump

        def edit(*args, **kwargs):
            dump(*args, **kwargs)
            self.custom[0].write_bytes(b'{"external":true}')

        with patch("utility.atomic_json.json.dump", side_effect=edit):
            self.assertEqual(self.save(target, self.options).status_code, 409)
        self.assertEqual(self.custom[0].read_bytes(), b'{"external":true}')
        target = self.load("0")
        self.assertTrue(preferences.write_preferences(self.options, self.custom[0]))
        self.assertEqual(self.save(target, self.options).status_code, 409)
        target = self.load("0")
        self.client.post("/api/presets/load", json={"preset_id": "0"})
        self.client.post("/api/session-config", json={"updates": {"preferred_fps": 60}})
        response = self.client.post("/api/presets/save", json={"save_config": "true"})
        self.assertTrue(response.json()["saved"])
        self.assertEqual(self.save(target, self.options).status_code, 409)
        self.assertTrue(json.loads(self.custom[0].read_bytes())["external"])

    def test_tabs_conflict_save_as_and_external_edit(self):
        with self.tabs() as (a, b, requests):
            for page in (a, b):
                page.select_option("#preset-select", "0")
                expect(page.locator("#save-target")).to_have_value("0")
            a.fill("#download-dir", str(self.root / "first"))
            a.click("#save-config-btn")
            expect(a.locator("#preset-status")).to_contain_text("Saved Custom Preset 0")
            before = self.files()
            second = str(self.root / "second")
            b.fill("#download-dir", second)
            b.click("#save-config-btn")
            expect(b.locator("#preset-status")).to_contain_text("changed on disk")
            expect(b.locator("#download-dir")).to_have_value(second)
            expect(b.locator("#save-config-btn")).to_be_disabled()
            self.assertEqual(self.files(), before)
            b.select_option("#save-target", "1")
            expect(b.locator("#config-sync-banner")).to_contain_text(str(self.custom[1]))
            b.click("#save-config-btn")
            expect(b.locator("#preset-status")).to_contain_text("Saved Custom Preset 1")
            self.assertEqual(self.load("1")["options"]["default_download_directory"], second)
            self.assertEqual(self.custom[0].read_bytes(), before["0.json"])
            self.custom[1].write_bytes(self.custom[1].read_bytes() + b" ")
            before = self.files()
            b.select_option("#output-select", "mp3")
            b.click("#save-config-btn")
            expect(b.locator("#preset-status")).to_contain_text("changed on disk")
            expect(b.locator("#output-select")).to_have_value("mp3")
            self.assertEqual(self.files(), before)
            b.once("dialog", lambda dialog: dialog.accept())
            b.click("#reload-preset")
            expect(b.locator("#output-select")).to_have_value("video")
            self.assertEqual([item[0] for item in requests], ["/api/presets/0"] * 2 + ["/api/presets/1"] * 2)

    def test_failures_preserve_bytes_draft_and_session_then_retry(self):
        def partial(payload, handle, **kwargs):
            handle.write('{"partial":')
            raise OSError("disk full")

        with self.tabs() as (page, _, requests):
            page.fill("#download-dir", str(self.root / "save-me"))
            before = self.files()
            state = self.client.get("/api/session-config").json()
            for fault in (patch("utility.atomic_json.json.dump", side_effect=partial),
                          patch.object(Path, "replace", side_effect=OSError("cannot replace"))):
                with fault:
                    with page.expect_response("**/api/presets/default") as response:
                        page.click("#save-config-btn")
                    self.assertEqual(response.value.status, 503)
                expect(page.locator("#preset-status")).to_contain_text("Save failed")
                expect(page.locator("#config-form-note")).to_contain_text("Unsaved")
                self.assertEqual(self.files(), before)
                self.assertEqual(self.client.get("/api/session-config").json(), state)
            page.click("#save-config-btn")
            expect(page.locator("#preset-status")).to_contain_text("Saved Default profile")
            self.assertEqual(self.load("default")["options"]["default_download_directory"], str(self.root / "save-me"))
            self.assertEqual(len(requests), 3)

    def test_initial_session_difference_and_damaged_target_need_confirmation(self):
        self.client.post("/api/session-config", json={"updates": {"preferred_fps": 60}})
        before = self.files()
        with self.tabs() as (page, _, requests):
            expect(page.locator("#config-sync-banner")).to_contain_text("preferred_fps")
            page.click("#preset-differences summary")
            expect(page.locator("#preset-differences")).to_contain_text("loaded 60 · on disk 0")
            page.once("dialog", lambda dialog: dialog.dismiss())
            page.click("#save-config-btn")
            page.select_option("#save-target", "9")
            expect(page.locator("#config-sync-banner")).to_contain_text("Unreadable JSON")
            page.once("dialog", lambda dialog: dialog.dismiss())
            page.click("#save-config-btn")
            self.assertEqual(self.files(), before)
            self.assertEqual(requests, [])
            page.once("dialog", lambda dialog: dialog.accept())
            page.click("#save-config-btn")
            expect(page.locator("#preset-status")).to_contain_text("Saved Custom Preset 9")
            [(path, body, _)] = requests
            self.assertEqual(path, "/api/presets/9")
            self.assertTrue(body["confirm_replace"])
            self.assertEqual(self.load("9")["options"]["preferred_fps"], 60)
            self.assertEqual(self.default.read_bytes(), before["default.json"])

    def hold_default_save(self, page):
        """Process one real PUT, leaving only delivery to Chromium pending."""
        held = []

        def intercept(route):
            self.assertEqual(route.request.method, "PUT")
            response = self.client.put("/api/presets/default", json=route.request.post_data_json)
            held.append((route, response))

        page.route("**/api/presets/default", intercept, times=1)
        page.check("#autotag")
        page.click("#save-config-btn")
        for _ in range(100):
            if held:
                return held[0]
            page.wait_for_timeout(20)
        self.fail("Default preset PUT was not intercepted")

    def test_delayed_save_preserves_playlist_choices_and_advances_revision(self):
        with self.tabs() as (page, _, requests):
            route, response = self.hold_default_save(page)
            self.assertEqual(response.status_code, 200)
            saved = response.json()
            self.assertEqual(saved, self.load("default"))
            self.assertTrue(saved["options"]["autotag"])
            self.assertTrue(saved["options"]["save_results"])

            page.uncheck("#autotag")
            page.check("#save-results")
            page.uncheck("#save-results")
            for control in ("#autotag", "#save-results"):
                expect(page.locator(control)).not_to_be_checked()
            route.fulfill(json=saved)
            expect(page.locator("#preset-status")).to_contain_text("Saved Default profile")
            expect(page.locator("#config-form-note")).to_contain_text("Unsaved")

            url = "https://www.youtube.com/playlist?list=PLdelayed"
            page.fill("#url", url)
            page.click("#download-btn")
            expect(page.locator("#start-status")).to_contain_text("Accepted job")
            self.finish_jobs()
            [(path, body, accepted)] = requests
            self.assertEqual(path, "/api/jobs")
            self.assertEqual(accepted["job_kind"], "playlist")
            stored = self.service.job_store.get_detail(accepted["job_id"])
            self.assertEqual(body["options"], self.options)
            self.assertEqual(accepted["option_snapshot"], self.options)
            self.assertEqual(stored.summary.option_snapshot, self.options)
            self.assertEqual(self.calls, [(url, self.options)])
            self.assertEqual(self.load("default"), saved)
            for control in ("#autotag", "#save-results"):
                expect(page.locator(control)).not_to_be_checked()

            page.click("#save-config-btn")
            expect(page.locator("#config-form-note")).not_to_contain_text("Unsaved")
            self.assertEqual(requests[-1][1]["expected_revision"], saved["revision"])
            self.assertEqual(self.load("default")["options"], self.options)

    def test_delayed_save_normalizes_untouched_choices(self):
        with self.tabs() as (page, _, _):
            route, response = self.hold_default_save(page)
            route.fulfill(json=response.json())
            expect(page.locator("#preset-status")).to_contain_text("Saved Default profile")
            expect(page.locator("#config-form-note")).not_to_contain_text("Unsaved")
            # With Autotag off we can observe the normalized stored checkbox.
            page.uncheck("#autotag")
            expect(page.locator("#save-results")).to_be_checked()

    def test_delayed_save_normalizes_despite_directory_edit(self):
        with self.tabs() as (page, _, _):
            route, response = self.hold_default_save(page)
            page.fill("#download-dir", str(self.root / "later"))
            route.fulfill(json=response.json())
            expect(page.locator("#preset-status")).to_contain_text("Saved Default profile")
            expect(page.locator("#download-dir")).to_have_value(str(self.root / "later"))
            expect(page.locator("#config-form-note")).to_contain_text("Unsaved")
            page.uncheck("#autotag")
            expect(page.locator("#save-results")).to_be_checked()

    def test_delayed_save_respects_autotag_edit_alone(self):
        with self.tabs() as (page, _, _):
            route, response = self.hold_default_save(page)
            page.uncheck("#autotag")
            route.fulfill(json=response.json())
            expect(page.locator("#preset-status")).to_contain_text("Saved Default profile")
            expect(page.locator("#save-results")).not_to_be_checked()
            expect(page.locator("#config-form-note")).to_contain_text("Unsaved")

    def test_delayed_save_failure_keeps_edits_and_original_revision(self):
        initial = self.load("default")
        with self.tabs() as (page, _, requests):
            with patch.object(Path, "replace", side_effect=OSError("cannot replace")):
                route, response = self.hold_default_save(page)
            self.assertEqual(response.status_code, 503)
            page.uncheck("#autotag")
            page.select_option("#output-select", "webm")
            route.fulfill(status=response.status_code, json=response.json())
            expect(page.locator("#preset-status")).to_contain_text("Save failed")
            expect(page.locator("#config-form-note")).to_contain_text("Unsaved")
            expect(page.locator("#save-results")).not_to_be_checked()
            expect(page.locator("#output-select")).to_have_value("webm")
            self.assertEqual(self.load("default"), initial)
            page.click("#save-config-btn")
            expect(page.locator("#preset-status")).to_contain_text("Saved Default profile")
            self.assertEqual(requests[-1][1]["expected_revision"], initial["revision"])
            self.assertEqual(self.load("default")["options"], dict(self.options, preferred_format="webm"))

    def test_format_damage_is_distinct_from_conflicting_output_choices(self):
        for fmt in ("flac", ".", "  ", ".MP3", " webm ", "mp4", "m4a", ""):
            with self.subTest(fmt=fmt):
                damaged = fmt in ("flac", ".", "  ")
                # MP3 and M4A are valid names even with an incompatible video mode.
                self.custom[0].write_text(json.dumps({"preferred_format": fmt, "audio_only": False}))
                before = self.files()
                target = self.load("0")
                self.assertEqual(target["options"]["preferred_format"], fmt)
                self.assertEqual(target["requires_confirmation"], damaged)
                self.assertEqual(bool(target["warnings"]), damaged)
                if damaged:
                    self.assertEqual(self.save(target, self.options).status_code, 422)
                    self.assertEqual(self.files(), before)
                result = self.save(target, self.options, confirm_replace=damaged)
                self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(self.load("0")["warnings"], [])

    def test_named_preset_rejects_symlink_while_legacy_load_can_read_it(self):
        path = self.custom[2]
        try:
            path.symlink_to(self.audio)
        except OSError as exc:
            self.skipTest(f"Cannot create symbolic links here: {exc}")
        original = self.audio.read_bytes()
        legacy = self.client.post("/api/presets/load", json={"preset_id": "2"})
        self.assertTrue(legacy.json()["options"]["audio_only"])
        self.assertEqual(self.client.get("/api/presets/2").status_code, 503)
        self.assertEqual(self.save(dict(id="2", revision="missing"), self.options).status_code, 503)
        self.assertEqual(self.client.post("/api/presets/save", json={"save_config": "true"}).status_code, 400)
        self.assertTrue(path.is_symlink())
        self.assertEqual(self.audio.read_bytes(), original)
