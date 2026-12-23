# Python-YTRipper Web UI

Use the Web UI to download a YouTube video or playlist from your browser. The server runs on your computer and saves files in the download directory shown in **Settings for this tab**.

## Launching the Web UI

Install Python 3.10 or newer with `venv` and pip. Install FFmpeg on your PATH for media processing.
The first launch needs an internet connection to install Python packages.

- **Windows** — Double-click `start_web_ui.cmd` in the extracted project folder. See the [Windows setup guide](README_windows.md).
- **Linux / WSL** — Run `./start_web_ui.sh` from the project folder. On desktops that support running executable scripts, choose **Run in Terminal**.

The launcher creates `.venv` on Linux/WSL and `.venv-windows` on Windows if needed. A working legacy Windows `.venv` is reused. On each launch it uses pip to install or upgrade packages from `requirements.txt` in that environment, which the CLI also uses.
If pip fails, the launcher tries the installed packages.

The launcher leaves the repository unchanged by default. To [update the current Git branch](README.md#updating-in-place) before starting, set `YTRIPPER_WEB_UPDATE_REPO=1`. If Git cannot update safely, startup stops before pip or the server runs. Leave this option off for offline use or ZIP installations.

The default browser opens when the local server responds. If no browser opens (for example, in WSL), visit [http://127.0.0.1:8000/](http://127.0.0.1:8000/) or the address printed in the terminal.

**Keep the terminal open** while using the app. Press **Ctrl+C** there to stop the server. Closing the browser tab leaves it running.

## Download a video or playlist

1. Check **Health & Status** for missing dependencies. After fixing a problem, select **Refresh Health** to check again.
2. In **Settings for this tab**, choose Video, M4A, MP3, WebM or raw streams and check the download directory. Raw mode keeps original streams without conversion. If a preset requests conflicting outputs, choose one before starting. Audio and video quality are separate. The resolution preference can be exceeded.
3. Paste one video or playlist link into **YouTube URL**. The app checks the URL format automatically.
4. Optionally select **Inspect URL** to fetch a preview from YouTube. The **Inspector** shows available details such as the title and playlist item count. If you change the URL, inspect it again for a fresh preview.
5. Select **Start Job** once. It submits the URL and all settings in this tab as they were when you clicked. **No Apply or Save is needed.** The confirmation shows the job ID, output and expanded destination. Open **Job Detail** for the accepted options, progress, output paths, items and events.

If initial settings fail to load, select **Retry loading settings**. If submission is uncertain, check **Jobs** before trying again. **Refresh history** only reads history. An accepted ID means the server already queued the job, even if history failed to load. If Start reports an older server, restart the updated server and reload the page.

A playlist appears as one job. Check its individual items for failed downloads. The Web UI currently accepts one URL per job and has no pause or cancel controls. For batch input from a file, see the [CLI README](README.md).

### Playlist reports and automatic tagging

**Job Detail** shows the playlist directory. With **Save results** enabled, the **Results file** points to a CSV in the download directory. It includes failed items. Single-video jobs follow the CLI convention and omit the CSV.

**Autotag** enables **Save results** and starts a background worker for successful downloads from that job. Download status can be complete while the worker is still updating the CSV. Check each item's tagging status and reason in **Job Detail**. A completed download may show **skipped** or **review** for tagging. Inspect the recording before applying further edits if an interrupted write needs review. On restart, the server resumes unfinished packages recorded for completed web downloads. It leaves unrelated packages alone.

Automatic tagging of existing files requires a matching source URL and SHA-256 digest in `runtime-tagging/media-identity/`. Older downloads, files edited outside the worker, and files whose identity record was removed may fail this check. Use a fresh destination to download a new copy safely. The worker checks the file contents again before writing.

### Presets and saved settings

Each tab starts with a copy of the shared session. Other tabs can change the session while your draft and submitted jobs keep their settings. Reloading the page discards local edits.

- **Load shared preset** replaces the shared session and this tab’s draft. Confirm before discarding local edits.
- **Apply to shared session** makes this draft the default for newly opened tabs and legacy URL-only jobs.
- **Save shared settings** writes the shared session to disk. Apply edits first to enable saving. Other tabs can change both the values and the save target after Apply. Avoid simultaneous preset edits until you finish saving. A read-only starter can redirect the save to the default profile.

Use **Dark Mode** or **Light Mode** to switch themes. The browser remembers this choice separately from your download settings.

## Environment Overrides

The defaults work for local use. Set these variables before starting the launcher to change its behavior.

| Variable | Default | Effect |
| --- | --- | --- |
| `YTRIPPER_WEB_UPDATE_REPO` | `0` | Set to `1` to update from the current branch's upstream before checking packages. |
| `YTRIPPER_WEB_UPDATE` | `1` | Set to `0` to skip pip after the first successful setup. |
| `YTRIPPER_WEB_OPEN_BROWSER` | `1` | Set to `0` to start the server without opening a browser. |
| `YTRIPPER_WEB_PORT` | `8000` | Choose another port if the default is in use. |
| `YTRIPPER_WEB_HOST` | `127.0.0.1` | Controls which address the server listens on. |
| `YTRIPPER_WEB_RELOAD` | `false` | Set to `true` during development to reload the server when source files change. |

Keep the default host for local use. The Web UI has no login, and binding to `0.0.0.0` can expose it to other devices.

To start on port 8010 and skip package updates on Linux or WSL, run

```bash
YTRIPPER_WEB_UPDATE=0 YTRIPPER_WEB_PORT=8010 ./start_web_ui.sh
```

For the same settings in PowerShell, run

```powershell
$env:YTRIPPER_WEB_UPDATE = "0"
$env:YTRIPPER_WEB_PORT = "8010"
.\start_web_ui.ps1
```

## Troubleshooting startup

- **The terminal reports missing packages.** Check your internet connection and restart with updates enabled. The launcher installs FastAPI, Uvicorn and the other Python requirements in the project environment.
- **The server reports that the address is in use.** Check whether the app is already running. If another program uses that port, follow the [port examples](#environment-overrides).
- **The browser stays closed.** The launcher waits up to 30 seconds for the Web UI to respond. Once the server is ready, open the address printed in the terminal.

## Developer reference

The Web UI and CLI share application services. The browser reads job state and events through the API. The backend stores them on disk.

### Shared Services

- `source/application/session_config_service.py`
- `source/application/session_runtime_service.py`
- `source/application/url_inspection_service.py`
- `source/application/download_job_service.py`
- `source/application/health_check_service.py`
- `source/application/job_store.py`
- `source/application/job_event_store.py`

### Web Backend

- `source/web/launcher.py`
- `source/web/api_app.py`
- `source/web/main.py`
- `source/web/html_shell.py`

### API Routes

- `GET /`
- `GET /api/health`
- `GET /api/session-config`
- `POST /api/session-config`
- `GET /api/presets`
- `POST /api/presets/load`
- `POST /api/presets/save`
- `POST /api/url/inspect` includes `supported` for local Start eligibility.
- `POST /api/jobs` accepts a JSON object with `url` and the complete `options` object from `GET /api/session-config`, including your edits. Use JSON booleans and an integer FPS of 0, 30 or 60. See the [request model](source/web/job_request.py) and [output combinations](source/web/output_choices.py).
- `POST /api/jobs/download` is the legacy URL-only route. It uses shared defaults and ignores supplied options. The browser never falls back to this route.
- `GET /api/jobs`
- `GET /api/jobs/{job_id}`

Start validates local URL syntax and settings before queuing. Invalid requests return HTTP 422 with field details. Remote availability is checked during execution. Success returns a job summary with `job_id`, `download_dir` and the normalized `option_snapshot` (for example, `128k` becomes `128kbps`). Start leaves shared settings and preset files unchanged.

For offline regression tests, install Playwright, its Chromium browser and a FastAPI TestClient-compatible HTTP client in a development environment only. Run `python -m unittest tests.qa_web_jobs -v` and `python -m unittest tests.qa_browser -v` in separate processes from discovery.

### Validation history

The July 12, 2026 V1 checks used live playlist URLs through the CLI to verify that the shared download service produced individual playlist results. To check the browser workflow, try a single video and a playlist separately and confirm that **Job Detail** shows the expected items and events for each.
