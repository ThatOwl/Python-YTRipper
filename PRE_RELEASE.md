# Architecture handover · 31 December 2026

**Use `origin/task/pre-release` for new development and QA. Hold release to
`main`.** The integrated code and tests were verified at
`b4f6ccb2537dad1c6be7bcaf0f1354b79e8126d4`. The branch also carries this
handover. The next architecture decision is how to surface a failed initial
CSV save without hiding a successful download or losing pending tag work.

## Start a worktree

Fetch the current base and record it. Substitute a fresh branch and directory
for your assignment. For independent acceptance, substitute the developer's
exact candidate SHA for the base and use a `qa/` name.

```bash
git fetch origin
base=$(git rev-parse --verify origin/task/pre-release)
git worktree add -b bugfix/web-history-selection ../Python-YTRipper-history "$base"
git -C ../Python-YTRipper-history rev-parse HEAD
```

Target `task/pre-release` for reviewed changes in this cycle. Avoid stacking
new work on the old candidate branches. Record the base, candidate, files
touched, tests and skips. Retest the combined commit after each integration.
The regression fixtures are already here. Older instructions for copying
fixtures into an export apply only to the historical candidates.

## What landed

The integration contains all 35 prior local branch tips from 22 worktrees.
Five independent tips covered the outstanding work. The original branches
remain intact. The five historical `archive/` tags stay outside this release.

| Input | Contribution | Merge on this branch |
| --- | --- | --- |
| `bugfix/qa-integration` · `469c6f4` | WEB-03a through `68e8316`, CLI destinations and arguments, CSV identity checks, media recovery and late saves | Starting point |
| `bugfix/report-blank-id-conflict` · `757c576` | Partial QA-53 guard and regression tests | `33aa4d2` |
| `bugfix/cli-save-warning` · `fcf376d` | QA-44 stderr warning with primary status preserved | `e504d78` |
| `qa/win/web-01-acceptance` · `efb0c0e` | CLI probes and Windows WEB-01 evidence | `6c89b2f` |
| `qa/publication-retest` · `e60ad48` | WEB-03, inspection, candidate and publication evidence | `daed53e` |
| `qa/unresolved-followup` · `21c2b38` | Follow-up integration and permission probes, latest independent verdicts | `b4f6ccb` |

The application tree matches the six developer change sets applied in order
to `68e8316` (`93ab8c1`, `39332c0`, `aa3987b`, `c99cc5c`, `757c576`, `fcf376d`).
Only the three QA logs needed conflict resolution. Their entries are ordered
newest first. Earlier verdicts refer to their named revisions.

## Assignments and acceptance

1. **QA fixes developer · P0 · QA-53.** Start `bugfix/report-conflict-before-seed`.
   In [results_report.py](source/autotagging/runtime_tagging/results_report.py),
   a new job key bypasses the existing blank-ID path check. Reject a different
   populated URL at the same path before publishing any row, even in a batch.
   The web probe still reported completed, two rows and zero retry markers.
   In [download_job_service.py](source/application/download_job_service.py),
   saving precedes recording item references and dispatching tagging. Agree
   with the architect how to expose the item and pending work on rejection.
   Require identical CSV bytes on conflict, a visible report-only error and a
   retry marker. After repair, update one row and clear the marker without
   repeating a tag write or changing audio bytes or mtime. Keep matching-source
   claims, repeated entries and worker-first updates working.
2. **Primary developer · P0 · QA-37/51.** On `task/media-recovery-guidance`,
   retain every displaced recording until manual removal. Explain disk growth
   and safe comparison before automatic rewrites in the CLI and WebGUI, including
   later opt-in. Show the actual recovery location after success or failure.
   A reused receipt creates no copy. Check recovery after queue pruning and
   late editor saves. Coordinate Job Detail changes with the report fix.
3. **Primary developer · QA-47 before WEB-06a.** In
   [app.js](source/web/assets/app.js), order list, detail and error responses.
   Hold an old list containing A, start B, focus B, then release the old
   response. B must keep focus, selection and details through two more polls.
   A later explicit choice of A wins. Coalesce slow polls. Keep browser edits
   separate from recovery guidance and the Inspect URL work (QA-48–50).
