import csv
import datetime
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "source"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from autotagging.runtime_tagging.results_report import TaggingResultsReport
from infrastructure.os_interactions import OSInteractions
from utility.utils import DownloadResult


class TestSaveDownloadResults(unittest.TestCase):
    def test_unrelated_untagged_row_survives_until_seed_is_restored(self):
        report = TaggingResultsReport()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.csv"
            media = Path(tmp) / "Song.mp3"
            result = DownloadResult(success=True, errors=[], video_url="original", output_path=media)
            payload = {"job_id": "job", "source": {"url": "original"}, "state": "written",
                       "final_output_path": str(media), "result_report": {"report_path": str(path)}}
            report.upsert_download_results([result], report_path=path)
            matching = path.read_bytes()
            conflict = matching.replace(b"original", b"unrelated")
            for replay in (False, True):
                with self.subTest(replay=replay):
                    path.write_bytes(conflict)
                    with self.assertRaises(ValueError) as failure:
                        report.update_from_package(payload, replay=replay)
                    self.assertIn(str(path), str(failure.exception))
                    self.assertIn(str(media), str(failure.exception))
                    self.assertEqual(path.read_bytes(), conflict)

            path.write_bytes(matching)
            with self.assertRaises(ValueError):
                report.update_from_package(payload, replay=True)
            self.assertEqual(path.read_bytes(), matching)
            report.update_from_package(payload)
            report.update_from_package(payload, replay=True)
            with path.open(newline="", encoding="utf-8") as handle:
                row, = csv.DictReader(handle)
            self.assertEqual((row["job_id"], row["video_url"], row["tag_state"]),
                             ("job", "original", "written"))

    def test_downloader_preserves_untagged_row_from_another_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = TaggingResultsReport()
            path = Path(tmp) / "results.csv"
            result = DownloadResult(success=True, errors=[], video_url="first", output_path=Path("song.mp3"))
            report.upsert_download_results([result], report_path=path)
            before = path.read_bytes()
            result.video_url = "second"
            with self.assertRaises(ValueError):
                report.upsert_download_results([result], report_path=path)
            self.assertEqual(path.read_bytes(), before)

    def test_single_job_identity_is_checked_in_both_write_orders(self):
        report = TaggingResultsReport()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.csv"
            result = DownloadResult(success=True, errors=[], video_url="source-url",
                                    output_path=Path("song.mp3"), tagging_job_id="job")
            payload = {"job_id": "job", "source": {"url": result.video_url}, "state": "written",
                       "final_output_path": "song.mp3", "result_report": {"report_path": str(path)}}

            def downloader():
                report.upsert_download_results([result], report_path=path)

            def worker():
                report.update_from_package(payload)

            for seed, update in ((downloader, worker), (worker, downloader)):
                path.unlink(missing_ok=True)
                seed()
                original = path.read_bytes()
                for old, new in ((b"source-url", b"other-url"), (b"song.mp3", b"other.mp3")):
                    with self.subTest(first=seed.__name__, field=old):
                        edited = original.replace(old, new)
                        self.assertNotEqual(edited, original)
                        path.write_bytes(edited)
                        with self.assertRaises(ValueError):
                            update()
                        self.assertEqual(path.read_bytes(), edited)
                path.write_bytes(original)
                update()
                with path.open(newline="", encoding="utf-8") as handle:
                    row, = csv.DictReader(handle)
                self.assertEqual((row["job_id"], row["tag_state"]), ("job", "written"))

    def test_duplicate_jobs_block_downloader_worker_and_replay_until_repaired(self):
        report = TaggingResultsReport()
        result = DownloadResult(success=True, errors=[], video_url="original", tagging_job_id="job")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.csv"
            payload = {"job_id": "job", "source": {"url": "original"}, "state": "written",
                       "final_output_path": "", "result_report": {"report_path": str(path)}}
            report.upsert_download_results([result], report_path=path)
            clean = path.read_bytes()
            header, row = clean.splitlines(keepends=True)
            conflict = row.replace(b"original", b"conflict")
            for rows in (row + conflict, conflict + row, row + row):
                for update in (lambda: report.upsert_download_results([result], report_path=path),
                               lambda: report.update_from_package(payload),
                               lambda: report.update_from_package(payload, replay=True)):
                    with self.subTest(rows=rows, update=update):
                        path.write_bytes(header + rows)
                        with self.assertRaisesRegex(ValueError, "Duplicate"):
                            update()
                        self.assertEqual(path.read_bytes(), header + rows)
            path.write_bytes(clean)
            report.update_from_package(payload, replay=True)
            report.upsert_download_results([result], report_path=path)
            with path.open(newline="", encoding="utf-8") as handle:
                saved, = csv.DictReader(handle)
            self.assertEqual((saved["video_url"], saved["tag_state"]), ("original", "written"))

    def test_repeated_untagged_rows_survive_and_duplicate_input_is_rejected(self):
        report = TaggingResultsReport()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.csv"
            result = DownloadResult(success=True, errors=[], video_url="url")
            for _ in range(2):
                report.upsert_download_results([result, result], report_path=path)
            before = path.read_bytes()
            self.assertEqual(len(before.splitlines()), 3)
            result.tagging_job_id = "same"
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                report.upsert_download_results([result, result], report_path=path)
            self.assertEqual(path.read_bytes(), before)

    def test_batch_single_results_write_header_once_then_append_rows(self):
        timestamp = datetime.datetime(2026, 5, 16, 12, 0, 0)
        first_result = DownloadResult(
            success=True,
            errors=[],
            video_title="First Video",
            video_url="https://www.youtube.com/watch?v=first",
        )
        second_result = DownloadResult(
            success=False,
            errors=["network"],
            video_title="Second Video",
            video_url="https://www.youtube.com/watch?v=second",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            OSInteractions.save_download_results([first_result], tmpdir, timestamp=timestamp, batch_mode=True)
            OSInteractions.save_download_results([second_result], tmpdir, timestamp=timestamp, batch_mode=True)

            output_path = Path(tmpdir) / "2026-05-16_12-00-00_batch_results.csv"
            self.assertTrue(output_path.exists())

            lines = output_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(
                lines[0],
                "job_id,video_url,playlist_title,source_author,source_title,final_output_path,download_status,download_errors,tag_state,written_artist,written_title,resolved_artist,resolved_title,resolved_album,candidate_source,candidate_confidence,candidate_write_allowed,enrichment_source,tag_reason,candidate_notes",
            )
            self.assertEqual(len(lines), 3)
            self.assertIn("First Video", lines[1])
            self.assertIn("Second Video", lines[2])
            self.assertIn("downloaded", lines[1])
            self.assertIn("download_failed", lines[2])


if __name__ == "__main__":
    unittest.main()
