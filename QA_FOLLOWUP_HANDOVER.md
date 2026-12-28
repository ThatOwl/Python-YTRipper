# Independent QA handover for unresolved findings

Python-YTRipper · 28 December 2026

**Publication retest completed.** Read [the current verdicts](QA_DEV_HANDOVER.md) and [tested revisions](QA_SMOKE.md). QA-51 and residual QA-37 passed together on c99cc5c. Confirm the manual retention policy with the owner before rollout. QA-52 passed on aa3987b. Track QA-53 for unrelated untagged report rows. QA-44 remains deferred. QA-43, QA-38 and QA-45–46 previously passed their own checks. Verify what has landed before retesting. The baseline below is historical.

## Earlier assignment

**Keep the release on HOLD for QA-37 and QA-43.** Start by determining whether each still reproduces on the latest development target. Send the developer the two verdicts before spending time on the rest of the backlog.

Your remit is independent QA. Check current assignments and newer commits first. For an issue already owned by development, cover missing cases or verify the submitted fix. For an unassigned failure, supply a minimal reproduction and a regression test where coverage is missing. Leave application fixes, WEB-06a implementation and product decisions to development. Preserve existing assertions and keep changes to QA tests, fixtures and documentation.

## Start in a separate worktree

The last reviewed application was `task/web-download-form` at `68e8316a947284fbae826ea8fb4bb5899277dd1c`. QA snapshot `28d07e6` has the same application plus the latest browser tests. WEB-03 acceptance did **not** retest the two release blockers. All results below are prior evidence.

Read the newest entries in [QA_DEV_HANDOVER.md](QA_DEV_HANDOVER.md), [QA_SMOKE.md](QA_SMOKE.md) and [QA_WINDOWS.md](QA_WINDOWS.md). The CLI evidence is on a separate branch. From any local checkout, use the following Bash commands for the baseline.

```bash
git worktree list
git log -12 --oneline --all
git show f962261:QA_DEV_HANDOVER.md | head -16
git worktree add -b qa/unresolved-followup ../Python-YTRipper-followup-qa 28d07e6 &&
cd ../Python-YTRipper-followup-qa &&
git rev-parse HEAD &&
if [ ! -e tests/qa_cli_surface.py ]; then
    git archive f962261 tests/qa_cli_surface.py | tar -xf -
fi
```

Check that you are in the new worktree before running tests. If development supplies a newer fix SHA, use it as the worktree base instead of `28d07e6`. Bring over missing QA modules from the QA snapshot only. Keep newer tests intact. Record the application SHA and any imported tests separately. Without a fix commit, report a baseline reproduction.

Use an unprivileged account, a disposable virtual environment, FFmpeg and FFprobe on PATH, and loopback access. Install with `python -m pip install -r requirements.txt httpx playwright` and `python -m playwright install chromium --only-shell`. Use generated media, explicit metadata and isolated copies of settings, queues, history, reports and outputs. **Never try numeric saves against real profiles.** The CLI suite creates disposable copies.

## First pass

Run each command in its own process. Continue after a failing test. Discovery installs media stubs and misses the opt-in suites.

```bash
python -m unittest tests.qa_tagging_integrity.Integrity.test_in_place_copy_during_tagging -v
python -m unittest tests.qa_cli_surface.CliSurface.test_numeric_save_destination tests.qa_cli_surface.CliSurface.test_loaded_custom_save_one_preserves_source tests.qa_cli_surface.CliSurface.test_explicit_boolean_save_and_reload -v
python -m unittest tests.qa_tagging_integrity.Integrity.test_retry_rejects_ambiguous_duplicate_job_id -v
```

| Priority | Prior failure | Required evidence for closure |
|---|---|---|
| P0 · QA-37 | An in-place MP3 copy can receive another recording's tags immediately or on the next download. | Copy over the same inode immediately before and after the Mutagen write. Compare hashes and tags immediately and after repeating the original URL. The replacement must stay byte-identical and must never gain the original source identity. Check normal verified duplicates and replacement by rename as controls. |
| P0 · QA-43 | `-sc 0` saved nothing, `-sc 1` overwrote the default and `-lp 2 -sc 1` overwrote slot 2. All exited 0. | Compare every profile before and after. Only the requested slot may change. Check destination identity, extra fields, reload and explicit boolean saves. |
| P1 · QA-38 | Report retry silently dropped a conflicting row when the matching row came last. QA introduced the duplicate ID by editing the CSV. | Try both orders with one nonempty job ID and two URLs. Require nonzero exit, unchanged CSV bytes and a retained retry marker. Preserve valid repeated playlist rows without IDs. |

For a candidate fix, rerun the affected full modules separately with `python -m unittest tests.<module> -v`. Media controls are in `qa_tagging_integrity`, `qa_release_retest` and `qa_recovery`. CLI controls are in `qa_cli_surface` and `main_io_test`.

## Remaining work by area

| Area | Follow-up |
|---|---|
| CLI · QA-44–46 | Check failed explicit saves after successful info and batch operations. Nonzero exit is the proposed contract for QA-44 and needs owner confirmation. Check a single argv path containing `O'Brien Music` and recover from an unmatched interactive quote with Help and session options intact. Earlier Linux and native Windows evidence is at `f962261:QA_DEV_HANDOVER.md` and `efb0c0e:QA_WINDOWS.md`. |
| Polling · QA-47 | Development has this queued. On a fix, run `tests.qa_web_readiness.Readiness.test_older_poll_after_start_keeps_focused_job`. Release an older empty history reply after Start. The new job and keyboard focus must survive even before the next poll. |
| Inspect URL · QA-48–50 | Run `tests.qa_web_inspection` in Chromium. Check visible feedback before scrolling at 375×667, 360×740, 1280×500 and 1366×768 at 150% CSS zoom. Hold the reply and click twice. Require visible progress and one lookup. An unreachable URL with no fetched info must never show “Preview ready”. [Screenshots](docs/qa/inspection/) show why HTTP status alone misses this. Both live metadata cases previously succeeded. The user's exact URL remains unknown. |
| Older backlog | `tests.qa_workflows` covers malformed history blocking pending work (QA-11) and dead jobs still shown running after restart (QA-15). `tests.qa_smoke` covers maximum resolution, numeric FPS, exact-resolution FPS and DASH selection (QA-2–4, QA-6). Confirm CLI preference versus web maximum policy before changing expectations. |

## Boundaries and reporting

- **QA-39 is accepted only for an outside writer bypassing the lock between final validation and replacement.** Retain the failing diagnostic separately. Earlier external changes and conflicts between cooperating tabs must still be protected. This exception does not cover QA-37 or QA-43.
- QA-5, QA-17 and QA-40–42 passed prior retests. Revisit them if affected. Native Windows contention, read-only and open-handle checks already passed under a reduced token. A fresh standard-user installation, physical mobile browser and live MusicBrainz enrichment remain separate coverage gaps.
- Record setup, brief rationale, expected versus actual, SHA, OS, dependency versions, command and evidence in QA_SMOKE.md. Separate controlled, live and native Windows results. Put Windows details in QA_WINDOWS.md. Use repository-relative evidence paths.
- Update QA_DEV_HANDOVER.md with prioritized verdicts, reproduction steps and remaining risks. Flag unintended writes or silent loss immediately. Reuse existing IDs. Check all active QA branches before allocating QA-51 or later. Distinguish reproduced, verified fixed, partial, blocked, accepted and untested. End with a release recommendation and any decision the owner still needs to make.
