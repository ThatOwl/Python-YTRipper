"""Opt-in QA for identities, publishing, reports and web workers. No external traffic."""
import csv
import json
import multiprocessing
import os
import subprocess
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from mutagen.easyid3 import EasyID3
from tests.qa_smoke import audio, video, clip
from tests.qa_retry_http import TITLE, decode, generate
from application.download_job_service import DownloadJobService
from application.download_orchestrator import DownloadOrchestrator
from application.job_event_store import JobEventStore
from application.job_store import JobStore
from autotagging.runtime_tagging.package_builder import TaggingQueueStore
from autotagging.runtime_tagging.results_report import TaggingResultsReport
from autotagging.runtime_tagging.worker import TaggingWorker
from cli.cli_command import CommandCLI
from utility.utils import DownloadOptions, DownloadResult
from utility import preferences

LIST = "https://www.youtube.com/playlist?list=PLdemo"
SINGLE = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"


def rows(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, strict=True))


def stress_row(args):
    path, n, worker = args
    report = TaggingResultsReport()
    key = f"job{n}"
    if worker:
        report.update_from_package(dict(
            job_id=key, state="written", final_output_path=f"{n}.mp3",
            result_report={"report_path": str(path)}, source={"url": f"url{n}", "title": f"song{n}"},
            resolved_tags={"title": f"title{n}"}, write_result={"wrote_fields": ["title"]},
        ))
    else:
        report.upsert_download_results([DownloadResult(
            success=True, errors=[], video_title=f"song{n}", video_url=f"url{n}",
            output_path=Path(f"{n}.mp3"), tagging_job_id=key,
        )], report_path=path)


