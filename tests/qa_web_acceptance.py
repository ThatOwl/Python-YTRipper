"""WEB-01 acceptance probes. Run separately from discovery on disposable settings."""
import json
import multiprocessing
import os
import socket
import threading
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import uvicorn
from playwright.sync_api import expect, sync_playwright

from tests.qa_web_jobs import VIDEO, WebFixture
from application.preset_service import PresetService
from application.session_config_service import SessionConfigService
from utility import preferences
from utility.utils import DownloadOptions


def save_in_process(path, fps, barrier, results):
    with patch.object(preferences, "PATH_TO_DEFAULT_PREFERENCES", path):
        service = PresetService(SessionConfigService())
        target = service.load("default")
        options = DownloadOptions(**{**target["options"], "preferred_fps": fps})
        barrier.wait(15)
        try:
            service.save("default", options, target["revision"])
        except preferences.PresetConflict:
            results.put(("conflict", fps))
        else:
            results.put(("saved", fps))


class WebAcceptance(WebFixture):
    @contextmanager
    def server_tabs(self):
        server = uvicorn.Server(uvicorn.Config(self.client.app, log_level="warning"))
        with socket.socket() as sock, patch.object(preferences, "CONFIG_DIR", self.root), \
                patch.object(preferences, "WEB_GUI_RUNTIME_DIR", self.root / "web"):
            sock.bind(("127.0.0.1", 0))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(.05)
                self.assertTrue(server.started)
                with sync_playwright() as pw:
                    browser = pw.chromium.launch()
                    context = browser.new_context()
                    a, b = context.new_page(), context.new_page()
                    for page in (a, b):
                        page.set_default_timeout(5000)
                        page.goto(f"http://127.0.0.1:{sock.getsockname()[1]}/", wait_until="networkidle")
                        expect(page.locator("#save-target")).to_have_value("default")
                    yield a, b
                    browser.close()
            finally:
                server.should_exit = True
                thread.join(6)
                self.assertFalse(thread.is_alive())

    def put(self, snapshot, **extra):
        return self.client.put("/api/presets/" + snapshot["id"], json={
            "options": dict(self.options, preferred_fps=30),
            "expected_revision": snapshot["revision"], **extra,
        })

    def test_real_tabs_conflict_start_and_save_copy(self):
        initial = self.client.get("/api/session-config").json()["options"]
        untouched = {p: p.read_bytes() for p in (self.default, self.audio, self.custom[9])}
        with self.server_tabs() as (a, b):
            for page in (a, b):
                page.select_option("#preset-select", "0")
                expect(page.locator("#save-target")).to_have_value("0")
            a_dir = str(self.root / "A – 東京")
            b_dir = str(self.root / "B – Zürich")
            a.fill("#download-dir", a_dir)
            a.select_option("#output-select", "webm")
            b.fill("#download-dir", b_dir)
            b.select_option("#output-select", "mp3")
            b.click("#save-config-btn")
            expect(b.locator("#preset-status")).to_contain_text("Saved Custom Preset 0")
            self.assertEqual(self.client.get("/api/session-config").json()["options"], initial)
            b.click("#apply-session-btn")
            expect(b.locator("#preset-status")).to_contain_text("Applied")
            shared = self.client.get("/api/session-config").json()["options"]
            self.assertTrue(shared["audio_mp3"])
            zero = self.custom[0].read_bytes()
            self.assertEqual(json.loads(zero)["current_preset"], "slot_zero")
            self.assertEqual(json.loads(zero)["extra"], [7])
            self.assertEqual(json.loads(zero)["default_download_directory"], b_dir)
            with a.expect_response("**/api/presets/0") as response:
                a.click("#save-config-btn")
            self.assertEqual(response.value.status, 409)
            expect(a.locator("#preset-status")).to_contain_text("changed on disk")
            expect(a.locator("#download-dir")).to_have_value(a_dir)
            expect(a.locator("#output-select")).to_have_value("webm")
            expect(a.locator("#save-config-btn")).to_be_disabled()
            a.fill("#url", VIDEO)
            with a.expect_response(lambda r: r.url.endswith("/api/jobs") and r.request.method == "POST") as job:
                a.click("#download-btn")
            accepted = job.value.json()
            a.select_option("#save-target", "1")
            expect(a.locator("#config-sync-banner")).to_contain_text("Unused preset")
            a.click("#save-config-btn")
            expect(a.locator("#preset-status")).to_contain_text("Saved Custom Preset 1")
            one = json.loads(self.custom[1].read_bytes())
            self.assertEqual((one["current_preset"], one["default_download_directory"]), ("1", a_dir))
            self.assertEqual(one["preferred_format"], "webm")
            self.assertEqual(self.custom[0].read_bytes(), zero)
            self.assertEqual({p: p.read_bytes() for p in untouched}, untouched)
            self.assertEqual(self.client.get("/api/session-config").json()["options"], shared)
            self.finish_jobs()
            expected = dict(initial, current_preset="slot_zero", preferred_format="webm",
                            default_download_directory=a_dir)
            stored = self.service.job_store.get_detail(accepted["job_id"])
            self.assertEqual(self.calls, [(VIDEO, expected)])
            self.assertEqual(stored.summary.option_snapshot, expected)
            self.assertEqual(accepted["option_snapshot"], expected)

    def test_later_save_results_edit_survives_normalization(self):
        # The submitted draft implies Save results via Autotag. Explicitly
        # disable both in the meantime, while the actual saved reply is held.
        with self.server_tabs() as (a, _):
            held = []
            def hold(route):
                held.append((route, route.fetch()))
            a.route("**/api/presets/default", hold)
            a.check("#autotag")
            a.click("#save-config-btn")
            for _ in range(100):
                if held:
                    break
                a.wait_for_timeout(20)
            (route, response), = held
            self.assertTrue(response.json()["options"]["save_results"])
            a.uncheck("#autotag")
            a.check("#save-results")
            a.uncheck("#save-results")
            a.fill("#download-dir", str(self.root / "later"))
            route.fulfill(response=response)
            expect(a.locator("#preset-status")).to_contain_text("Saved Default profile")
            expect(a.locator("#config-form-note")).to_contain_text("Unsaved")
            expect(a.locator("#download-dir")).to_have_value(str(self.root / "later"))
            a.fill("#url", VIDEO)
            with a.expect_response(lambda r: r.url.endswith("/api/jobs") and r.request.method == "POST") as job:
                a.click("#download-btn")
            accepted = job.value.json()["option_snapshot"]
            self.assertFalse(accepted["autotag"])
            self.assertEqual((a.is_checked("#save-results"), accepted["save_results"]), (False, False))

    def test_competing_processes(self):
        ctx = multiprocessing.get_context("spawn")
        barrier, results = ctx.Barrier(2), ctx.Queue()
        self.addCleanup(results.close)
        workers = [ctx.Process(target=save_in_process, args=(self.default, fps, barrier, results))
                   for fps in (30, 60)]
        for worker in workers:
            worker.start()
        try:
            for worker in workers:
                worker.join(25)
                self.assertEqual(worker.exitcode, 0)
            outcomes = dict(results.get(timeout=3) for _ in workers)
            self.assertEqual(set(outcomes), {"saved", "conflict"})
            self.assertEqual(json.loads(self.default.read_bytes())["preferred_fps"], outcomes["saved"])
        finally:
            for worker in workers:
                if worker.is_alive():
                    worker.terminate()
                    worker.join(3)

    @unittest.skipIf(os.name == "posix" and os.geteuid() == 0, "requires non-root file permissions")
    def test_read_only_file_and_folder_preserve_original_then_retry(self):
        target = self.client.get("/api/presets/0").json()
        original = {p: p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        cases = [(self.custom[0], 0o400)]
        if os.name == "posix":
            cases.append((self.root, 0o500))
        for path, mode in cases:
            with self.subTest(path=path):
                prior = path.stat().st_mode & 0o777
                path.chmod(mode)
                try:
                    denied = self.put(target)
                    self.assertIn(denied.status_code, (403, 503))
                    self.assertEqual({p: p.read_bytes() for p in self.root.iterdir() if p.is_file()}, original)
                finally:
                    path.chmod(prior)
        self.assertEqual(self.put(target).status_code, 200)
        self.assertEqual(json.loads(self.custom[0].read_bytes())["preferred_fps"], 30)

    @unittest.skipUnless(os.name == "nt", "requires native Windows file sharing")
    def test_windows_open_handle_blocks_replacement_then_retry(self):
        target = self.client.get("/api/presets/0").json()
        original = {p: p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        # An ordinary Windows file handle denies delete sharing until closed.
        with self.custom[0].open("rb") as reader:
            denied = self.put(target)
            self.assertIn(denied.status_code, (403, 503))
            self.assertEqual(reader.read(), original[self.custom[0]])
            self.assertEqual({p: p.read_bytes() for p in self.root.iterdir() if p.is_file()}, original)
        self.assertEqual(self.put(target).status_code, 200)
        self.assertEqual(json.loads(self.custom[0].read_bytes())["preferred_fps"], 30)

    def test_noncooperating_editor_before_publication(self):
        # Document the narrow window acknowledged by README_WebUI. The
        # external editor replaces the file after the last content check.
        path = self.custom[0]
        target = self.client.get("/api/presets/0").json()
        external = b'{"current_preset":"slot_zero","note":"external edit"}'
        editor = self.root / "external.json"
        editor.write_bytes(external)
        replace = Path.replace

        def interleave(staged, destination):
            if destination == path:
                replace(editor, path)
            return replace(staged, destination)

        with patch.object(Path, "replace", interleave):
            response = self.put(target)
        self.assertEqual((response.status_code, path.read_bytes()), (409, external))

    def test_repair_invalid_slot_identity(self):
        self.custom[1].write_text('{"current_preset":null,"note":"keep"}')
        target = self.client.get("/api/presets/1").json()
        self.assertTrue(target["requires_confirmation"])
        self.assertEqual(self.put(target).status_code, 422)
        self.assertEqual(self.put(target, confirm_replace=True).status_code, 200)
        saved = json.loads(self.custom[1].read_bytes())
        self.assertEqual(saved["note"], "keep")
        self.assertEqual(saved["current_preset"], "1")

    def test_unsupported_format_needs_warning_and_confirmation(self):
        path = self.custom[0]
        before = b'{"current_preset":"slot_zero","preferred_format":"flac","audio_only":true}'
        path.write_bytes(before)
        target = self.client.get("/api/presets/0").json()
        status = self.put(target).status_code
        self.assertEqual((bool(target["warnings"]), target["requires_confirmation"], status),
                         (True, True, 422))
        self.assertEqual(path.read_bytes(), before)

    def test_external_edit_while_staging_preserves_browser_draft(self):
        path = self.custom[0]
        external = b'{"current_preset":"slot_zero","note":"from editor"}'
        editor = self.root / "other.json"
        editor.write_bytes(external)
        dump = json.dump

        def edit(*args, **kwargs):
            dump(*args, **kwargs)
            editor.replace(path)

        with self.server_tabs() as (a, _):
            a.select_option("#preset-select", "0")
            expect(a.locator("#save-target")).to_have_value("0")
            draft = str(self.root / "preserve")
            a.fill("#download-dir", draft)
            with patch("utility.atomic_json.json.dump", side_effect=edit):
                with a.expect_response("**/api/presets/0") as response:
                    a.click("#save-config-btn")
                self.assertEqual(response.value.status, 409)
            expect(a.locator("#preset-status")).to_contain_text("changed on disk")
            expect(a.locator("#download-dir")).to_have_value(draft)
            expect(a.locator("#config-form-note")).to_contain_text("Unsaved")
            self.assertEqual(path.read_bytes(), external)
            a.once("dialog", lambda dialog: dialog.dismiss())
            a.click("#reload-preset")
            expect(a.locator("#download-dir")).to_have_value(draft)
            expect(a.locator("#save-config-btn")).to_be_disabled()
            a.select_option("#save-target", "1")
            a.click("#save-config-btn")
            expect(a.locator("#preset-status")).to_contain_text("Saved Custom Preset 1")
            self.assertEqual(json.loads(self.custom[1].read_bytes())["default_download_directory"], draft)
            self.assertEqual(path.read_bytes(), external)

    def test_immutable_source_and_damaged_save_as_can_be_cancelled(self):
        before = {p: p.read_bytes() for p in (self.audio, self.default, self.custom[9])}
        with self.server_tabs() as (a, _):
            a.select_option("#preset-select", "ah")
            expect(a.locator("#config-source-banner")).to_contain_text("read-only")
            expect(a.locator("#save-config-btn")).to_be_disabled()
            a.select_option("#save-target", "9")
            expect(a.locator("#config-sync-banner")).to_contain_text("Unreadable JSON")
            a.once("dialog", lambda dialog: dialog.dismiss())
            a.click("#save-config-btn")
            self.assertEqual({p: p.read_bytes() for p in before}, before)
            expect(a.locator("#preset-select")).to_have_value("ah")
            expect(a.locator("#save-target")).to_have_value("9")
            a.once("dialog", lambda dialog: dialog.accept())
            a.click("#save-config-btn")
            expect(a.locator("#preset-status")).to_contain_text("Saved Custom Preset 9")
            saved = json.loads(self.custom[9].read_bytes())
            self.assertEqual(saved["current_preset"], "9")
            self.assertEqual(saved["preferred_audio_quality"], "high")
            self.assertEqual(saved["preferred_video_quality"], "")
            self.assertEqual(self.audio.read_bytes(), before[self.audio])
            self.assertEqual(self.default.read_bytes(), before[self.default])

    def test_invalid_format_cannot_be_silently_overwritten_from_browser(self):
        path = self.custom[0]
        before = b'{"current_preset":"slot_zero","preferred_format":"flac","audio_only":true}'
        path.write_bytes(before)
        with self.server_tabs() as (a, _):
            a.select_option("#preset-select", "0")
            expect(a.locator("#save-target")).to_have_value("0")
            expect(a.locator("#output-select")).to_have_value("")
            expect(a.locator("#save-config-btn")).to_be_disabled()
            a.select_option("#output-select", "m4a")
            dialogs = []

            def cancel(dialog):
                dialogs.append(dialog.message)
                dialog.dismiss()

            a.on("dialog", cancel)
            a.click("#save-config-btn")
            if not dialogs:
                expect(a.locator("#preset-status")).to_contain_text("Saved Custom Preset 0")
            self.assertEqual((len(dialogs), path.read_bytes() == before), (1, True))

    def test_start_while_save_pending_and_after_reply(self):
        # The file already contains the submitted settings. Only delivery of
        # the successful HTTP response to the first tab is delayed.
        with self.server_tabs() as (page, other):
            page.fill("#url", "https://www.youtube.com/playlist?list=PLdelayed")
            expect(page.locator("#download-btn")).to_be_enabled()
            held = []

            def delay(route):
                held.append((route, route.fetch()))

            page.route("**/api/presets/default", delay, times=1)
            page.check("#autotag")
            page.click("#save-config-btn")
            for _ in range(100):
                if held:
                    break
                page.wait_for_timeout(20)
            (route, response), = held
            self.assertEqual(response.status, 200)
            saved = response.json()
            self.assertTrue(saved["options"]["autotag"] and saved["options"]["save_results"])
            page.uncheck("#autotag")
            page.check("#save-results")
            page.uncheck("#save-results")
            page.select_option("#output-select", "webm")
            later = str(self.root / "after-click")
            page.fill("#download-dir", later)
            other.select_option("#output-select", "mp3")
            other.click("#save-config-btn")
            expect(other.locator("#preset-status")).to_contain_text("changed on disk")

            def submit():
                with page.expect_response(lambda r: r.request.method == "POST" and
                                          r.url.endswith("/api/jobs")) as job:
                    page.click("#download-btn")
                return job.value.json()

            try:
                first = submit()
            finally:
                route.fulfill(response=response)
            expect(page.locator("#preset-status")).to_contain_text("Saved Default profile")
            expect(page.locator("#config-form-note")).to_contain_text("Unsaved")
            second = submit()
            self.finish_jobs()
            expected = dict(self.options, default_download_directory=later, preferred_format="webm")
            self.assertNotEqual(first["job_id"], second["job_id"])
            for job in (first, second):
                self.assertEqual(job["option_snapshot"], expected)
                stored = self.service.job_store.get_detail(job["job_id"])
                self.assertEqual(stored.summary.option_snapshot, expected)
            self.assertEqual([o for _, o in self.calls], [expected, expected])
            self.assertEqual(self.client.get("/api/presets/default").json(), saved)
            with page.expect_response("**/api/presets/default") as retry:
                page.click("#save-config-btn")
            self.assertEqual(retry.value.request.post_data_json["expected_revision"], saved["revision"])
            self.assertEqual(retry.value.json()["options"], expected)

    def test_identity_round_trip_in_both_custom_slots(self):
        for slot in ("0", "1"):
            path = self.custom[int(slot)]
            for value, valid in ((None, False), ("", False), ("  ", False), (0, False),
                                 (1, False), (2.5, False), ("0", True), ("default", True),
                                 ("Studio Å 東京", True)):
                with self.subTest(slot=slot, identity=value):
                    before = json.dumps({"current_preset": value, "extra": ["keep", 12]}).encode()
                    path.write_bytes(before)
                    target = self.client.get("/api/presets/" + slot).json()
                    expected = value if valid else slot
                    self.assertEqual(target["options"]["current_preset"], expected)
                    self.assertEqual(target["requires_confirmation"], not valid)
                    if not valid:
                        self.assertEqual(self.put(target).status_code, 422)
                        self.assertEqual(path.read_bytes(), before)
                    response = self.put(target, confirm_replace=not valid)
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual(response.json(), self.client.get("/api/presets/" + slot).json())
                    stored = json.loads(path.read_bytes())
                    self.assertEqual(stored["current_preset"], expected)
                    self.assertEqual(stored["extra"], ["keep", 12])

    def test_unsupported_format_cancel_then_confirm_and_reload(self):
        path = self.custom[1]
        before = b'{"preferred_format":".FLAC","current_preset":"mix","note":"retained"}'
        path.write_bytes(before)
        with self.server_tabs() as (page, _):
            page.select_option("#preset-select", "1")
            expect(page.locator("#config-source-banner")).to_contain_text("Unsupported preferred_format")
            expect(page.locator("#output-select")).to_have_value("")
            expect(page.locator("#save-config-btn")).to_be_disabled()
            page.select_option("#output-select", "m4a")
            page.once("dialog", lambda dialog: dialog.dismiss())
            page.click("#save-config-btn")
            self.assertEqual(path.read_bytes(), before)
            expect(page.locator("#output-select")).to_have_value("m4a")
            expect(page.locator("#config-form-note")).to_contain_text("Unsaved")
            page.once("dialog", lambda dialog: dialog.accept())
            with page.expect_response("**/api/presets/1") as save:
                page.click("#save-config-btn")
            self.assertEqual(save.value.status, 200)
            self.assertTrue(save.value.request.post_data_json["confirm_replace"])
            expect(page.locator("#preset-status")).to_contain_text("Saved Custom Preset 1")
            page.reload(wait_until="networkidle")
            page.select_option("#preset-select", "1")
            expect(page.locator("#output-select")).to_have_value("m4a")
            self.assertEqual(self.client.get("/api/presets/1").json()["warnings"], [])
            stored = json.loads(path.read_bytes())
            self.assertEqual((stored["current_preset"], stored["note"]), ("mix", "retained"))

    def test_cli_symlink_reads_and_refuses_write(self):
        link = self.custom[2]
        try:
            link.symlink_to(self.audio)
        except OSError as exc:
            self.skipTest(f"Cannot create symbolic links here: {exc}")
        original = self.audio.read_bytes()
        self.assertEqual(preferences.read_preferences(link)["current_preset"], "audio_high")
        self.assertFalse(preferences.write_preferences(self.options, link))
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.audio.read_bytes(), original)
