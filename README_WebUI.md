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

1. Paste one video or playlist link into **YouTube URL**. The app checks its format locally as you type.
2. Choose **Output** and **Download directory**. Raw streams keep the original files without conversion. Resolve conflicting outputs by selecting one. **Additional settings** includes separate audio and video quality preferences. The resolution preference can be exceeded.
3. Optionally select **Check readiness** to check FFmpeg, FFprobe, Python dependencies and write access to this tab’s destination and job storage. This creates missing folders and writes and removes temporary test files. If it fails, edit the settings or retry the check. Editing settings clears the result. Permissions and available space can change after a check.
4. Optionally select **Inspect URL** to fetch a preview from YouTube. **Inspection details** shows the available title, playlist information and raw response. Inspect again after changing the URL.
5. Select **Start download** once. It submits the URL and all settings in this tab as they were when you clicked. **No Apply or Save is needed.** The confirmation shows the job ID, output and expanded destination. Open **Job details** for the accepted options, progress, output paths, items and events.

**Diagnostics** shows application checks, including the saved default directory. These checks run in the background without testing writes. A warning about the saved default still lets you use another destination. If FFmpeg or FFprobe is missing, install both executables, put their directory on PATH and restart the server. The Python module named `ffmpeg` is a separate dependency. Use **Refresh health** to repeat the application checks.

If initial settings fail to load, select **Retry loading settings**. If submission is uncertain, check **Jobs** before trying again. **Refresh history** only reads history. An accepted ID means the server already queued the job, even if history failed to load. If Start reports an older server, restart the updated server and reload the page.

A playlist appears as one job. Check its individual items for failed downloads. The Web UI currently accepts one URL per job and has no pause or cancel controls. For batch input from a file, see the [CLI README](README.md).

### Playlist reports and automatic tagging

**Job details** shows the playlist directory. With **Save results** enabled, the **Results file** points to a CSV in the download directory. It includes failed items. Single-video jobs follow the CLI convention and omit the CSV.

**Autotag** enables **Save results** and starts a background worker for successful downloads from that job. Download status can be complete while the worker is still updating the CSV. Check each item's tagging status and reason in **Job details**. A completed download may show **skipped** or **review** for tagging. Inspect the recording before applying further edits if an interrupted write needs review. On restart, the server resumes unfinished packages recorded for completed web downloads. It leaves unrelated packages alone.

Automatic tagging of existing files requires a matching source URL and SHA-256 digest in `runtime-tagging/media-identity/`. Older downloads, files edited outside the worker, and files whose identity record was removed may fail this check. Use a fresh destination to download a new copy safely. The worker checks the file contents again before writing.

### Presets and saved settings

Each tab starts with a copy of the shared session. Other tabs can change the session while your draft and submitted jobs keep their settings. Reloading the page discards local edits.

1. **Load in this tab** reads a profile from disk. Cancel the confirmation to keep unsaved edits. A failed load keeps the current draft.
2. Edit the settings. Check the name and file path shown under **Save to**. If the shared session differs from the target on disk, expand the comparison to review the differences.
3. **Save preset** writes this tab’s settings to the selected **Save to** target. You can save directly without Apply. Choose another target to save a copy. Read-only starters such as Audio High require you to choose the default profile or a custom slot first.
4. **Apply to shared session** is optional. It updates in-memory defaults for newly opened tabs and legacy URL-only jobs. It leaves preset files and this tab’s save target alone.

If someone changed the selected file, Save keeps your edits and reports a conflict. Choose another **Save to** target to keep a copy, or use **Reload from disk** to replace your draft with the selected target. A failed write leaves edits available for retry. Edits made while a save is running remain in this tab, even if you toggle a setting back to its original value. For example, turning off Autotag and Save results while waiting for a save keeps both off for your next job. Save again to update the file.

Unused slots open with defaults. A damaged preset shows a warning and requires confirmation before replacement. For an unsupported format, choose a valid output first. Repairing a missing or invalid custom slot identity uses the destination slot ID. Back up a damaged file first if you need to recover it.

