# Windows startup and permissions audit

## Native Windows results · WEB-01 · 2026-12-25

**The WEB-01 file safety checks passed on native Windows.** QA-40 through QA-42 passed. The accepted QA-39 interval reproduced exactly. The separate CLI probes reproduced QA-43 through QA-46. Keep the broader release on hold for QA-43 and the previously recorded QA-37. This run did not retest QA-37.

Tested `qa/cli-regression` at `f96226129671096ce3699cfeb661a22f491f5cc1`. Its application files match `d2b625d841c5c0dcc4fcc170cf019525dc2ea5dd`. The transferred ZIP matched SHA-256 `d755f77878d3e5b4f8075bf3a2881be84e94a34f576803253717e51ffeb2639f`. Checked the extracted source and tests against the archive. See [captured test evidence and versions](docs/qa/native-windows-f962261.txt).

| Acceptance check | Actual result |
|---|---|
| Separate processes, same revision | **10/10 passed.** Each dedicated run committed exactly one save, rejected one conflicting writer and matched the winning FPS on disk. The full suite also passed this test. |
| Read-only file | **Pass.** HTTP 403 while read-only, unchanged file set and bytes. After restoring permissions, the same revision saved FPS 30 with HTTP 200. |
| Open reader denying delete sharing | **Pass.** HTTP 403 with WinError 5 during replacement. The reader and disk retained original bytes. Closing the reader allowed HTTP 200 with the same revision and FPS 30. Both permission cases were repeated with response logging. |
| Partial serialization and failed replacement | **Pass.** Injected failures returned 503. Files and session were unchanged, the draft remained dirty, and retry succeeded. No extra staged files were found in the checked fixture directories. Temporary lock files remained by design. |
| Browser, slots and changes during Save | **Pass.** The stale tab conflicted, edits during staging survived, later job settings were retained, both custom identities round-tripped, and cancel then confirmed replacement worked. |
| QA-39 | **Accepted limitation.** The forced external rename after validation produced 200 and lost the external bytes. This was the sole web assertion failure. Changes made earlier during staging were detected. |

| Module | Original native result |
|---|---|
| `tests.test_preset_service` | 6 passed |
| `tests.qa_web_presets` | 14 passed, 1 symlink skip |
| `tests.qa_web_acceptance` | 13 passed, 1 symlink skip, QA-39 failed as documented |
| Both skipped symlink tests, separate rerun | 2 passed using the original host token |
| `tests.main_io_test` | 5 passed |
| `tests.qa_cli_surface` | 4 of 9 methods passed. Five methods produced eight failures across QA-43 through QA-46. |

**CLI risk.** Avoid `-sc 1` because it overwrote the default or loaded slot 2. `-sc 0` did nothing. Failed saves returned success alongside successful info, an apostrophe in an output path broke argument parsing and an unmatched quote terminated the prompt. MP4 merge and decode, CSV-driven MP3 preparation and decode, boolean save and reload, and invalid input handling passed. See the [developer handover](QA_DEV_HANDOVER.md).

### Environment and limits

Windows 11 x64 build 26200, Windows PowerShell 5.1.26100.7019, native CPython 3.14.11 (`os.name=nt`), local NTFS. WSL launched the Windows processes. All fixtures, dependencies and browser binaries were in an isolated Windows directory. Playwright 1.66.1 used Chromium headless shell 161.0.8219.4. FFmpeg and FFprobe 9.1, pytubefix 11.5.0. Media was generated locally. No live YouTube or MusicBrainz checks.

The primary runs used `runas /trustlevel:0x20000`. Windows reported Administrators deny-only and `IsUserAnAdmin()=0`. The account retained high integrity and its original identity. Symlink creation returned WinError 1314. Only the two skipped link tests ran again under the original administrator token and passed. An initial link-only rerun launched in the wrong directory and imported no tests. The corrected run used the extracted project root. A fresh standard user profile, Python 3.13 and broader Windows compatibility remain unverified.

### Repeat the package

### Setup

Use native Windows Python under a standard account on local NTFS. WSL and network shares exercise different file semantics. Work in a disposable copy with its own virtual environment. From a repository containing the local QA branch, export it for transfer with `git archive --format=zip --output=web01-qa.zip qa/cli-regression` and record `git rev-parse qa/cli-regression`. Extract into a fresh directory, for example `C:\QA\WEB 01`. Use a new PowerShell session there. Keep the same temporary directory across competing processes so they use the same lock.

