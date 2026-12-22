"""Loopback-only Uvicorn restart probe with isolated storage and explicit metadata."""
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen

from tests import qa_recovery as qa
from application.session_runtime_service import SessionRuntimeService
from application.state_models import SessionConfigState
from web.api_app import create_app


def server(root):
    import socket
    import uvicorn
    fixture = qa.Recovery()
    fixture.root = root
    fixture.queue = qa.TaggingQueueStore(root / "queue")
    fixture.opts = qa.DownloadOptions(default_download_directory=str(root), audio_only=True,
                                      audio_mp3=True, autotag=True, save_results=True)
    jobs = qa.DownloadJobService(job_store=qa.JobStore(root / "jobs"),
                                 event_store=qa.JobEventStore(root / "events.jsonl"))
    runtime = SessionRuntimeService(initial_state=SessionConfigState(options=fixture.opts))
    app = create_app(session_runtime_service=runtime, download_job_service=jobs)
    instance = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    def stop():
        while not (root / "stop").exists():
            time.sleep(.05)
        instance.should_exit = True
    write_tags = qa.TaggingWorker._maybe_write_tags
    def pause(worker, payload):
        if (root / "in-worker").exists():
            return write_tags(worker, payload)
        (root / "in-worker").touch()
        threading.Event().wait(45)
        raise TimeoutError("shutdown barrier")
    with tempfile.TemporaryDirectory() as tmp:
        fixture.media = qa.generate(Path(tmp))
    with socket.socket() as sock, patch("application.download_orchestrator.DownloadOrchestrator",
            return_value=fixture.app([fixture.item("One"), fixture.item("Two")])), patch.object(
            qa.TaggingWorker, "_maybe_write_tags", pause):
        sock.bind(("127.0.0.1", 0))
        (root / "port").write_text(str(sock.getsockname()[1]))
        threading.Thread(target=stop, daemon=True).start()
        instance.run(sockets=[sock])


class Shutdown(unittest.TestCase):
    def test_restart_after_tag_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            queue = qa.TaggingQueueStore(root / "queue")
            for phase in ("first", "restart"):
                proc = subprocess.Popen([sys.executable, "-m", "tests.qa_web_shutdown", tmp])
                try:
                    deadline = time.monotonic() + 15
                    while time.monotonic() < deadline and proc.poll() is None:
                        try:
                            url = "http://127.0.0.1:" + (root / "port").read_text()
                            with urlopen(url + "/api/jobs", timeout=1) as resp:
                                history = json.load(resp)
                            break
                        except OSError:
                            time.sleep(.1)
                    else:
                        self.fail("test server did not start")
                    if phase == "first":
                        request = Request(url + "/api/jobs/download", json.dumps({"url": qa.LIST}).encode(),
                                          headers={"Content-Type": "application/json"})
                        with urlopen(request, timeout=5) as response:
                            job_id = json.load(response)["job_id"]
                        for _ in range(100):
                            if (root / "in-worker").exists():
                                break
                            time.sleep(.05)
                        self.assertTrue((root / "in-worker").exists())
                    else:
                        self.assertEqual(history[0]["job_id"], job_id)
                        for _ in range(30):
                            if len(queue.list_state_files("done")) == 2:
                                break
                            time.sleep(.1)
                    with urlopen(url + "/api/jobs/" + job_id, timeout=5) as resp:
                        summary = json.load(resp)["summary"]
                    print(phase, summary["status"], [len(queue.list_state_files(s))
                          for s in ("processing", "pending", "done")], flush=True)
                finally:
                    (root / "stop").touch()
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        proc.terminate()
                        proc.wait(timeout=5)
                        raise
                    (root / "stop").unlink()
                    (root / "port").unlink(missing_ok=True)
            incomplete = sum(len(queue.list_state_files(s)) for s in ("processing", "pending"))
            if incomplete:
                # Model elapsed stale age explicitly, then verify the recovery path.
                queue.recover_stale_processing(max_age_seconds=0)
                qa.TaggingWorker(queue_store=queue, idle_timeout=0).run_until_idle()
                self.assertEqual(len(queue.list_state_files("done")), 2)
                self.assertTrue(all(r["tag_state"] == "written" for r in qa.rows(summary["results_path"])))
            self.assertEqual(incomplete, 0, "web restart left automatic tagging unfinished")


if __name__ == "__main__":
    server(Path(sys.argv[1]))