4. **Architecture developer · WEB-06a.** Start `feature/web-local-ownership`
   from the reviewed QA-47 successor. Coordinate the shell, PowerShell and
   Windows launchers with [launcher.py](source/web/launcher.py). Establish one
   owner before updates or recovery, bind loopback before claiming jobs and
   remove recovery side effects on import. Test simultaneous launches, busy
   ports, shutdown and restart. In a separate change, validate local requests
   at [the API boundary](source/web/api_app.py) and centralize the per-run
   credential in [ui.js](source/web/assets/ui.js). Stale tabs must retain
   drafts without replaying writes. Test both job submission paths and
   document local client migration.
5. **Packaging developer and independent QA.** Evaluate layout in parallel
   on `task/windows-package-layout`. Agree a stable writable data root with
   the launch owner before implementing setup. Keep source and ZIP workflows.
   Require a fresh standard-user installation, upgrade, repair, denied writes,
   rollback and uninstall with settings, media and queues preserved.

Keep the accepted QA-39 external-writer diagnostic and the superseded QA-44
exit assertion visible. Save failures warn once on stderr while the primary
operation determines status. Preserve CLI and existing preset preferences
when introducing an optional strict web resolution limit. Track live
enrichment separately. Mobile acceptance is deferred.

## Combined verification at `b4f6ccb`

The Linux runs used unprivileged WSL, Python 3.13.5 and Chromium. The Windows
runs used native Python 3.14.11 on NTFS with an administrator token. Both
used disposable source exports. Counts are methods passed / unsuccessful /
skipped. A failure in multiple subtests counts once. Suites overlap.

| Suite | Linux | Windows | Finding |
| --- | --- | --- | --- |
| Discovery | 180 / 0 / 11 | 168 / 0 / 23 | Platform-specific skips |
| `qa_candidate_media` | 9 / 0 / 1 | 10 / 0 / 0 | Existing publication protections passed |
| `qa_publication_retest` | 11 / 0 / 0 | 11 / 0 / 0 | Worker repair passed, earlier coverage misses the tagged seed |
| `qa_followup_integration` | 4 / 6 / 0 | 4 / 6 / 0 | Three report failures and three recovery guidance failures. All three save policy methods passed |
| `qa_web_readiness` | 7 / 1 / 0 | — | QA-47 focus and selection |
| `qa_web_inspection` | 3 / 3 / 1 | — | QA-48–50 visibility, duplicate lookups and false readiness. Live check skipped |
| `qa_cli_surface` | 8 / 1 / 0 | — | Superseded QA-44 exit assertion |
| `qa_web_acceptance` | 13 / 1 / 1 | — | Accepted QA-39 race |
| `qa_smoke` | 5 / 4 / 0 | — | QA-2/3/4/6, resolution policy, numeric FPS, FPS preference and DASH ordering |
| `qa_workflows` | 23 / 2 / 0 | — | QA-11 malformed queue history raised a JSON error. QA-15 interrupted job remained running |

The remaining Linux suites passed (`qa_browser`, `qa_web_jobs`, `qa_web_presets`,
`qa_web_shutdown`, `qa_candidate_cli`, `main_io_test`, `qa_followup_permissions`,
`qa_recovery`, `qa_tagging_integrity`, `qa_release_retest` and `qa_retry_http`).
Windows also passed all three `test_cli_save_warning` methods. Dashes mean
the suite was not repeated on Windows for this merge. This is source-level
evidence only. No packaged build, fresh standard-user profile or live
enrichment was tested.

After WEB-06a, plan WEB-04 around bounded job execution, durable submission
identity and restart recovery (QA-11/15). Route the stream cases to WEB-02.
The old maximum-resolution diagnostic uses a preference, so add an explicit
strict-mode test before judging the new behavior.

### Reproduction

Use disposable settings, queues, reports and generated media. Run discovery
and each focused suite in separate processes to isolate media stubs. The
browser probes require Playwright and Chromium. Run from a clean export with
the project environment active, FFmpeg and FFprobe available, and live tests
disabled. These commands exercise the highest-priority open cases.

```bash
python -m unittest discover -s tests -t . -v
python -m unittest -v tests.qa_followup_integration
python -m unittest -v tests.qa_publication_retest
python -m unittest -v tests.qa_web_readiness
python -m unittest -v tests.qa_web_inspection
```

Read [independent findings](QA_DEV_HANDOVER.md), [reproduction details](QA_SMOKE.md)
and [Windows evidence](QA_WINDOWS.md) by revision. In the original planning
checkout, consult `docs/architecture-decisions.md`, `docs/architecture-plan.md`,
`docs/development-handover.md`, `docs/web-06a.md` and `docs/windows-packaging.md`.
Those planning files are local. This handover supersedes their older base
references for new work.