def delayed_cleanup(path, observed, resume):
    original = Path.lstat

    def observe(target):
        info = original(target)
        if target == path and not observed.is_set():
            observed.set()
            if not resume.wait(10):
                raise TimeoutError("cleanup barrier")
        return info

    with patch.object(Path, "lstat", observe):
        DownloadOrchestrator._remove_empty_target(path)


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as root:
            cls.media = generate(Path(root))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.queue = TaggingQueueStore(self.root / "queue")
        self.opts = DownloadOptions(default_download_directory=str(self.root), audio_only=True,
                                    audio_mp3=True, autotag=True, save_results=True, no_dir_date=True)
        self.worker = TaggingWorker(queue_store=self.queue, musicbrainz_enricher=Mock())
        self.jobs = DownloadJobService(job_store=JobStore(self.root / "jobs"),
                                       event_store=JobEventStore(self.root / "events.jsonl"))

    def app(self, items=(), title="Música: 東京 / Live"):
        fetch = Mock()
        fetch.get_playlist_obj.return_value = SimpleNamespace(title=title, videos=items)
        app = DownloadOrchestrator(vid_fetcher=fetch, tagging_queue_store=self.queue,
                                   thumbnail_handler=Mock(download_thumbnail=Mock(return_value=None)))
        app.urlh.is_accessible = Mock(return_value=True)
        return app

    def item(self, name="Song", *, with_video=False, fault=None, url=SINGLE):
        def transfer(kind, output_path, **kwargs):
            path = Path(output_path) / ("video.mp4" if kind == "v" else "sound.m4a")
            if fault and kind == "a":
                path.write_bytes(b"partial")
                raise fault
            path.write_bytes(self.media[kind])
            return path

        a = audio(96)
        a.download = Mock(side_effect=lambda **kw: transfer("a", **kw))
        v = video(144, 30)
        v.includes_video_track, v.includes_audio_track, v.video_codec = True, False, "h264"
        v.download = Mock(side_effect=lambda **kw: transfer("v", **kw))
        item = clip(a, v, title=name) if with_video else clip(a, title=name)
        item.length, item.watch_url = 2, url
        item.metadata = {"music": {"artist": "Studio", "song": name}}
        return item

    def get(self, item, app=None):
        return (app or self.app()).download_single(self.opts, self.root, video_obj=item)

    def test_identity_records_and_modes(self):
        item = self.item()
        result = self.get(item)
        self.assertTrue(result.success)
        self.assertTrue(self.worker.process_next_pending_package())
        path = result.output_path
        before = path.read_bytes()
        record, = (self.queue.base_dir / "media-identity").glob("*.json")
        original = record.read_bytes()
        for value in (None, b"{", b"{}", b'{"sha256":"old","url":"other"}'):
            with self.subTest(value=value):
                if value is None:
                    record.unlink()
                else:
                    record.write_bytes(value)
                self.assertFalse(self.get(item).success)
                self.assertFalse(self.queue.list_state_files("pending"))
                self.assertEqual(path.read_bytes(), before)
        record.write_bytes(original)
        self.assertFalse(self.get(self.item(url="https://youtube.com/watch?v=BaW_jenozKc")).success)
        other = self.app()
        other.tagging_queue_store = TaggingQueueStore(self.root / "different")
        self.assertFalse(self.get(item, other).success)
        self.opts.autotag = False
        self.assertTrue(self.get(item, other).success)
        self.opts.prepare_tagging = True
        self.assertTrue(self.get(item).success)
        self.worker.process_next_pending_package()
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(item.streams[0].download.call_count, 1)

    def test_manual_edit_after_verified_reuse(self):
        item = self.item()
        path = self.get(item).output_path
        self.assertTrue(self.worker.process_next_pending_package())
        self.assertEqual(EasyID3(path)["title"], ["Song"])
        self.assertTrue(self.get(item).success)
        self.assertTrue(self.worker.process_next_pending_package())
        tags = EasyID3(path)
        tags["title"] = ["Manual edit"]
        tags.save()
        before = path.read_bytes()
        self.assertFalse(self.get(item).success)
        self.assertFalse(self.queue.list_state_files("pending"))
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(item.streams[0].download.call_count, 1)

    def test_legacy_package_does_not_change_replacement(self):
        result = self.get(self.item())
        package = result.tagging_package_path
        payload = self.queue.read_package(package)
        del payload["media_sha256"]
        self.queue.write_package(package, payload)
        record, = (self.queue.base_dir / "media-identity").glob("*.json")
        record.unlink()
        path = result.output_path
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=250:d=2",
                        "-metadata", "artist=Curated", "-metadata", "title=Mine", str(self.root / "other.mp3")],
                       check=True)
        (self.root / "other.mp3").replace(path)
        before = path.read_bytes()
        self.worker.process_next_pending_package()
        self.assertEqual(dict(EasyID3(path)), {"artist": ["Curated"], "title": ["Mine"]})
        self.assertEqual(path.read_bytes(), before)

    def test_profiles_empty_targets_and_raw_tracks(self):
        self.opts.autotag = False
        for fmt in ("mp3", "m4a", "mp4", "webm", "raw_video", "raw_audio"):
            with self.subTest(fmt=fmt):
                directory = self.root / fmt
                directory.mkdir()
                self.opts.audio_only = fmt in ("mp3", "m4a", "raw_audio")
                self.opts.audio_mp3 = fmt == "mp3"
                self.opts.donotconvert = fmt.startswith("raw")
                self.opts.preferred_format = "" if self.opts.donotconvert else fmt
                item = self.item(TITLE, with_video=not self.opts.audio_only)
                stem = TITLE.replace("/", "")
                names = {"raw_video": ["video.mp4", "sound.m4a"],
                         "raw_audio": ["sound.m4a"]}.get(fmt, [f"{stem}.{fmt}"])
                keep = directory / (stem + ".txt")
                keep.write_bytes(b"untouched")
                for name in names:
                    (directory / name).touch()
                result = self.app().download_single(self.opts, directory, video_obj=item)
                self.assertTrue(result.success, result.errors)
                self.assertEqual(keep.read_bytes(), b"untouched")
                self.assertEqual(set(directory.iterdir()), {keep, *(directory / n for n in names)})
                for name in names:
                    decode(directory / name)
        self.assertFalse(self.queue.list_state_files("pending"))

    def test_links_and_nonempty_conflicts(self):
        for kind in ("hard", "sym", "broken", "corrupt"):
            with self.subTest(kind=kind):
                path = self.root / (kind + ".mp3")
                other = self.root / (kind + ".original")
                if kind != "broken":
                    other.touch()
                if kind == "hard":
                    path.hardlink_to(other)
                elif kind == "corrupt":
                    path.write_bytes(b"damaged")
                else:
                    path.symlink_to(other)
                before = path.lstat()
                self.assertFalse(self.get(self.item(kind)).success)
                self.assertEqual(path.lstat().st_ino, before.st_ino)
                if kind != "broken":
                    self.assertEqual(other.read_bytes(), b"")
                if kind == "corrupt":
                    self.assertEqual(path.read_bytes(), b"damaged")
        self.assertFalse(self.queue.list_state_files("pending"))
        self.assertFalse(list(self.root.glob(".ytripper-*")))

    def test_bad_aac_packet_is_not_a_completed_download(self):
        # Keep the container index, packet count, size and duration intact.
        original = self.root / "source.m4a"
        original.write_bytes(self.media["a"])
        packets = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_packets",
            "-show_entries", "packet=pos,size", "-of", "json", str(original),
        ]))["packets"]
        packet = packets[len(packets) // 2]
        start, size = int(packet["pos"]), int(packet["size"])
        data = bytearray(original.read_bytes())
        data[start:start + size] = b"\xff" * size
        original.write_bytes(data)
        with self.assertRaises(subprocess.CalledProcessError):
            decode(original)
        self.media = dict(self.media, a=bytes(data))
        self.opts.audio_mp3 = False
        for existing in (True, False):
            for interface in ("cli", "web"):
                with self.subTest(existing=existing, interface=interface):
                    folder = self.root / f"{interface}-{existing}"
                    folder.mkdir()
                    self.opts.default_download_directory = str(folder)
                    self.opts.autotag = False
                    self.opts.prepare_tagging = True
                    path = folder / "Song.m4a"
                    if existing:
                        path.write_bytes(data)
                    app = self.app()
                    app.vid_fetcher.get_video_obj.return_value = self.item()
                    before = len(self.queue.list_state_files("pending"))
                    if interface == "web":
                        status = self.web(app, SINGLE).summary.status
                        success = status == "completed"
                    else:
                        success = self.cli(app, SINGLE) == 0
                    if existing:
                        self.assertEqual(path.read_bytes(), data)
                    self.assertEqual(len(self.queue.list_state_files("pending")) - before, int(success))
                    if success:
                        try:
                            decode(path)
                        except subprocess.CalledProcessError:
                            self.fail("reported success and queued tags for an undecodable AAC packet")

    def test_simultaneous_publish(self):
        barrier = threading.Barrier(2, timeout=10)
        def run(n):
            item = self.item(url=SINGLE + str(n))
            app = self.app()
            publish = app._publish
            def race(source, destination):
                barrier.wait()
                publish(source, destination)
            app._publish = race
            return self.get(item, app)
        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(run, range(2)))
        self.assertEqual(sum(r.success for r in outcomes), 1)
        self.assertEqual(len(self.queue.list_state_files("pending")), 1)
        self.assertFalse(list(self.root.glob(".ytripper-*")))
        decode(self.root / "Song.mp3")

    def test_late_empty_cleanup_preserves_winner(self):
        # Pause the second cleanup after it saw a zero-byte target, until another
        # download has replaced that target with a playable file.
        path = self.root / "Song.mp3"
        path.touch()
        observed, resume = threading.Event(), threading.Event()
        original = Path.lstat
        def delayed(target):
            info = original(target)
            if target == path and not observed.is_set():
                observed.set()
                if not resume.wait(10):
                    raise TimeoutError("test synchronization")
            return info
        with ThreadPoolExecutor(1) as pool, patch.object(Path, "lstat", delayed):
            loser = pool.submit(self.get, self.item(fault=PermissionError("denied")))
            try:
                self.assertTrue(observed.wait(5))
                winner = self.get(self.item())
                self.assertTrue(winner.success)
                before = path.read_bytes()
            finally:
                resume.set()
            loser.result(timeout=10)
        self.assertTrue(path.exists(), "late cleanup deleted a successfully published download")
        self.assertEqual(path.read_bytes(), before)

    def test_late_cleanup_in_separate_process(self):
        path = self.root / "Song.mp3"
        path.touch()
        context = multiprocessing.get_context("spawn")
        observed, resume = context.Event(), context.Event()
        child = context.Process(target=delayed_cleanup, args=(path, observed, resume))
        child.start()
        try:
            self.assertTrue(observed.wait(10))
            self.assertTrue(self.get(self.item()).success)
            before = path.read_bytes()
        finally:
            resume.set()
            child.join(10)
        self.assertEqual(child.exitcode, 0)
        self.assertEqual(path.read_bytes(), before)
        decode(path)

    def test_report_threads_and_processes(self):
        for executor in (ThreadPoolExecutor, ProcessPoolExecutor):
            with self.subTest(executor=executor.__name__):
                path = self.root / (executor.__name__ + ".csv")
                work = [(path, n, first != bool(n % 2)) for first in (True, False) for n in range(60)]
                with executor(4) as pool:
                    list(pool.map(stress_row, work))
                data = rows(path)
                self.assertEqual(len(data), 60)
                self.assertEqual({(r["job_id"], r["video_url"], r["written_title"]) for r in data},
                                 {(f"job{n}", f"url{n}", f"title{n}") for n in range(60)})
                self.assertTrue(all(r["tag_state"] == "written" for r in data))

    def web(self, app, url=LIST):
        with patch("application.download_orchestrator.DownloadOrchestrator", return_value=app):
            job = self.jobs.start_url_job(url=url, options=self.opts)
            self.assertTrue(self.jobs.wait_for_job(job.job_id, 15))
        return self.jobs.get_job_detail(job.job_id)

    def cli(self, app, url=LIST):
        with patch.object(preferences, "PATH_TO_DEFAULT_PREFERENCES", self.root / "settings.json"):
            cli = CommandCLI()
            cli.ytd = app
            cli.media_info_service = app.media_info_service
            cli.options = self.opts
            return cli.run(url)

    def test_retry_outcomes_by_interface(self):
        # The loopback suite measures actual sleep. Here capture requested waits
        # and verify status, side effects and continuation for both entry points.
        self.opts.autotag = False
        self.opts.prepare_tagging = True
        cases = [
            ("403", [403, None]), ("twice", [403, 403, None]),
            ("exhausted", [403] * 3), ("empty", ["empty", None]),
            ("mixed", ["empty", 403, None]), ("timeout", [TimeoutError(), None]),
            ("disconnected", [ConnectionResetError(), None]), ("server", [500, 503, None]),
            ("gateway", [502, 504, None]),
            ("denied", [PermissionError("read-only")]), ("bad request", [400]),
        ]
        for interface in ("cli", "web"):
            for name, plan in cases:
                with self.subTest(interface=interface, case=name):
                    destination = self.root / interface / name
                    self.opts.default_download_directory = str(destination)
                    objects = []
                    for fault in plan:
                        if isinstance(fault, int):
                            fault = HTTPError("https://example.invalid", fault, "fixture", {}, None)
                        item = self.item("First", fault=fault)
                        if fault == "empty":
                            item.streams[0].download = Mock(return_value=None)
                        objects.append(item)
                    ok = plan[-1] is None
                    items = [objects[0]]
                    if name == "exhausted":
                        items.append(self.item("Second", url="https://youtu.be/second12345"))
                    app = self.app(items)
                    app.vid_fetcher.get_video_obj.side_effect = objects[1:]
                    before = len(self.queue.list_state_files("pending"))
                    with patch("application.download_orchestrator.time") as clock:
                        if interface == "cli":
                            self.assertEqual(self.cli(app), int(not ok))
                        else:
                            detail = self.web(app)
                            status = "completed" if ok else "partial" if len(items) > 1 else "failed"
                            self.assertEqual(detail.summary.status, status)
                            self.assertEqual(detail.summary.items_failed, int(not ok))
                    self.assertEqual([delay.args for delay in clock.sleep.call_args_list],
                                     [(5,)] * (len(plan) - 1))
                    self.assertTrue(all(i.streams[0].download.call_count == 1 for i in objects))
                    report, = destination.glob("*.csv")
                    data = rows(report)
                    self.assertEqual(len(data), len(items))
                    success = [r for r in data if r["download_status"] == "downloaded"]
                    self.assertEqual(len(success), len(items) - int(not ok))
                    self.assertEqual(len(self.queue.list_state_files("pending")) - before, len(success))
                    self.assertFalse(list(destination.rglob(".ytripper-*")))
                    self.assertEqual(len(list(destination.rglob("*.mp3"))), len(success))
                    for entry in success:
                        self.assertTrue(entry["job_id"])
                        decode(Path(entry["final_output_path"]))

    def test_failed_web_playlist(self):
        items = [self.item(f"Missing {n}", fault=PermissionError("read-only"),
                           url=f"https://youtu.be/absent{n:05}") for n in range(3)]
        for enabled, autotag in ((False, False), (True, False), (False, True)):
            with self.subTest(save=enabled, autotag=autotag):
                self.opts.autotag = autotag
                self.opts.save_results = enabled
                detail = self.web(self.app(items))
                self.assertEqual(detail.summary.status, "failed")
                self.assertEqual(detail.summary.items_failed, 3)
                self.assertTrue(Path(detail.summary.playlist_dir).is_dir())
                # Session normalization forces Save results when Autotag is on.
                self.assertEqual(bool(detail.summary.results_path), enabled or autotag)
                if enabled or autotag:
                    data = rows(detail.summary.results_path)
                    self.assertCountEqual([r["video_url"] for r in data], [i.watch_url for i in items])
                    self.assertTrue(all(r["download_status"] == "download_failed" for r in data))
                self.assertFalse(self.queue.list_state_files("pending"))
                self.assertFalse(list(self.root.rglob(".ytripper-*")))

    def test_cli_same_second_playlist_reports(self):
        self.opts.autotag = False
        # Two independent invocations using the same playlist name and output root.
        with patch("cli.cli_command.datetime") as clock:
            clock.datetime.now.return_value = datetime(2026, 12, 22, 12, 0)
            for name in ("One", "Two"):
                item = self.item(name, url=f"https://youtu.be/{name}12345678")
                self.assertEqual(self.cli(self.app([item])), 0)
        reports = list(self.root.glob("*.csv"))
        self.assertEqual(len(reports), 2)
        self.assertTrue(all(len(rows(path)) == 1 for path in reports))

    def test_single_and_invalid_urls(self):
        self.opts.autotag = False
        for interface in ("cli", "web"):
            for name in ("playable", "unavailable", "invalid"):
                with self.subTest(interface=interface, name=name):
                    directory = self.root / interface / name
                    self.opts.default_download_directory = str(directory)
                    app = self.app()
                    if name == "unavailable":
                        app.vid_fetcher.get_video_obj.side_effect = ValueError("unavailable")
                    else:
                        app.vid_fetcher.get_video_obj.return_value = self.item()
                    url = "https://invalid.example/" if name == "invalid" else SINGLE
                    with patch("application.download_orchestrator.time") as clock:
                        if interface == "web":
                            result = self.web(app, url)
                            self.assertEqual(result.summary.status, "completed" if name == "playable" else "failed")
                            self.assertFalse(result.summary.results_path)
                        else:
                            self.assertEqual(self.cli(app, url), int(name != "playable"))
                    self.assertFalse(list(directory.rglob("*.csv")))
                    self.assertEqual(app.vid_fetcher.get_video_obj.call_count, int(name != "invalid"))
                    clock.sleep.assert_not_called()
                    if name == "playable":
                        decode(directory / "Song.mp3")

    def test_simultaneous_web_playlists(self):
        self.opts.no_dir_date = False
        apps = [self.app([self.item(f"Á/{n}", url=f"https://youtu.be/artist{n:05}")]) for n in range(4)]
        with patch("application.download_orchestrator.DownloadOrchestrator", side_effect=apps):
            jobs = [self.jobs.start_url_job(url=LIST, options=self.opts) for _ in apps]
            for job in jobs:
                self.assertTrue(self.jobs.wait_for_job(job.job_id, 15))
        details = [self.jobs.get_job_detail(j.job_id) for j in jobs]
        self.assertEqual(len({j.summary.results_path for j in details}), len(apps))
        for detail in details:
            self.assertEqual(detail.summary.status, "completed")
            item, = detail.items
            path = Path(item.output_path)
            self.assertEqual(str(path.parent), detail.summary.playlist_dir)
            self.assertRegex(path.parent.name, r"^\d{4}_\d{2}_Música 東京  Live$")
            self.assertRegex(path.name, r"^Á\d.mp3$")
            report = Path(detail.summary.results_path)
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                data = rows(report)
                if data and data[0]["tag_state"] == "written":
                    break
                time.sleep(0.03)
            entry, = data
            self.assertEqual(entry["final_output_path"], str(path))
            self.assertEqual(entry["video_url"], item.source_url)
            self.assertEqual(entry["written_title"], item.label)
            self.assertEqual(EasyID3(path)["title"], [item.label])
            decode(path)

    def test_repeat_playlist_item_retains_both_results(self):
        self.opts.autotag = False
        detail = self.web(self.app([self.item(), self.item()]))
        self.assertEqual(len(detail.items), 2)
        self.assertEqual(len(rows(detail.summary.results_path)), 2)

    def test_web_report_temporarily_unwritable(self):
        # Simulate an existing read-only report even on a privileged CI runner.
        self.opts.autotag = False
        report = self.root / "locked.csv"
        report.write_bytes(b"job_id,source_title\nold,Keep\n")
        original = Path.open
        def unavailable(path, mode="r", *args, **kwargs):
            if path == report and "a" in mode:
                raise PermissionError("locked report")
            return original(path, mode, *args, **kwargs)
        with patch.object(TaggingResultsReport, "build_report_path", return_value=report), \
             patch.object(Path, "open", unavailable):
            detail = self.web(self.app([self.item()]))
        self.assertEqual(report.read_bytes(), b"job_id,source_title\nold,Keep\n")
        self.assertEqual(detail.summary.status, "failed")

    def test_report_failure_after_tag_write(self):
        report = self.root / "results.csv"
        item = self.item()
        result = self.app().download_single(self.opts, self.root, video_obj=item, results_report_path=report)
        TaggingResultsReport().upsert_download_results([result], report_path=report)
        with patch.object(self.worker.results_report, "update_from_package",
                          side_effect=PermissionError("report unavailable")):
            self.worker.process_next_pending_package()
        self.assertEqual(EasyID3(result.output_path)["title"], ["Song"])
        self.assertTrue(rows(report)[0]["tag_state"] == "written" or
                        self.queue.list_state_files("failed") or self.queue.list_state_files("pending"),
                        "tag update was lost without a retryable package")

    def test_report_retry_never_rewrites_the_recording(self):
        report = self.root / "results.csv"
        result = self.app().download_single(self.opts, self.root, video_obj=self.item(), results_report_path=report)
        TaggingResultsReport().upsert_download_results([result], report_path=report)
        with patch.object(self.worker.results_report, "update_from_package", side_effect=PermissionError()):
            self.worker.process_next_pending_package()
        before = result.output_path.read_bytes()
        self.assertEqual(len(self.queue.requeue_failed_packages(job_id=result.tagging_job_id)), 1)
        with patch.object(self.worker.tag_writer, "write_candidate") as write:
            self.assertTrue(self.worker.process_next_pending_package())
            write.assert_not_called()
        self.assertEqual(rows(report)[0]["tag_state"], "written")
        self.assertEqual(result.output_path.read_bytes(), before)
        self.assertEqual(len(self.queue.list_state_files("done")), 1)
        self.assertFalse(self.queue.list_state_files("failed"))

    def test_resume_leaves_active_claim_alone(self):
        item = self.get(self.item())
        started, resume = threading.Event(), threading.Event()
        write = self.worker._maybe_write_tags

        def pause(payload):
            started.set()
            self.assertTrue(resume.wait(5))
            return write(payload)

        with ThreadPoolExecutor(2) as pool, patch.object(self.worker, "_maybe_write_tags", pause):
            owner = pool.submit(self.worker.process_next_pending_package)
            try:
                self.assertTrue(started.wait(5))
                other = pool.submit(self.jobs._tag_packages, self.queue, [item.tagging_package_path], resume=True)
                self.assertEqual(self.jobs._package_status(item.tagging_package_path), "processing")
            finally:
                resume.set()
            self.assertTrue(owner.result(timeout=5))
            other.result(timeout=5)
        self.assertEqual(self.jobs._package_status(item.tagging_package_path), "done")
        self.assertEqual(len(self.queue.list_state_files("done")), 1)
        self.assertFalse(self.queue.list_state_files("failed"))
        self.assertEqual(EasyID3(item.output_path)["title"], ["Song"])

    def test_worker_losing_claim_continues(self):
        # The standalone consumer sees two pending packages, but the web
        # consumer finishes the first before the standalone rename.
        first = self.get(self.item("A"))
        second = self.get(self.item("B"))
        process = self.worker.process_package_file
        def interleave(package):
            if package == first.tagging_package_path:
                self.jobs._tag_packages(self.queue, [package])
            return process(package)
        self.worker.idle_timeout = 0
        with patch.object(self.worker, "process_package_file", side_effect=interleave):
            self.worker.run_until_idle()
        self.assertEqual(EasyID3(second.output_path)["title"], ["B"])
        self.assertEqual(len(self.queue.list_state_files("done")), 2)

    def test_web_losing_claim_continues(self):
        first = self.get(self.item("A"))
        second = self.get(self.item("B"))
        self.worker.process_package_file(first.tagging_package_path)
        self.jobs._tag_packages(self.queue, [first.tagging_package_path, second.tagging_package_path])
        self.assertEqual(EasyID3(second.output_path)["title"], ["B"])
        self.assertEqual(len(self.queue.list_state_files("done")), 2)

    def test_mid_write_error_preserves_previous_report(self):
        report = self.root / "report.csv"
        stress_row((report, 1, False))
        original = report.read_bytes()
        with patch.object(TaggingResultsReport, "_write_rows", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                stress_row((report, 2, False))
        self.assertEqual(report.read_bytes(), original)

    def test_explicit_report_replay_after_permissions_restored(self):
        # Exercise a real temporary permissions failure on POSIX.
        if os.name != "posix" or os.geteuid() == 0:
            self.skipTest("requires non-root POSIX user")
        report = self.root / "locked.csv"
        result = self.app().download_single(self.opts, self.root, video_obj=self.item(), results_report_path=report)
        TaggingResultsReport().upsert_download_results([result], report_path=report)
        report.chmod(0o400)
        try:
            try:
                self.worker.process_next_pending_package()
            except FileNotFoundError:
                # The current worker tries to move a package already in done.
                pass
        finally:
            report.chmod(0o600)
        self.assertEqual(EasyID3(result.output_path)["title"], ["Song"])
        payload, = self.queue.list_state_payloads("done")
        self.assertEqual(payload["state"], "written")
        TaggingResultsReport().update_from_package(payload)
        self.assertEqual(rows(report)[0]["tag_state"], "written")