```powershell
$env:PYTHONUTF8 = '1'
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path (Get-Location) 'qa-browsers'
$env:TEMP = (New-Item -ItemType Directory -Path 'qa-temp').FullName
$env:TMP = $env:TEMP
py -3.14 -m venv .venv-qa
$python = Join-Path (Get-Location) '.venv-qa\Scripts\python.exe'
& $python -m pip install -r requirements.txt httpx playwright
& $python -m playwright install chromium --only-shell
& $python -c "import os, platform, sys; print(os.name, platform.platform(), sys.executable, sys.version)"
& $python -m pip freeze
```

Confirm `os.name` is `nt`. Run each invocation separately. The first three tests are the native acceptance gate. Repeat contention ten times and stop on the first failure. No YouTube credentials or live downloads are needed.

```powershell
$case = 'tests.qa_web_acceptance.WebAcceptance'
& $python -m unittest "$case.test_read_only_file_and_folder_preserve_original_then_retry" -v
& $python -m unittest "$case.test_windows_open_handle_blocks_replacement_then_retry" -v
foreach ($attempt in 1..10) {
    & $python -m unittest "$case.test_competing_processes" -v
    if ($LASTEXITCODE -ne 0) { break }
}
& $python -m unittest tests.test_preset_service -v
& $python -m unittest tests.qa_web_presets -v
& $python -m unittest tests.qa_web_acceptance -v
```

### Acceptance and evidence

| Priority | Scenario | Expected evidence |
|---|---|---|
| P0 | Two processes start from the same revision | Exactly one save and one conflict per run. Final JSON matches the winner. No hangs or sharing errors. |
| P0 | Existing preset has the read-only attribute | PUT returns 403 or 503. All original files remain byte-identical. Restoring write access allows the original revision to save. Windows checks the file only. The directory mode case is POSIX-specific. |
| P0 | Reader holds the target open without delete sharing | Replacement fails cleanly with 403 or 503. Reader and disk show the original bytes. Closing the reader allows retry with the same revision and saved FPS 30. A skip leaves this gate open. |
| P0 | Serialization and replacement failures | Preset suite injects a partial write and failed rename. Expect 503, unchanged files and session, dirty draft and successful retry. Native handle coverage is separate. |
| P1 | Browser and slot behavior | Conflicts retain the draft. Later edits survive delayed Save. Check QA-40 through QA-42, both custom identities, confirmation and reload. Record symlink skips if Windows denies link creation. |

**QA-39 is accepted by the user.** In the full acceptance suite only `test_noncooperating_editor_before_publication` may fail with the documented 200 and lost external edit in the forced final interval. The suite then exits nonzero. Inspect the actual failure. A different failure, an edit lost during staging, or a cooperating writer losing data remains actionable.

Return the Windows build, account privilege level, filesystem, Python and package versions, test counts and skips, contention wins/conflicts, failure traces with WinError codes, and retry outcome. Note any residual staged files beside the target. Locks under the temporary directory can persist by design. Keep native results here, separate from Linux evidence. Close the disposable shell after testing.

Optional CLI follow-up with FFmpeg and FFprobe on PATH and local loopback allowed — run `& $python -m unittest tests.qa_cli_surface -v`. The [Linux findings](QA_DEV_HANDOVER.md) QA-43 through QA-46 are separate from WEB-01. Use the test fixtures for numeric saves to avoid overwriting real settings.

## Retest on feature/one-click-setup at `0860de3`

I repeated the original cases on 2026-12-20 using disposable NTFS copies and the same reduced-privilege Windows token. The original findings below describe `d38fe7c`. Use this section for the current branch.

### Two cases where Health still reports 5/5

