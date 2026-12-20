# Windows startup handoff

Branch `task/windows-one-click` starts at `d38fe7c`. Use `git log --reverse d38fe7c..HEAD` for the implementation sequence. The acceptance criteria below come from the local 2026-12-20 QA_WINDOWS.md audit. The original report and unrelated smoke-test work are outside these commits.

## Plan and acceptance criteria

1. Keep the Web UI batch entry point and process-scoped policy. Share Python and pip setup across Windows entry points. Cover missing Python, blocked installation writes, spaces and brackets, a broken or WSL environment, fresh CLI help, offline Web UI settings and optional profiles.
2. Verify actual writes for all three data locations. Surface job persistence failures before a worker starts. Resolve the shipped preset 0 on the intended drive without changing POSIX behavior.
3. Exercise native Windows and Linux paths, document the supported workflow, and record remaining manual checks. Preserve ZIP operation without Git and keep repository updates opt-in.

## Windows environment and entry points

`start_web_ui.cmd` already launches a no-profile PowerShell child with a process-only policy and pauses on failure. Keep that boundary. The three PowerShell entry points and installer now load `microtools/windows_bootstrap.ps1` from the target checkout after any repository update. A ZIP needs no Git for startup or repair.

* Prefer a working `.venv-windows`, then a working legacy Windows `.venv`. Probe Python in isolated mode for 3.10+, virtual environment identity and pip. Use `py -3` or `python` to build or repair only `.venv-windows`. No activation, deletion or overwriting of WSL's `.venv`. Bash launchers are unchanged.
* The CLI checks requirements with non-upgrading pip on each invocation. The Web UI delegates to its existing updater, so disabling updates still requires a prepared environment. The installer upgrades packages for Update and Dependencies only.
* Installation failures point to a writable user folder. Profile changes require `-Aliases`, warn on failure and leave the core install usable. Existing profile lines are retained. The installer and aliases use literal paths for bracketed directories.
