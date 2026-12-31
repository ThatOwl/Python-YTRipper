"""Independent integrated checks. Import unmodified CLI and publication fixtures from e60ad48."""
import csv
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from mutagen.easyid3 import EasyID3

from tests import qa_cli_surface as cli
from tests import qa_candidate_media as media
from tests import qa_recovery as qa
from tests import qa_web_acceptance as web
from autotagging.runtime_tagging.results_report import TaggingResultsReport
from utility.utils import DownloadResult


# Keep the fixture download and parser real. Stop before launching an unattended
# worker and use a controlled info error because the fixture accepts any string.
COMMAND = """
import os, sys, runpy
from unittest.mock import patch
sys.path.insert(0, 'source')
from cli.cli_command import CommandCLI
from application.media_info_service import MediaInfoService
fixture = runpy.run_path(sys.argv[1])
with patch.object(CommandCLI, '_ensure_tagging_worker'):
    if os.getenv('QA_DISK_FULL') == '1':
        with patch('utility.atomic_json.json.dump', side_effect=OSError('disk full')):
            fixture['fixture_cli']()
    elif sys.argv[2:4] == ['bad', '-i']:
        with patch.object(MediaInfoService, 'get_info_lines', side_effect=ValueError('fixture failure')):
            fixture['fixture_cli']()
    else:
        fixture['fixture_cli']()
"""


class CliFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cli.CliSurface.setUpClass()
        cls.addClassCleanup(cli.CliSurface.doClassCleanups)

    def setUp(self):
        self.fx = cli.CliSurface()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()
        self.bad = self.fx.custom / "3__custom_preset.json"
        self.bad.write_bytes(b'{"broken":')
        self.blocked = self.fx.custom / "4__custom_preset.json"
        self.blocked.mkdir()
        self.batch = self.fx.root / "batch.txt"
        self.batch.write_text(cli.FIRST + "\n" + cli.SECOND + "\n")

    def launch(self, *args, full=False):
        env = dict(os.environ, HOME=str(self.fx.root), USERPROFILE=str(self.fx.root),
                   PYTHONUTF8="1", QA_DISK_FULL=str(int(full)), QA_ORIGIN=self.fx.origin)
        return subprocess.run([sys.executable, "-c", COMMAND, cli.__file__, *args],
                              capture_output=True, text=True, encoding="utf-8", timeout=30,
                              cwd=self.fx.root, env=env)


class SavePolicy(CliFixture):
    def check_warning(self, result, target):
        message = result.stderr.lower()
        self.assertEqual(sum(line.startswith("warning") for line in message.splitlines()), 1, result.stderr)
        self.assertIn(target, result.stderr)
        self.assertRegex(message, r"not saved|could not save|failed to save|unable to save|save failed")
        if target == "bad":
            self.assertRegex(message, r"invalid|unknown")
        elif target == self.blocked.name:
            self.assertRegex(message, r"regular file|not a file|directory|permission|denied")
        elif target == self.bad.name:
            self.assertRegex(message, r"invalid|malformed|not a valid|corrupt|cannot parse")
        else:
            self.assertIn("disk full", message)
        self.assertNotRegex(result.stdout.lower(), r"not saved|failed to save|could not save|unknown save-config")

    def test_primary_status_and_media(self):
        for mode, args in self.modes():
            with self.subTest(mode=mode):
                output = self.fx.root / mode
                result = self.launch(*args, "-a", "true", "-a3", "true", "-o", str(output), "-sc", "3")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                if mode == "info":
                    self.assertIn("Video title: Alpha", result.stdout)
                else:
                    qa.decode(output / "Alpha.mp3")
                    if mode == "batch":
                        qa.decode(output / "Beta.mp3")
                self.assertEqual(self.bad.read_bytes(), b'{"broken":')
                self.check_warning(result, self.bad.name)
        self.batch.write_text("invalid\n")
        for args in (["bad", "-i"], ["bad"], ["-f", str(self.batch)]):
            with self.subTest(args=args):
                primary = self.launch(*args)
                self.assertNotEqual(primary.returncode, 0)
                both = self.launch(*args, "-sc", "3")
                self.assertEqual(both.returncode, primary.returncode)
                self.check_warning(both, self.bad.name)
                self.assertEqual(self.bad.read_bytes(), b'{"broken":')

    def profiles(self):
        return {p: p.read_bytes() for p in self.fx.config.rglob("*.json") if p.is_file()}

    def modes(self):
        return (("info", [cli.FIRST, "-i"]), ("single", [cli.FIRST]),
                ("batch", ["-f", str(self.batch)]))

    def test_explicit_warning(self):
        good = self.fx.custom / "5__custom_preset.json"
        good.write_bytes(b'{"note":"keep"}')
        before = self.profiles()
        for value, name in (("bad", "bad"), ("3", self.bad.name),
                            ("4", self.blocked.name), ("5", good.name)):
            for mode, args in self.modes():
                with self.subTest(target=value, mode=mode):
                    output = self.fx.root / (mode + value)
                    r = self.launch(*args, "-a", "true", "-a3", "true", "-o", str(output),
                                    "-sc", value, full=value == "5")
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    self.assertEqual(self.profiles(), before)
                    self.assertTrue(self.blocked.is_dir())
                    if mode == "info":
                        self.assertIn("Video title: Alpha", r.stdout)
                    else:
                        qa.decode(output / "Alpha.mp3")
                        if mode == "batch":
                            qa.decode(output / "Beta.mp3")
                    self.check_warning(r, name)

    def test_no_spurious_warning(self):
        self.batch.write_text("params: -a true -a3 true\n" + cli.FIRST + "\n")
        for mode, args in self.modes():
            for value in (None, "false", "2"):
                with self.subTest(mode=mode, target=value):
                    before = self.profiles()
                    output = self.fx.root / (mode + str(value))
                    flags = [] if value is None else ["-sc", value]
                    r = self.launch(*args, "-o", str(output), *flags)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    self.assertNotRegex((r.stdout + r.stderr).lower(),
                                        r"not saved|failed to save|could not save|unknown save-config|save failed")
                    if value == "2":
                        path = self.fx.custom / "2__custom_preset.json"
                        saved = json.loads(path.read_bytes())
                        self.assertEqual(saved["default_download_directory"], str(output))
                        self.assertFalse(saved["audio_only"] or saved["audio_mp3"])
                        before[path] = path.read_bytes()
                    self.assertEqual(self.profiles(), before)


