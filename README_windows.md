# Python-YTRipper on Windows

## Start the Web UI

1. Install [Python for Windows](https://www.python.org/downloads/windows/) for your account with pip and the Python launcher or PATH option. Use Python 3.10 or newer. If Python already works, skip this step.
2. Extract the whole ZIP to a folder you can edit, such as a new folder under your user folder. A Git checkout also works. Avoid Program Files and running inside the ZIP.
3. Double-click **start_web_ui.cmd**. Leave the console open. The first run downloads packages and can take a few minutes. Your browser should open when the server is ready. If it doesn't, open the address in the console, usually [http://127.0.0.1:8000/](http://127.0.0.1:8000/).
4. Check **Health & Status** and the download folder before starting a job. For merging or conversion, put the folder containing `ffmpeg.exe` on your **user** PATH and restart the app. The Python package alone cannot provide this command.

Press **Ctrl+C** in the console to stop the server. Closing the browser tab leaves it running. Use the same batch file next time. See the [Web UI guide](README_WebUI.md) for downloads, settings and updates.

No administrator access, shell profile, virtual environment activation or permanent execution policy change is needed. The batch file runs PowerShell with a policy for that process only. Windows can still show warnings for downloaded files. Use a copy you trust. If your organization blocks scripts, contact its support team.

## If startup fails

- **Python missing or Microsoft Store opens** — A shortcut can exist without Python installed. Install Python for your account and reopen the batch file. In a new terminal, check `py -3 --version` or `python --version`.
- **Access denied** — Move the entire extracted project to a folder you can edit. The app writes settings under `config` and job history under `runtime/web-gui`. Check the download destination separately. Back up these folders before replacing a ZIP installation.
- **Missing packages or Uvicorn** — Check your connection and start again with package updates enabled. Only use `YTRIPPER_WEB_UPDATE=0` after setup. Run the repair command below if needed.
- **Damaged environment** — With the app stopped, rename `.venv-windows` and launch again. Windows creates this directory for new installs and can reuse a working Windows `.venv`. Leave a Linux or WSL `.venv` in place.
- **Wrong drive** — The shipped custom preset 0 uses `/mnt/d/Program_Targets/RipperTarget`, which resolves to `D:\Program_Targets\RipperTarget` on Windows. If you have no D: drive, choose a local destination before downloading.

## Optional command line and maintenance

Open PowerShell in the extracted folder. Run only the command you need. These examples work with a process-only policy when local policy permits it.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\microtools\install.ps1 -Repair
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_w_args.ps1 --help
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_autotagger_w_args.ps1 --help
```

Both CLI wrappers install missing requirements. If your shell already permits scripts, the shorter commands below work directly. Quote paths containing spaces. For example, use `-o "D:\Music Downloads"`.

Repair leaves your PowerShell profile alone. To add helper commands, use `-Repair -Aliases` only if your shell permits profile scripts. A profile warning does not prevent normal startup. Git is only needed for cloning or [updating code in place](README.md#updating-in-place). Keep repository updates disabled for ZIP copies.

## Usage

### Interactive Loop Mode

From the project root:

```powershell
.\start_w_args.ps1 --loop
```

This starts the prompt-based loop. Each entered line is parsed like a normal one-shot CLI command.

When `prompt_toolkit` is installed and the CLI is running in a real terminal, loop mode can also provide:

- arrow-key editing
- command history across sessions
- `Ctrl-R` history search
- completion for flags, common flag values, and filesystem paths after `-f` / `-o`

### Command Mode

Use one-shot commands like this:

```powershell
.\start_w_args.ps1 <URL> [options]
```

### Examples

```powershell
# Audio-only download
.\start_w_args.ps1 "https://www.youtube.com/watch?v=7S_cMrxjZFo" -a true

# Batch mode from file
.\start_w_args.ps1 -f .\tests\test_download.txt

# Show info without downloading
.\start_w_args.ps1 "https://www.youtube.com/watch?v=7S_cMrxjZFo" --info
```

---

## Auto-Tagging Pipeline

The main downloader includes an early-stage autotagging pipeline.

- `-at, --autotag true`
  - downloads normally
  - prepares tagging queue packages
  - starts a lightweight background worker
- `--prepare-tagging true`
  - downloads normally
  - prepares tagging queue packages only
  - does not start worker-based processing

This area is still more experimental than the main downloader.

Windows-specific caution:

- the autotagging flow is more likely than the base downloader to expose platform-specific rough edges
- background worker behavior has a higher chance of surprises than simple one-shot downloads
- if you are testing Windows viability, validate normal downloading first before enabling autotagging

Example:

```powershell
.\start_w_args.ps1 "https://www.youtube.com/watch?v=7S_cMrxjZFo" -at true
```

---

## Standalone Autotagger on Windows

There is also a separate standalone autotagging CLI.

The native Windows wrapper is:

```powershell
.\start_autotagger_w_args.ps1 --help
```

Interactive loop:

```powershell
.\start_autotagger_w_args.ps1
.\start_autotagger_w_args.ps1 --loop
```

Available commands include:

- `run`
- `status`
- `session`
- `events`
- `review-list`
- `review-override`
- `review-approve`
- `review-reject`
- `plan-session`
- `plan-queue`
- `retry`
- `retry-run`
- `scan-dir`
- `apply-csv`

Examples translated to Windows paths:

```powershell
.\start_autotagger_w_args.ps1 status
.\start_autotagger_w_args.ps1 session --session-id <session-id>
.\start_autotagger_w_args.ps1 events --event-type candidate_resolved --limit 20
.\start_autotagger_w_args.ps1 review-list
.\start_autotagger_w_args.ps1 review-override --job-id <job-id> --artist "Artist" --title "Title"
.\start_autotagger_w_args.ps1 review-approve --job-id <job-id> --note "ready to retry"
.\start_autotagger_w_args.ps1 review-reject --job-id <job-id> --reason "needs manual research"
.\start_autotagger_w_args.ps1 plan-session --session-id <session-id>
.\start_autotagger_w_args.ps1 plan-queue
.\start_autotagger_w_args.ps1 retry --job-id <job-id>
.\start_autotagger_w_args.ps1 retry --session-id <session-id> --source-state skipped
.\start_autotagger_w_args.ps1 retry-run --job-id <job-id>
.\start_autotagger_w_args.ps1 scan-dir --directory "D:\Music\Rammstein"
.\start_autotagger_w_args.ps1 apply-csv --csv "D:\Music\Rammstein\2026-05-19_Rammstein_tag_suggestions.csv"
```

The optional `-Aliases` switch adds PowerShell helper functions via `microtools/shell_aliases.ps1`, including `ytl`, `ytf`, `ytp`, `tagLoop`, `tagStatus`, `tagDir`, `tagDirFast`, `tagDirAll`, `tagApply`, and `slf`.

The `slf` helper now also has a native Windows implementation through `scripts/show_large_files.ps1`.

### Local Directory CSV Workflow

`scan-dir`:

- walks one root recursively
- inspects supported files in place
- skips already-tagged files by default
- uses filename, folder context, and optional MusicBrainz confirmation to propose tags
- writes one CSV with current and proposed values

`apply-csv`:

- reads the edited CSV back
- writes only rows whose `apply_mode` is set to a write-like value such as `write`
- updates the same CSV with write results
- writes tags directly into the original files

---

## Configuration

The main config file is:

- `config/default_settings_<username>.json`

If it does not exist, it is created automatically from internal defaults.

Important preferences:

- `default_download_directory`
- `audio_only`
- `audio_mp3`
- `visible_loglevel`
- `preferred_[video|audio]_quality`
- `preferred_resolution`
- `preferred_abr`
- `no_dir_date`
- `save_results`
- `autotag`
- `prepare_tagging`

Windows note:

- use Windows paths in your saved config, for example `"C:\\Users\\YourName\\Downloads\\RipperDownloads"`
- some repo examples and existing preset values may still show Linux or WSL-style paths

### Presets

Immutable presets can be loaded with:

- `-lp ah` for audio-high
- `-lp vh` for video-high
- `-lp vl` for video-low
- `-lp test` for test-mode
- `-lp ds` for datasaver

Custom presets use ids `0` to `9`:

- `-lp 0` loads `config/presets/custom/0__custom_preset.json`
- `-sc 0` saves the current session options to custom preset `0`

Other useful config-related flags:

- `-sp true` shows the effective options before running
- `-sc true` saves the current session options to the default per-user config

---

## Main CLI Flags

- `-f, --file` batch input file (`.txt` or `.csv`)
- `-i, --info` show video or playlist info without downloading
- `-a, --audio_only` download audio only
- `-a3, --audio_mp3` convert audio output to mp3
- `-q, --preferred_quality` quality alias (`high`, `medium`, `low`)
- `-r, --preferred_resolution` target resolution
- `-au, --preferred_abr` preferred audio bitrate
- `-hf, --high_fps` prefer `60`, `30`, or `0/any`
- `-o, --download_directory` target directory
- `-nd, --no_dir_date` disable automatic date prefix on playlist folders
- `-lp, --load_preset` load preset
- `-sc, --save-config` save current config/defaults
- `-sp, --show_preset` print effective options before running
- `-sr, --save-results` save CSV download results in batch mode
- `-vl, --visible-loglevel` set console log verbosity
- `-at, --autotag` prepare tagging packages and start the background tagging worker
- `--prepare-tagging` prepare tagging packages without starting worker processing

---

## Current Behavior Notes

- Loop mode replaces the older interactive menu flow.
- Loop mode uses `prompt_toolkit` when available in a real terminal and falls back to basic input in non-interactive contexts.
- `--menu` is no longer supported.
- `save_results` writes result CSVs for batch/file-driven runs and for direct playlist URLs.
- Single standalone video URLs still do not write result CSVs.
- Batch result saving is still a young feature and may keep evolving.
- `autotag` currently does not replace the richer standalone autotagging workflow.
- `argcomplete` support is optional and not a primary workflow.
