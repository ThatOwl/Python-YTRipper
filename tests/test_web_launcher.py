import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from source.web import launcher


class WebLauncherTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    @patch.dict(sys.modules, uvicorn=Mock())
    @patch.object(launcher.threading, "Thread")
    @patch.object(launcher.subprocess, "run")
    def test_failed_upgrade_still_starts_local_server(self, run, thread):
        run.return_value.returncode = 1
        launcher.main()
        command = run.call_args.args[0]
        self.assertEqual(command[:5], [sys.executable, "-m", "pip", "install", "--upgrade"])
        self.assertIn("--require-virtualenv", command)
        self.assertEqual(command[-2:], ["-r", str(Path(__file__).resolve().parents[1] / "requirements.txt")])
        self.assertEqual(thread.call_args.kwargs["args"], ("127.0.0.1", 8000, "http://127.0.0.1:8000/"))
        thread.return_value.start.assert_called_once()
        sys.modules["uvicorn"].run.assert_called_once_with(
            "web.main:app", host="127.0.0.1", port=8000, reload=False
        )

    @patch.dict(os.environ, {
        "YTRIPPER_WEB_UPDATE": "0",
        "YTRIPPER_WEB_OPEN_BROWSER": "false",
        "YTRIPPER_WEB_HOST": "localhost",
        "YTRIPPER_WEB_PORT": "8010",
        "YTRIPPER_WEB_RELOAD": "true",
    })
    @patch.dict(sys.modules, uvicorn=Mock())
    @patch.object(launcher.threading, "Thread")
    @patch.object(launcher.subprocess, "run")
    def test_manual_launch_with_reload(self, run, thread):
        launcher.main()
        run.assert_not_called()
        thread.assert_not_called()
        sys.modules["uvicorn"].run.assert_called_once_with(
            "web.main:app", host="localhost", port=8010, reload=True
        )

    @patch.object(launcher.time, "sleep")
    @patch.object(launcher.webbrowser, "open")
    @patch.object(launcher, "HTTPConnection")
    def test_opens_only_after_ui_responds(self, connection, browser, sleep):
        from source.web.html_shell import render_index_html

        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.side_effect = [b"Other server", render_index_html().encode()]
        connection.return_value.request.side_effect = [ConnectionRefusedError(), None, None]
        launcher.open_when_ready("localhost", 8010, "http://localhost:8010/")
        self.assertEqual(sleep.call_count, 2)
        browser.assert_called_once_with("http://localhost:8010/")

    @patch.object(launcher.time, "monotonic", side_effect=[0, 1, 31])
    @patch.object(launcher.time, "sleep")
    @patch.object(launcher.webbrowser, "open")
    @patch.object(launcher, "HTTPConnection")
    def test_timeout_does_not_open_another_service(self, connection, browser, sleep, clock):
        connection.return_value.getresponse.return_value.status = 404
        launcher.open_when_ready("localhost", 8010, "http://localhost:8010/")
        browser.assert_not_called()