Avoid editing the same preset in an external editor while saving in the app. A change made in the final instant before replacement can be lost even when Save reports success.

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
- `source/application/preset_service.py`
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
- `source/web/assets/` contains local CSS and browser modules. No frontend build is required.

### API Routes

- `GET /`
- `GET /api/health` returns read-only application diagnostics.
- `POST /api/readiness` accepts the complete job options object directly, without a URL. It returns `ok` and individual checks in `items`. It can create the destination and web runtime directories, but leaves presets, shared settings and the job queue unchanged.
- `GET /api/session-config` provides shared options and an initial `save_target` snapshot with its revision, or null if inaccessible.
- `POST /api/session-config` applies shared session updates.
- `GET /api/presets` lists custom and read-only presets. The default profile uses the ID `default`.
- `GET /api/presets/{id}` returns the source ID, label, path, normalized options, warnings, writable flag and revision. Loading leaves the shared session unchanged.
- `PUT /api/presets/{id}` accepts the complete `options` object used for Start and the target’s `expected_revision` captured at load or selection. Include `confirm_replace: true` only after confirming a warning marked `requires_confirmation`. Only `default` and `0` through `9` are writable. Success returns the saved snapshot and new revision. HTTP 409 means the target changed. Never refresh the revision and resubmit automatically.
- Legacy `POST /api/presets/load` and `POST /api/presets/save` still use the shared session and legacy save flags. Use the named routes for explicit slot IDs.
- `POST /api/url/inspect` includes `supported` for local Start eligibility.
- `POST /api/jobs` accepts a JSON object with `url` and the complete `options` object from `GET /api/session-config`, including your edits. Use JSON booleans and an integer FPS of 0, 30 or 60. See the [request model](source/web/job_request.py) and [output combinations](source/web/output_choices.py).
- `POST /api/jobs/download` is the legacy URL-only route. It uses shared defaults and ignores supplied options. The browser never falls back to this route.
- `GET /api/jobs`
- `GET /api/jobs/{job_id}`

### Preset storage and compatibility

Named saves preserve unrelated JSON keys and valid target identities. Newly initialized slots use their catalog ID. Legacy loading can read a preset through a symbolic link. Named GET rejects a symbolic link with HTTP 503. All preset writers reject symbolic links and non-regular files. CLI and legacy saves also refuse unreadable JSON because those interfaces cannot confirm replacement.

Named, legacy and CLI writers share a publication lock and stage a complete file before replacement. Named saves check the client revision under that lock. Legacy and CLI saves lack a client revision, so a later legacy save can still replace newer settings.

External editors can bypass the lock. A final byte comparison detects edits during staging. An editor can still replace the file after that comparison and before publication. In that case the application can report success and discard the editor’s version. [QA-39 reproduces this interval](tests/qa_web_acceptance.py) by forcing the editor’s rename just before the staged file’s rename. Another comparison would leave the same risk. Recovery of the displaced file needs separate storage review on Linux and Windows.

### Job validation

Start validates local URL syntax and settings before queuing. Invalid requests return HTTP 422 with field details. Remote availability is checked during execution. Success returns a job summary with `job_id`, `download_dir` and the normalized `option_snapshot` (for example, `128k` becomes `128kbps`). Start leaves shared settings and preset files unchanged.

For offline regression tests, install Playwright, its Chromium browser and a FastAPI TestClient-compatible HTTP client in a development environment only. Run `python -m unittest tests.qa_web_jobs -v`, `python -m unittest tests.qa_web_presets -v` and `python -m unittest tests.qa_browser -v` in separate processes from discovery.

### Validation history

The July 12, 2026 V1 checks used live playlist URLs through the CLI to verify that the shared download service produced individual playlist results. To check the browser workflow, try a single video and a playlist separately and confirm that **Job details** shows the expected items and events for each.