class CliGuidance(CliFixture):
    def test_cli_storage_reminder(self):
        r = self.launch(cli.FIRST, "-a", "true", "-a3", "true", "-at", "true")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(list(self.fx.root.rglob("pending/*.json")))
        self.assertRegex((r.stdout + r.stderr).lower(), r"recovery cop|retained original|backup|manual cleanup")


class ReportPolicy(media.Fixture):
    def test_downloader_rejects_conflict_before_any_row_is_changed(self):
        c = self.case
        report = TaggingResultsReport()
        path = c.report.with_name("separate.csv")
        first = DownloadResult(success=True, errors=[], output_path=c.path, video_url="original")
        report.upsert_download_results([first], report_path=path)
        before = path.read_bytes()
        new = DownloadResult(success=True, errors=[], output_path=c.path.with_name("Other.mp3"),
                             video_url="different")
        for job in ("", c.tag_id):
            with self.subTest(job=job):
                path.write_bytes(before)
                other = DownloadResult(success=True, errors=[], output_path=c.path,
                                       video_url="unrelated", tagging_job_id=job)
                try:
                    with self.assertRaises(ValueError) as error:
                        report.upsert_download_results([new, other], report_path=path)
                finally:
                    self.assertEqual(path.read_bytes(), before)
                self.assertIn(str(path), str(error.exception))
                self.assertIn(str(c.path), str(error.exception))

    def test_tagged_downloader_then_worker(self):
        # A report was exchanged after the download started but before seeding.
        c = self.case
        seed = c.report.read_bytes()
        original, = qa.rows(c.report)
        report = TaggingResultsReport()
        c.report.unlink()
        report.upsert_download_results([
            DownloadResult(success=True, errors=[], output_path=c.path,
                           video_url="https://youtu.be/BaW_jenozKc")
        ], report_path=c.report)
        before = c.report.read_bytes()
        result = DownloadResult(success=True, errors=[], output_path=c.path,
                                video_url=original["video_url"], tagging_job_id=c.tag_id)
        with self.subTest(stage="seed"):
            with self.assertRaises(ValueError):
                report.upsert_download_results([result], report_path=c.report)
            self.assertEqual(c.report.read_bytes(), before)
        c.worker.process_package_file(c.package)
        rows = qa.rows(c.report)
        self.assertEqual(EasyID3(c.path)["title"], ["Song"])
        written = c.path.read_bytes(), c.path.stat().st_mtime_ns
        self.assertEqual((c.report.read_bytes() == before, len(rows), c.status(),
                          len(c.queue.list_state_files("failed"))),
                         (True, 1, "report update failed", 1))
        c.report.write_bytes(seed)
        self.successful_retry()
        self.assertEqual(c.status(), "done")
        self.assertEqual((c.path.read_bytes(), c.path.stat().st_mtime_ns), written)

    def test_blank_id_rejection_and_repair(self):
        c = self.case
        seed = c.report.read_bytes()
        original, = qa.rows(c.report)
        conflict = {**original, "job_id": "", "video_url": "https://youtu.be/BaW_jenozKc"}
        with c.report.open("w", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, fieldnames=list(original))
            writer.writeheader()
            writer.writerow(conflict)
        before = c.report.read_bytes()
        c.worker.process_package_file(c.package)
        self.assertEqual(EasyID3(c.path)["title"], ["Song"])
        written = c.path.read_bytes(), c.path.stat().st_mtime_ns
        markers = c.queue.list_state_files("failed")
        self.assertEqual((c.report.read_bytes() == before, c.status(), len(markers)),
                         (True, "report update failed", 1))
        marker = c.queue.read_package(markers[0])
        self.assertTrue(marker["report_only"])
        for path in (c.report, c.path):
            self.assertIn(str(path), " ".join(marker["errors"]))
        self.assertEqual(c.retry().returncode, 1)
        self.assertEqual(c.report.read_bytes(), before)
        self.assertTrue(markers[0].exists())
        self.assertEqual((c.path.read_bytes(), c.path.stat().st_mtime_ns), written)
        c.report.write_bytes(seed)
        self.successful_retry()
        self.assertEqual(c.status(), "done")
        self.assertEqual((c.path.read_bytes(), c.path.stat().st_mtime_ns), written)
        row, = qa.rows(c.report)
        self.assertEqual(row["video_url"], original["video_url"])


