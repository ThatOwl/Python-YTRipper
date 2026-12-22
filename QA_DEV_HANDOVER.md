# Developer handover

## Developer retest · 2026-12-22 · task/qa-release-blockers

**Keep the release on hold pending independent verification.** The application revision to retest is `c374220415639223c64ec88e60101ddf74ce4c21`. It includes the five blocker fixes in `5673c22`. The branch starts at `task/branch-naming` commit `677579423bd8c5ab988b8d1ac48311b20e79cc2e`, which contains QA commit `9eaa596` and two documentation and tooling updates.

QA-18 through QA-28 passed the relevant developer probes. [The smoke log](QA_SMOKE.md) records the changes and measured results. Please prioritize independent checks of the five release blockers, a multi-range live transfer, the web restart with a second worker active, and retrying an unwritable CSV after restoring access. Review the item-level tagging status in Job Detail. QA-26 now treats ordinary HTTP 404 responses as terminal.

Older open findings remain QA-2 through QA-6, QA-11, QA-15 and QA-17. Interrupted download history (QA-15) is distinct from recovery of tagging for a completed download (QA-24). Keep native Windows testing separate.

## Independent QA · 2026-12-22 · `aec415c`

**Hold release.** Fix the metadata overwrite, lost downloads, uncontrolled requests, report truncation and false media completion first. The live playlist completed through both interfaces. Controlled failure cases still put data at risk. [The smoke log](QA_SMOKE.md) records the environment, commands, measurements and live limitations. This assessment supersedes earlier handovers below.

| Retested ID | Status | Decision |
|---|---|---|
| QA-1 | Partially resolved | Current packages guard URL and bytes, including edits and replacements. Reopen the legacy write path under QA-18 and false completion under QA-28. |
| QA-9 | Partially resolved | Normal web reports and job-specific filenames work. Repeated entries lose a row under QA-25. The CLI has a separate collision under QA-27. |
| QA-10 | Partially resolved | Explicit metadata writes, job isolation and prepare-only work. See QA-22 through QA-24 for interrupted processing. Successful live enrichment remains blocked by MusicBrainz HTTP 503. |
| QA-14 | Partially resolved | Original ordering and concurrent writer tests pass. Report durability and replay still fail under QA-21 and QA-22. |
| QA-16 | Verified | Job Detail matches the actual folder, including after reload and restart. Date prefixes, Unicode, sanitization and partial results passed. |
| Transfer recovery | Partially resolved | Standard 403 and empty responses follow the intended limit. See QA-19, QA-20, QA-26 and QA-28. No natural YouTube 403 occurred. |
| QA-7, QA-8, QA-12, QA-13 | Verified | Existing regression assertions still pass. |

### High priority · release blockers

Each test name below belongs to [tests.qa_recovery.Recovery](tests/qa_recovery.py) unless another suite is specified. New IDs identify newly demonstrated failures at this revision. Their original introduction was not bisected.

