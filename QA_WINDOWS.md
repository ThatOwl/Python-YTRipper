# Windows startup and permissions audit

## Independent integration QA · native Windows · 29–31 December 2026

**Source checkout verified within scope. Packaged installation remains unverified.** Windows 11 build 26200, NTFS, native CPython 3.14.11 in a disposable venv launched via Windows PowerShell from WSL. Administrator token. FFmpeg and FFprobe 9.1, pytubefix 11.5.0, Mutagen 1.48.1, FastAPI 0.170.2, Uvicorn 0.58.0, httpx 0.29.0, Playwright 1.66.1 and Chromium headless shell build 1260. App archives, browser profiles, queues and output lived under a dedicated Windows temporary directory. See the [per-suite evidence and revisions](QA_SMOKE.md) and [developer handover](QA_DEV_HANDOVER.md).

- `469c6f4` passed all ten candidate media checks. An ordinary open handle blocked replacement until released. With delete sharing, an editor save through the prior handle after worker exit survived in the recovery file. The published recording, identity and report stayed unchanged. Both files decoded. Queue pruning retained the edited copy. The preset open-handle retry passed. The QA-39 external writer timing diagnostic still fails as expected.
- `757c576` passed the worker repair sequence, including an unresolved retry and byte and mtime comparisons. The tagged downloader bypass also reproduced on NTFS through the web service. `fcf376d` passed all new warning cases and legacy CLI controls except the superseded exit assertion.
- The two creation-denial tests used temporary non-inheriting `WD,AD` denials for the current SID in newly created folders. Each control write failed as intended. The destination failed with WinError 5 and job storage returned HTTP 503. Restoration, readiness, download and decode passed for each. Existing installer assertions were preserved.
- Discovery skipped 11 Bash and 11 PowerShell tests requiring POSIX stubs plus one old-handle test. Windows-specific sharing tests ran separately. Integrity, release and recovery skipped 3, 5 and 1 non-root POSIX cases respectively. Readiness skipped two POSIX mode tests and one executable symlink test. Offline inspection skipped live metadata.

To repeat in an isolated source export with the [QA fixtures](QA_SMOKE.md), a dedicated temporary user profile and the native test interpreter active, run each module separately. Only the permission fixture needs the ACL opt-in.

```powershell
$env:YTRIPPER_QA_ACL = '1'
try {
    python -m unittest -v tests.qa_followup_permissions
} finally {
    Remove-Item Env:YTRIPPER_QA_ACL
}
```

**Next Windows gate.** Exercise the packaged runtime in a fresh standard-user profile, including install, repair, update, rollback, uninstall, data preservation, open handles and real write denial. The administrator source run establishes none of those installation guarantees.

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