class RecoveryGuidance(web.WebFixture):
    server_tabs = web.WebAcceptance.server_tabs

    def test_autotag_reminder(self):
        with self.server_tabs() as (page, _):
            for preset in (False, True):
                with self.subTest(preset=preset):
                    if preset:
                        self.default.write_text(json.dumps(dict(self.options, autotag=True)))
                        page.reload(wait_until="networkidle")
                    else:
                        page.check("#autotag")
                    self.assertTrue(page.is_checked("#autotag"))
                    text = page.locator("body").inner_text().lower()
                    self.assertRegex(text, r"recovery cop|retained original|backup|manual cleanup")


class RecoveryDetails(media.Fixture):
    def test_path_discoverable_from_job(self):
        c = self.case
        final = c.worker.process_package_file(c.package)
        path = c.queue.read_package(final)["write_result"]["recovery_path"]
        self.assertEqual(Path(path).read_bytes(), self.original)
        snapshot = c.fx.jobs.get_job_detail(c.job).to_dict()
        self.assertIn(json.dumps(path)[1:-1], json.dumps(snapshot))


class WebReportPolicy(unittest.TestCase):
    def test_conflict_before_web_downloader_seeds(self):
        fx = qa.Recovery()
        self.addCleanup(fx.doCleanups)
        fx.setUp()
        fx.media = qa.generate(fx.root)
        app = fx.app([fx.item("Song")])
        save = app.os_handler.save_download_results
        captured = {}

        def exchange(results, directory, *, report_path):
            # Simulate another writer occupying the selected report just before
            # publication. The real downloader supplies its own tagging job ID.
            result, = results
            other = DownloadResult(success=True, errors=[], output_path=result.output_path,
                                   video_url="https://youtu.be/BaW_jenozKc")
            TaggingResultsReport().upsert_download_results([other], report_path=report_path)
            captured.update(path=report_path, before=report_path.read_bytes(), result=result)
            return save(results, directory, report_path=report_path)

        def process(job_id, queue, packages):
            for package in packages:
                fx.worker.process_package_file(package)

        with patch.object(app.os_handler, "save_download_results", side_effect=exchange), \
                patch.object(fx.jobs, "_start_tagging", side_effect=process):
            detail = fx.web(app)
        result = captured["result"]
        self.assertTrue(result.tagging_job_id)
        self.assertNotEqual(result.video_url, "https://youtu.be/BaW_jenozKc")
        path = captured["path"]
        qa.decode(Path(result.output_path))
        latest = fx.jobs.get_job_detail(detail.summary.job_id)
        print("Web publication", latest.summary.status, [i.tagging_status for i in latest.items],
              len(qa.rows(path)), "rows,", len(fx.queue.list_state_files("failed")), "markers")
        self.assertEqual(path.read_bytes(), captured["before"])