| ID | Reproduction and impact | Developer acceptance check |
|---|---|---|
| QA-18 | `test_legacy_package_does_not_change_replacement`. Remove the digest and identity record to represent an old pending package. Replace the MP3 and process the queue. The [worker](source/autotagging/runtime_tagging/worker.py#L344) changed Curated / Mine to Studio / Song. The CLI can launch a shared worker. | Require verified binding before automatic writes. Route unverified historical jobs to review. Preserve all bytes on mismatch or missing evidence. Keep job-specific web processing isolated. |
| QA-19 | `test_late_empty_cleanup_preserves_winner`. Pause one [cleanup](source/application/download_orchestrator.py#L240) after it sees zero bytes. A second download publishes a valid MP3. Resume cleanup and fail its transfer. The earlier success and package point to a deleted file. | Serialize cleanup and publication for each destination across processes. Test both contenders starting from the same empty path and one failing. The winner must remain decodable with its original bytes. |
| QA-20 | [tests.qa_retry_http](tests/qa_retry_http.py), case `no progress`. A positive Content-Length followed by immediate EOF produced eight empty GETs on one URL. The fixture forced GET nine to return 403. The application only then refreshed the URL. | Bound consecutive reads without data in the [transfer path](source/domain/stream_downloader.py). In pytubefix 11.4.0, `request.stream` can repeat while the byte offset stays fixed even with `max_retries=0`. Verify bounded requests, shared retry budget and continuation without relying on the fixture cutoff. |
| QA-21 | `test_mid_write_error_preserves_previous_report`. Inject a write error after [the report editor](source/autotagging/runtime_tagging/results_report.py#L93) truncates an existing CSV. The previous report becomes zero bytes. | Lock a stable path across read, merge and replace. Fully write a sibling temporary file and atomically replace only on success. Preserve the previous report on failure and rerun the process stress test. |
| QA-28 | `test_bad_aac_packet_is_not_a_completed_download`. Damage one AAC packet inside a valid M4A. Both fresh stream copy and reuse return CLI 0 and web completed, with a pending package in prepare-only mode. FFmpeg fails full decode in all four cases. [Verification](source/infrastructure/media_assembler.py#L139) checks packet counts and duration. | Reject undecodable output before reporting success or queuing tags. Preserve a damaged pre-existing file, discard failed staged media and check the cost of full validation on long recordings. |

### Medium priority · recovery and report accuracy

| ID | Reproduction and action |
|---|---|
| QA-22 | `test_report_failure_after_tag_write` and `test_explicit_report_replay_after_permissions_restored`. Make a saved CSV read-only while tagging. The [worker](source/autotagging/runtime_tagging/worker.py#L133) writes media and moves the package to done. A second move from processing raises FileNotFoundError, masking the report error. Retain the successful tag state and retry the CSV update separately. Replaying the done payload after restoring access repairs the row. |
| QA-23 | `test_worker_losing_claim_continues`. Let the web consumer claim the first pending package after standalone enumeration. The [standalone claim](source/autotagging/runtime_tagging/worker.py#L101) raises FileNotFoundError and strands the next item. Treat a lost claim as a reason to continue. Test both directions. The web consumer already tolerates this race. |
| QA-24 | [tests.qa_web_shutdown.Shutdown.test_restart_after_tag_claim](tests/qa_web_shutdown.py). Stop Uvicorn after the first claim. On restart a completed download still has one processing and one pending package. [The daemon thread](source/application/download_job_service.py#L147) exits with the server. Persist outstanding job-specific tag work, resume safely and expose unfinished tagging. This differs from QA-15, which concerns downloads left running in history. |
| QA-25 | `test_repeat_playlist_item_retains_both_results`. Repeat the same URL twice with Autotag off and saving enabled. Two detail entries collapse to one CSV row under [the fallback key](source/autotagging/runtime_tagging/results_report.py#L211). Give each occurrence a stable identifier and keep worker updates idempotent. |
| QA-27 | `test_cli_same_second_playlist_reports`. Pin the clock and run two playlists with the same title and destination but different items. [CLI naming](source/cli/cli_command.py#L420) puts both in one file. Use a unique invocation identifier and keep the path stable for associated workers. |

**QA-26 · Low · policy decision.** The loopback `404` case assumes a permanent stream 404 should fail immediately. pytubefix 11.4.0 swallows it in `Stream.download`, leaving an empty file. Three attempts cost ten extra seconds. Decide whether refreshing an expired stream URL justifies this bounded retry. Metadata-level unavailable videos and HTTP 400 already fail immediately.

**Repeated video transfer cost.** Two audio 403s caused three complete video transfers. Consider reusing an already verified video in item-local staging if the refreshed selection still matches. Preserve the shared three-attempt cap and discard staged data on failure.

**Existing open findings reproduced.** QA-2, QA-3, QA-4 and QA-6 concern stream selection. QA-5 blocks a newer valid URL after slow inspection. QA-11 stops healthy queue work on malformed history. QA-15 leaves interrupted jobs running and QA-17 omits FFprobe from health checks. See the [baseline](QA_SMOKE.md) for observed values. Native Windows findings remain in [QA_WINDOWS.md](QA_WINDOWS.md).

### Earlier handovers

## Transfer recovery · 2026-12-22 · bugfix/download-retries

HTTP 403 and empty-stream recovery are ready for independent QA. Each item gets up to three transfer attempts with five seconds between attempts. Retry an exact zero-byte target in place. The [smoke log](QA_SMOKE.md) covers cleanup, source refresh and failure reporting.

## Developer update · 2026-12-22 · bugfix/web-tagging

QA-1, QA-9, QA-10, QA-14 and QA-16 pass offline and are ready for independent retest. Commit `2990dbd` added identity checks before automatic web processing was enabled. See [the smoke log](QA_SMOKE.md) for results. For live QA, use a fresh destination first, then retry with the same queue directory. Check an older same-name file separately. With Autotag on, it should remain untouched and the item should fail if its identity cannot be verified.

QA-11, QA-15 and QA-17 remain open in the workflow suite. QA-2 through QA-6 also remain open. No Windows launcher or installer changes.

## Independent QA update · 2026-12-22 · `950e7be`

**Verified QA-7, QA-8, QA-12 and QA-13. Keep QA-1 open for existing recordings.** The original empty fragment and wrong-extension failures are fixed. The same-folder playlist retry produced six playable MP3s once the exact empty MP3 conflict was moved aside. The mixed live CSV batch correctly continued after a failed item. See [the retest log](QA_SMOKE.md) for reproduction steps.

Before enabling automatic web tagging, protect ambiguous existing files. A one-second request reused unrelated one-second and twelve-second MP3s. Both lost their prior artist and title when the worker ran. A duration upper bound helps with the longer file. Equal duration still needs source evidence or a safe fallback that leaves existing metadata alone.

**QA-17 Medium** — Health reported 5/5 without FFprobe and conversion failed at verification. Include FFprobe in the dependency checks. Reproduce both open issues with the new probes.

```bash
python -m unittest -v \
  tests.qa_workflows.WorkflowChecks.test_existing_unrelated_recording_keeps_its_tags \
  tests.qa_workflows.WorkflowChecks.test_health_flags_missing_ffprobe
```

Next web group confirmed. Chromium displayed accurate partial and completed job counts across a restart. Neither job produced a CSV (QA-9) or recorded the playlist directory (QA-16). All ten web packages stayed pending (QA-10). The worker-first report ordering test still loses tag details (QA-14). The late URL inspection race (QA-5) also reproduced.

## Developer update · 2026-12-22

On `bugfix/media-and-csv`, QA-1, QA-7, QA-8, QA-12 and QA-13 are fixed in offline tests and ready for QA retest. See [the updated smoke log](QA_SMOKE.md) for coverage and outstanding live checks. Next priorities are web playlist reporting, automatic tagging and report ordering (QA-9, QA-10, QA-14, QA-16). Windows work remains separate.

## Original handover

The branch `qa/web-gui-and-windows` collects both QA passes and the Windows audit. It starts at `0860de3` on `feature/one-click-setup`.

- **Downloader and tagging fixes** — [QA_SMOKE.md](QA_SMOKE.md) and [tests/qa_workflows.py](tests/qa_workflows.py) cover `feature/web-gui` at `d38fe7c`. The test counts below are from that revision.
- **Windows startup fixes** — see the [implementation plan](WINDOWS_IMPLEMENTATION.md) and [Windows retest](QA_WINDOWS.md) at `0860de3`. Two remaining health-check gaps involve unsaved session destinations and read-only settings files.

QA changed no application code. All findings below were open at handover. Use disposable media, configuration and queues. Two paths reproduced data loss.

## Recommended first change

**QA-1 — prevent false completion and wrong-file tagging.** Start in [download_single](source/application/download_orchestrator.py#L259) and [find_existing_file_by_stem](source/infrastructure/os_interactions.py#L210). The former computes a target path, then accepts any matching stem before stream selection and queues the matched path for tagging.

1. Reproduce both failures with the two tests below. An empty M4A satisfied an MP3 request. A video request reused a pre-tagged MP3, then the worker replaced its artist and title.
2. Distinguish finished, compatible media from fragments and unrelated files. Preserve existing files when identity is ambiguous. Verify the actual final output before reporting success or queuing tags. Account for raw mode and supported container profiles.
3. Keep valid duplicate handling and the existing prepare-tagging behavior for verified matches. Check the stream downloader's `skip_existing=True` and the assembler's temporary output handling as well.
4. Repeat the partial playlist test from the smoke log. A retry should either produce the missing playable track or report a failure. The UI, exit code, CSV and tagging queue must agree.

```bash
python -m unittest -v \
  tests.qa_smoke.DownloadFlow.test_empty_fragment_is_not_a_completed_mp3 \
  tests.qa_workflows.WorkflowChecks.test_video_request_leaves_existing_audio_alone
```

## Next changes in priority order

| IDs | Code and acceptance checks |
|---|---|
| QA-7, QA-12, QA-13 | [Local tagging](source/autotagging/standalone/local_directory.py) and [CLI](source/autotagging/standalone/app.py). Reject incompatible CSVs before any write, preserve the original bytes, reject empty audio, and return a nonzero exit on failed writes. Keep Unicode and missing-only edits working. |
| QA-8 | [Batch loader](source/infrastructure/os_interactions.py#L104). Resolve the missing `csv` import. Verify TXT/CSV parity with optional parameters, quoted fields and mixed outcomes. CSV input currently fails before the first URL. |
| QA-9, QA-10, QA-14, QA-16 | Compare the [web runner](source/application/download_job_service.py#L123) with the [CLI](source/cli/cli_command.py#L412). Verify a partial web playlist records its directory and CSV, starts tagging automatically and preserves completed tag fields regardless of report write order. |
| QA-11, QA-15 | Isolate malformed queue history so healthy pending jobs run. Reconcile interrupted web jobs on restart without marking active jobs dead. |
| QA-2 through QA-6 | Check resolution, numeric FPS parsing, exact FPS selection, DASH preference and late inspection responses. Decide whether the Web UI's “Max resolution” means a hard ceiling. The current QA test assumes it does. |

## Run and interpret tests

Use Python 3.13 with an activated disposable venv, project requirements, FFmpeg and FFprobe. For the browser probe install Playwright and its Chromium headless shell. Run commands separately from the project root because discovery installs media stubs. Run against the code being edited, not the previous temporary source copy.

```bash
python -m unittest discover -s tests -t . -p 'test*.py' -v
python -m unittest tests.main_io_test -v
python -m unittest tests.qa_smoke -v
python -m unittest tests.qa_workflows -v
python -m unittest tests.qa_browser -v
```

| Suite | Last observed baseline |
|---|---|
| Discovery | 148 passed with Bash and PowerShell 7.4.19 on Linux. Check skips if pwsh is missing. |
| CLI subprocess | 5 passed |
| Smoke | 4 passed, 5 failures |
| Workflows | 2 passed, 9 failures, 2 errors from CSV input and malformed queue history |
| Browser | 1 failure, delayed inspection invalidates a newer URL |

The last three suites intentionally expose open bugs and are outside default discovery. Preserve their assertions when fixing behavior. Add passing regression coverage to discovery where practical. The [smoke log](QA_SMOKE.md) contains exact fixtures, expectations and evidence for all 16 IDs.

**Live controls.** Five of six web playlist tracks decoded. The CLI retry claimed six successes while the failed M4A was still empty. A fresh TXT batch downloaded and decoded that track. All five web tagging packages waited for a manually started worker. MusicBrainz returned HTTP 503 on every lookup, so successful live enrichment remains unverified. Explicit-metadata and retry tests work offline.
