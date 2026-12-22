# Windows startup handoff

Branch `feature/one-click-setup` starts at `d38fe7c`. Use `git log --reverse d38fe7c..HEAD` for the implementation sequence. The acceptance criteria below come from the local 2026-12-20 QA_WINDOWS.md audit. The original report and unrelated smoke-test work are outside these commits.

## Plan and acceptance criteria

1. Keep the Web UI batch entry point and process-scoped policy. Share Python and pip setup across Windows entry points. Cover missing Python, blocked installation writes, spaces and brackets, a broken or WSL environment, fresh CLI help, offline Web UI settings and optional profiles.
2. Verify actual writes for all three data locations. Surface job persistence failures before a worker starts. Resolve the shipped preset 0 on the intended drive without changing POSIX behavior.
3. Exercise native Windows and Linux paths, document the supported workflow, and record remaining manual checks. Preserve ZIP operation without Git and keep repository updates opt-in.

## Windows environment and entry points

`start_web_ui.cmd` already launches a no-profile PowerShell child with a process-only policy and pauses on failure. Keep that boundary. The three PowerShell entry points and installer now load `microtools/windows_bootstrap.ps1` from the target checkout after any repository update. A ZIP needs no Git for startup or repair.

* Prefer a working `.venv-windows`, then a working legacy Windows `.venv`. Probe Python in isolated mode for 3.10+, virtual environment identity and pip. Use `py -3` or `python` to build or repair only `.venv-windows`. No activation, deletion or overwriting of WSL's `.venv`. Bash launchers are unchanged.
* The CLI checks requirements with non-upgrading pip on each invocation. The Web UI delegates to its existing updater, so disabling updates still requires a prepared environment. The installer upgrades packages for Update and Dependencies only.
* Installation failures point to a writable user folder. Profile changes require `-Aliases`, warn on failure and leave the core install usable. Existing profile lines are retained. The installer and aliases use literal paths for bracketed directories.

## Data access and drive resolution

`HealthCheckService` retains five items. It creates missing directories and writes a uniquely named temporary file in config, runtime/web-gui, runtime/web-gui/jobs and the expanded default download directory. The runtime result includes the jobs subfolder. Each probe uses exclusive creation, closes the file and removes it in a finally block. Python 3.10.11 on Windows timed out during the denied-write test with NamedTemporaryFile, which can retry PermissionError as a name collision. Keep the single-attempt regression test. A failure includes its location and OS error. Directory probes cannot guarantee later access to individual files or detect every permission change.

A failed initial job save already prevents worker creation. The API now returns HTTP 503 with storage guidance. The existing settings error remains HTTP 400. Event logging remains best effort. Windows maps a leading `/mnt/<letter>/` to an absolute drive path during expansion. It leaves preset JSON, native paths and POSIX behavior intact.

## Repeatable checks

* From the repository root with requirements and PowerShell Core available, run `.venv/bin/python -m unittest discover -s tests -t . -p 'test*.py'` in Linux or WSL. The installer tests use local Git remotes and POSIX stubs. Without pwsh, the PowerShell cases skip.
* In Windows with pip network access and an NTFS temp folder, run `python tests\windows_smoke.py`. This opt-in suite uses real Windows PowerShell, cmd, pip and a local HTTP server. It copies app files into disposable directories with spaces and brackets, redirects HOME and USERPROFILE, uses a dummy profile and changes ACLs only on temporary directories. The test stops its own server process tree. It disables browser launch and does no media downloads.
* The Web UI test exercises an Internet-zone script with an inherited Restricted process preference, a simulated WSL venv, disabled updates on a fresh and prepared environment, default setup, preset 0, persisted settings and a seeded JobStore record. It verifies denied file creation with an independent probe before asserting health and HTTP errors. CLI and repair tests start with empty or unpopulated environments. Setup errors cover a blocked project root, missing interpreter and Git updates outside a checkout.

## Verification on 2026-12-20

| Environment | Result |
| --- | --- |
| Debian under WSL, Python 3.13.5, Bash and pwsh | 151 tests passed, including both installer suites. The local venv lacked FastAPI, so the run used the existing test packages in /tmp/ytrip-web-test-packages via PYTHONPATH. The temporary PowerShell Core install required DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 because ICU was unavailable. |
| Windows PowerShell 5.1, cmd.exe, Python 3.14.11 | All four native smoke tests passed. No system policy or real PowerShell profile edits. |
| Windows Python 3.10.11 from a temporary NuGet extraction | Both CLI help commands passed with empty environments. Web startup, restart, preset drive and denied writes passed after the single-attempt probe fix. The restricted PATH used the python fallback without Git, py or FFmpeg. This verifies 3.10.11 in isolation on the same host. The unpinned requirements may change over time. |

The Web UI smoke test also passed under `runas /trustlevel:0x20000` on 3.14.11 with `IsUserAnAdmin() == 0`. The outer temporary harness folder initially depended on administrator or owner access. Giving the same user explicit rights to that disposable folder allowed the restricted process to start. This approximates running without administrator rights and retains the original identity. No permanent permissions were changed.

## Remaining manual acceptance

Use a fresh standard account under default policies on a clean Windows machine. Compare a Git clone and a browser ZIP extracted by Explorer. Double-click twice, then repeat after updating. Record warning type, publisher, filename and recurrence, browser opening, saved settings and history. Repeat with a Store alias but no Python, redirected Documents and an organization-managed machine when available. SmartScreen and managed script policy can still intervene. No guarantee of a single approval. Native tests used a simulated Internet mark and HTTP checks with browser opening disabled. Live downloads and media conversion were outside this startup pass.
