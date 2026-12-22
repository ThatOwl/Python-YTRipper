# Python-YTRipper

A small, opinionated YouTube downloader toolkit built around `pytubefix` and `ffmpeg`.
It is intended for private use, experimentation, and gradual extension, with a strong focus on a Linux-first CLI workflow.

## Disclaimer

- heavily supported by copilot as learning objectives are architecture, unit-testing, API-integration and error handling. (Not primarily coding or efficiency)
- not all copied/inspired code sections are referenced yet

### Current state

- Downloads for videos and playlists work
- many features work
- Some edge cases and YouTube-side breakage still exist
- Linux is the primary target right now; WSL can work if paths and tools are set up carefully
- native Windows PowerShell wrappers exist; see [README_windows.md](README_windows.md)
- To start the [Web UI](README_WebUI.md#launching-the-web-ui), double-click `start_web_ui.cmd` on Windows or run `./start_web_ui.sh` on Linux. The launcher updates Python packages in the project environment and opens your browser.

---

## Features

- Download YouTube videos and playlists
- Audio-only or video download options
- Loop mode with session persistance
- One-shot command-line mode for automation
- Presets and per-user saved defaults
- Thumbnail download for audio conversion workflows
- Stream conversion and merging via `ffmpeg`

---

## Installation

On Windows, follow the [double-click setup guide](README_windows.md) to start without Git or a PowerShell profile.

Prerequisites:

- Python 3.10+
- `ffmpeg` and `ffprobe` installed and available on `PATH`
- usage of `venv`

Install system packages:

```bash
sudo apt install python3-full python3-venv ffmpeg
```

### Installer

For a new installation, download [install.sh](microtools/install.sh) or [install.ps1](microtools/install.ps1) into an empty folder. Run `bash install.sh` or `.\install.ps1`. The installer uses Git to clone the default branch, sets up the project environment and installs requirements. Bash configures aliases automatically. On Windows, add `-Aliases` to opt in to profile integration.

### Updating in place

Stop running jobs and the Web UI first. From the project folder, run `./microtools/install.sh` or `.\microtools\install.ps1` for the menu, or use one of these commands directly.

| Action | Bash | PowerShell |
| --- | --- | --- |
| Update code and Python packages | `./microtools/install.sh --update` | `.\microtools\install.ps1 -Update` |
| Upgrade packages only | `./microtools/install.sh --dependencies` | `.\microtools\install.ps1 -Dependencies` |
| Update code only | `./microtools/install.sh --repo-only` | `.\microtools\install.ps1 -RepoOnly` |
| Install missing dependencies (Bash also restores aliases) | `./microtools/install.sh --repair` | `.\microtools\install.ps1 -Repair` |

Code updates follow the current branch's configured upstream and require a Git checkout. Git keeps unrelated local edits and stops if the branches diverge or incoming files would overwrite local changes. If that happens, review `git status` and back up your edits before resolving the conflict. Some settings and presets under `config/` are tracked files.

Package updates use the project's virtual environment (`.venv-windows` for new Windows installs, `.venv` for Linux and WSL). If pip fails after Git succeeds, the code stays updated. Retry the packages-only command once the problem is fixed.

**Fresh install with backup** is available only in the menu. It clones the default branch first, moves the existing installation to a timestamped sibling folder and starts with fresh settings. Earlier backups are kept.

### Manual Installation

```bash
git clone https://github.com/ThatOwl/Python-YTRipper.git
cd Python-YTRipper

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

If you run into externally-managed-environment issues:

```bash
rm -rf .venv
python3 -m venv --without-pip .venv
source .venv/bin/activate
curl -sS https://bootstrap.pypa.io/get-pip.py | python
python3 -m pip install -r requirements.txt
```

### Enthusiaste setup notes

- TODO 
- all config options and files and their usage/influence of behaviour
- fmpeg behaviour
- autotag behaviour
- 

---

## Usage

### Auto-tagging pipeline

The main downloader now supports early-stage tagging package preparation:

- `-at, --autotag true`
  - downloads normally
  - prepares tagging queue packages
  - starts a lightweight background worker that currently performs shared title normalization asynchronously
- `--prepare-tagging true`
  - downloads normally
  - prepares tagging queue packages only
  - does not start worker-based processing

This is the first architectural slice toward fuller embedded autotagging. The richer standalone tagging tool and MusicBrainz-heavy processing remain separate work in progress.

For the current standalone autotagger workflow, use:

- `./start_autotagger_w_args.sh --loop`
- `./start_autotagger_w_args.sh scan-dir --directory ~/Music`
- shell helpers from `microtools/shell_aliases.sh`
  - `tagDir [directory]` scans the current shell directory when no default/argument is provided
  - `tagDirFast [directory]` does the same scan without MusicBrainz enrichment
  - `tagDirAll [directory]` scans everything, including already-tagged files
  - `tagApply <csv>` writes reviewed CSV suggestions back into the files

For legacy reference only, see:

- `scripts/python-autotagger.py`
- `scripts/README_auto_tagging.md`
- `README_Autotagger.md`

### Interactive Loop Mode

```bash
# from project root
./start_w_args.sh --loop
# or (shell alias)
ytl 
```

Starts the prompt-based loop. Each entered line is parsed like a normal one-shot CLI command.
When `prompt_toolkit` is installed and the CLI is running in a real terminal, loop mode also gets:

- arrow-key editing
- command history across sessions
- `Ctrl-R` history search
- completion for flags, common flag values, and filesystem paths after `-f` / `-o`

### Command Mode

**REQUIRS**
- **virtual envirnoment when launched via python3 ...**  
- **commands launched from application root**  


```bash
source .venv/bin/activate
python3 source/yt_ripper.py <URL> [options]
./start_w_args.sh <URL> [options]
```

### Examples

```bash
# Audio-only download
python3 source/yt_ripper.py "https://www.youtube.com/watch?v=7S_cMrxjZFo" -a true

# Batch mode from file
python3 source/yt_ripper.py -f ./tests/test_download.txt

# Show info without downloading
python3 source/yt_ripper.py "https://www.youtube.com/watch?v=7S_cMrxjZFo" --info
```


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

### Presets

Immutable presets live in `config/presets/immutable/` and can be loaded with:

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

### Main CLI flags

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

### Current behavior notes

- Loop mode replaces the older interactive menu flow.
- Loop mode uses `prompt_toolkit` when available in a real terminal and falls back to basic input in non-interactive contexts.
- `--menu` is no longer supported.
- `save_results` writes result CSVs for batch/file-driven runs and for direct playlist URLs.
- Single standalone video URLs still do not write result CSVs. (as result easily be managed by user)
- Batch result saving is still a young feature and may keep evolving.
- `autotag` currently performs asynchronous package preparation, background title normalization, conservative candidate resolution, and safe metadata writes for high-confidence cases. It does not yet replace the richer standalone autotagging workflow.
- `argcomplete` support is optional and not a primary workflow.

---

## Project Structure

```text
Python-YTRipper/
├── config/
│   ├── default_settings_<username>.json
│   └── presets/
├── microtools/
│   ├── install.sh
│   └── shell_aliases.sh
├── source/
│   ├── yt_ripper.py
│   ├── application/
│   ├── cli/
│   ├── domain/
│   ├── infrastructure/
│   └── utility/
├── scripts/
│   ├── python-autotagger.py
│   ├── README_auto_tagging.md
│   └── ...
├── tests/
├── start_autotagger_w_args.sh
├── start_w_args.sh
└── requirements.txt
```

---

## Development

### Running Tests

There is no authoritative full test suite yet. A few focused regression tests exist for selected helpers and recent fixes.

Example:

```bash
.venv/bin/python -m unittest discover -s tests -t . -p 'test*.py' -v
```

### Debugging in VS Code

See `.vscode/launch.json` for local debug configurations.

## Troubleshooting

**HTTP 403 or an empty download**

The CLI and Web UI try each item up to three times in total for HTTP 403, selected transient network errors, or an empty stream. Each retry waits five seconds, fetches fresh stream URLs and restarts the item, including both tracks for a video. An ordinary stream HTTP 404 ends the attempt immediately. Persistent failures appear once in the results. Playlists continue with the next item.

FFmpeg decodes audio and video before the downloader accepts new or existing output. Validation can add time for long recordings. Failed transfers are discarded automatically. If an earlier run left a zero-byte file at the exact output path, retry the same download in the same folder. Cleanup leaves nonempty files, links and other extensions alone. If a nonempty file is damaged, move it aside or choose a fresh destination before retrying.

**Issue: `ModuleNotFoundError`**

- Make sure you're running from the repository root
- Ensure the virtual environment is activated: `source .venv/bin/activate`

**Issue: `ffmpeg` not found**

- Install `ffmpeg`: `sudo apt install ffmpeg`

**Issue: Installation fails**

- Check Python version: `python3 --version` (requires 3.10+)
- Ensure `pip` is installed: `python3 -m pip --version`

---

## Contributing

See the [contribution guide](CONTRIBUTING.md) for branch names, the local name checker and QA handover steps.

Contributions are welcome. Suggested areas:

- Add more focused tests
- Improve error handling and recoverability
- Improve user-facing documentation
- Add a GUI or a simple HTTP API

Please follow the existing code style and add tests for new logic when practical.

---

## [License](https://github.com/RF-at-FH-Joanneum/Python-YTRipper/blob/main/LICENSE)

---

## Final notes

This project is intended for private / personal use. Respect YouTube's Terms of Service and copyright rules when downloading content. Use responsibly.