| Case | Reproduction and observed result | Suggested acceptance check |
|---|---|---|
| Active download folder differs from saved default | Start with a writable saved default. Deny file and directory creation in a second folder and confirm a test write fails. Apply the second path through `POST /api/session-config` without saving. The session returned the locked path, but `GET /api/health` showed the original folder and 5/5. Saving the same setting made Health flag the failure. | Check the active destination when starting a job, or report its status separately. [Health](source/application/health_check_service.py#L76) reads saved preferences. [Job submission](source/web/api_app.py#L99) uses session options. |
| Existing settings file is read-only | Save default settings successfully, then set the read-only attribute on that JSON file alone. Health still showed 5/5. Saving again returned HTTP 400 with the file path. Restoring write access allowed saving. | Keep the directory probe. Warn separately if the current settings file cannot be updated. [The probe](source/application/health_check_service.py#L129) tests a fresh file, while [Save](source/utility/preferences.py#L128) opens an existing file for writing. |

These are gaps in what the checks cover. The directory probes themselves correctly detected denied creation.

### Original cases

| Area | Retest result |
|---|---|
| Script policy and setup | Direct scripts and activation remained blocked under Restricted. RemoteSigned rejected the internet-marked unsigned launcher. With all copied PowerShell scripts marked, the batch file launched under an inherited Restricted preference. With Python available but no `py`, Git or FFmpeg on PATH, first-run installation and saving worked. Only FFmpeg failed Health. |
| Locked root, missing Python, ZIP update | All three stopped with the expected guidance. A protected installation still requires moving to a writable folder. |
| Empty environments, paths and CLI | Both CLI help commands installed requirements from scratch and passed in `Path [demo]`. Setup handled an empty legacy environment. A working legacy Windows environment was reused on restart and CLI help succeeded with pip index access disabled. |
| Repair and profile | Repair recovered from empty environment directories and left the dummy profile untouched by default. Opting in with a locked profile warned and succeeded. Two opt-in runs on a writable profile produced one alias line. |
| Storage and jobs | Denying creation individually in `config`, `runtime/web-gui`, its `jobs` subfolder or the saved download folder flagged only the relevant check. Denying jobs returned HTTP 503 with storage guidance and left zero jobs. Restoring permissions returned Health to 5/5. No probe files remained. |
| Preset 0 | Loading the shipped preset through the API resolved to `D:\Program_Targets\RipperTarget`. No download to that drive was attempted. |

### Test environment and limits

- Windows Python 3.14.11 passed all four [native smoke tests](tests/windows_smoke.py) in 173 seconds. The extra checks above used a separate disposable copy.
- Windows Python 3.10.11 passed the Web UI restart and denied-write test in 62 seconds. On both versions the simulated WSL environment survived, saved settings and a seeded job persisted across restart, and denied settings and job writes returned HTTP 400 and 503 respectively.
- Debian under WSL passed all 151 discovered tests in an isolated archive of the commit, including the Bash and PowerShell installer suites.

Windows PowerShell 5.1 and cmd.exe ran under `runas /trustlevel:0x20000`. Administrators was deny-only and `IsUserAnAdmin()` returned 0. High integrity and the original identity remained. A fresh standard account, Explorer prompts for downloaded ZIPs, managed policy, Store aliases, automatic browser opening and live media still need separate testing.

## Original audit at `d38fe7c`

Tested 2026-12-20. The launchers, installer, requirements, presets and source in both test copies matched `d38fe7c`. Findings only. No application changes.

## What the tests covered

I ran native Windows PowerShell 5.1, cmd.exe and Python 3.14.11 on NTFS through WSL. The original account had high integrity, an enabled Administrators group, CurrentUser RemoteSigned and no execution policy from Group Policy. For the app runs I used `runas /trustlevel:0x20000`. Windows reported Administrators as deny-only and `IsUserAnAdmin()` returned 0. **The token retained high integrity and the original identity.** This approximates loss of admin rights. A separate standard account still needs testing.

I used disposable folders with spaces in their names, redirected HOME and USERPROFILE, and used a dummy PowerShell profile for alias tests. Write restrictions applied only to test folders. I launched the batch file through cmd.exe with browser opening disabled, then queried the server on loopback. I did not test Explorer prompts or live media downloads.

## Highest priority findings

| Reproduction in a disposable copy | Observed result | Where to investigate |
|---|---|---|
| Start normally. Then deny creation of files and subfolders in existing `config`, `runtime/web-gui` and the default download folder. Verify a new file fails in each. Restart and query `/api/health`. | Both runs reported all five checks passing. The second explicitly called the download folder writable. Saving default settings went from HTTP 200 to 400 after removing the disposable settings file and denying creation. A direct `JobStore.save_summary` failed with WinError 5 creating `jobs`. | [Health checks](source/application/health_check_service.py#L84) use directory creation with `exist_ok=True` and [existence checks](source/application/health_check_service.py#L134). [Job submission](source/application/download_job_service.py) saves before starting the worker. |
| Deny creation in the project root before the first Web UI launch. | The batch file paused after WinError 5 creating `.venv`. It gave no advice about moving the app to a user-writable location. | [Web launcher](start_web_ui.ps1) and [repository-relative data paths](source/utility/preferences.py). Check installation and data permissions separately. |
| Leave an empty `.venv` in the project. Run the Web UI and then the installer with `-Repair`. | Both failed because `.venv\Scripts\python.exe` was missing. The same directory layout issue applies to a WSL-only venv. | [Installer](microtools/install.ps1#L189) and all three launchers treat the directory as evidence that creation succeeded. |
| Use a fresh venv without installed requirements. Run each CLI wrapper with `--help` in a process that permits scripts. | Downloader and autotagger both exited 1 with a traceback for missing `pytubefix`. Both exited 0 after `install.ps1 -Dependencies`. | [Downloader](start_w_args.ps1) and [autotagger](start_autotagger_w_args.ps1) create a venv but leave dependency installation to the user. |

## Script policy and launch behavior

- With `powershell.exe -NoProfile -ExecutionPolicy Restricted -File <script>`, the installer, all three launchers and `Activate.ps1` each exited 1 with `UnauthorizedAccess` before their code ran.
- Adding an NTFS `Zone.Identifier` stream with `ZoneId=3` to the copied Web UI script reproduced the unsigned-script error under RemoteSigned. This simulates the mark on an extracted file. Whether a particular download and extraction method preserves the mark remains untested.
- [start_web_ui.cmd](start_web_ui.cmd) launched that marked script with an inherited Restricted process preference. Its child PowerShell sets its own process policy on every launch. With updates deliberately disabled, a fresh venv failed with a missing Uvicorn message. After dependency installation the same batch file served HTTP 200 and saved settings without elevation.
- A copy without Git metadata rejected `-Update` with “Update requires a Git checkout.” With neither `py` nor `python` on PATH the launcher paused with installation advice. These were expected failures.

## Additional Windows results

- **Default first launch passed.** In a second fresh copy I left package updates enabled, kept Python on PATH and excluded Git, the Python launcher and FFmpeg from PATH. The batch file installed dependencies, served the UI and saved settings. Health correctly flagged the missing FFmpeg executable even though the Python package was installed.
- **Optional aliases can fail the whole repair.** I pointed `$PROFILE` at a disposable file and denied creation in its parent. [Repair](microtools/install.ps1#L276) finished its dependency step, then exited 1 with `NewItemUnauthorizedAccessError`. With a writable dummy profile it exited 0, but loading the resulting profile under Restricted failed. Treat profile integration as optional and report its outcome separately.
- **Brackets in folder names break discovery.** In `Path [demo]` the Web UI attempted venv creation again and then reported no interpreter even though the file existed. [PowerShell path tests](start_web_ui.ps1) use wildcard matching. Include literal paths with brackets in launcher regression tests.
- **Custom preset 0 targets the wrong drive.** Passing the [shipped path](config/presets/custom/0__custom_preset.json) through [OSInteractions.expand_path](source/infrastructure/os_interactions.py) on C: resolved `/mnt/d/Program_Targets/RipperTarget` to `C:\mnt\d\Program_Targets\RipperTarget`. I checked resolution only. No writes were attempted there.
- **Version gap from inspection.** The Windows guide lists Python 3.9+. [preferences.py](source/utility/preferences.py#L90) evaluates `Path | None` annotations at import time without postponed evaluation. Verify the minimum supported version on a clean machine. Only 3.14.11 was exercised here.

## What to verify before promising a single approval

Use a fresh standard account with default policies. Compare a Git clone and a browser-downloaded ZIP extracted through Explorer. Double-click the launcher twice, then repeat after updating. Record the publisher, file and type of any Windows warning, whether it recurs, whether the browser opens and whether settings and job history survive a restart. Repeat with the Store Python alias but no installed interpreter, a redirected Documents folder and an organization-managed device if available.

A user-friendly goal is one per-user entry point, no elevation, no persistent policy edits and optional shell integration. A batch file cannot guarantee a single approval. [PowerShell policy precedence](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies?view=powershell-5.1) gives Group Policy priority over process settings. [SmartScreen](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation) separately evaluates downloaded files and reputation. Neither managed policy nor the Explorer warning sequence was exercised here.

The current [installer tests](tests/test_installers.py) require POSIX and use shell stubs. A native Windows regression run should cover the launchers, a broken venv, a disposable profile and denied writes before adding a packaging step.
