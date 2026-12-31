# Contributing to Python-YTRipper

## Choose a branch name

Use `<type>/<description>`. Pick the type by the purpose of the change, even
when a QA report prompted it.

| Type | Use it for | Example |
| --- | --- | --- |
| `bugfix` | Repairing existing behavior | `bugfix/download-retries` |
| `task` | Maintenance, refactoring, tooling or documentation | `task/installer-cleanup` |
| `feature` | Adding a capability | `feature/one-click-setup` |
| `qa` | Independent verification, regression tests and findings | `qa/web-tagging-and-retries` |

Use lowercase ASCII letters and digits. Separate words with a single hyphen.
`main` is the only permanent branch and the only exception to the format.

Prefer a shared branch for work across platforms. Add a middle segment only
when the work is specific to one OS, as in `bugfix/win/powershell-launcher`
or `qa/lnx/desktop-integration`. Keep platform branches short-lived too.

Check a proposed name from the repository root before creating it. The checker
accepts one or more names and exits with a nonzero status if any fail.

```sh
python scripts/check_branch_name.py bugfix/download-retries
```

## Start work and hand it over

1. For the current pre-release cycle, start development and QA from
   `origin/task/pre-release`. See the [architecture handover](PRE_RELEASE.md)
   for worktree commands and open issues. For a dependent change or a retest,
   use the exact candidate revision. Record the base branch and commit ID
   with `git rev-parse HEAD`. After release, start independent work from `main`.
2. Keep the change focused. Include regression tests for fixes when practical.
   Record what you tested and any checks you could not run.
3. For an independent QA pass, branch from the exact revision under test.
   Keep reproduction steps, expected and actual results, and release blockers
   with the tested commit ID. Use `QA_SMOKE.md` and `QA_DEV_HANDOVER.md` when
   present. Record native Windows results in `QA_WINDOWS.md`.
4. Put application fixes on a `bugfix/` branch and retest the new revision.
   Resolve release blockers before integrating the affected work into `main`.
5. After integration, check for dependent branches, open pull requests and
   commits still needed elsewhere before retiring the branch. For a prototype
   worth preserving, create an annotated `archive/<description>` tag and verify
   its remote commit ID before deleting the branch. Archive tags are historical
   snapshots and fall outside the branch naming policy.
