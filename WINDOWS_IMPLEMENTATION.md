# Windows startup handoff

Branch `task/windows-one-click` starts at `d38fe7c`. Use `git log --reverse d38fe7c..HEAD` for the implementation sequence. The acceptance criteria below come from the local 2026-12-20 QA_WINDOWS.md audit. The original report and unrelated smoke-test work are outside these commits.

## Plan and acceptance criteria

1. Keep the Web UI batch entry point and process-scoped policy. Share Python and pip setup across Windows entry points. Cover missing Python, blocked installation writes, spaces and brackets, a broken or WSL environment, fresh CLI help, offline Web UI settings and optional profiles.
2. Verify actual writes for all three data locations. Surface job persistence failures before a worker starts. Resolve the shipped preset 0 on the intended drive without changing POSIX behavior.
3. Exercise native Windows and Linux paths, document the supported workflow, and record remaining manual checks. Preserve ZIP operation without Git and keep repository updates opt-in.
