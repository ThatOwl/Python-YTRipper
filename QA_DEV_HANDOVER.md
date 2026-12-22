# Developer handover · 2026-12-20

## Transfer recovery · 2026-12-22 · task/download-retries

HTTP 403 and empty-stream recovery are ready for independent QA. Each item gets up to three transfer attempts with five seconds between attempts. Retry an exact zero-byte target in place. The [smoke log](QA_SMOKE.md) covers cleanup, source refresh and failure reporting.

## Developer update · 2026-12-22 · task/qa-web-tagging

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

On `task/qa-media-and-csv`, QA-1, QA-7, QA-8, QA-12 and QA-13 are fixed in offline tests and ready for QA retest. See [the updated smoke log](QA_SMOKE.md) for coverage and outstanding live checks. Next priorities are web playlist reporting, automatic tagging and report ordering (QA-9, QA-10, QA-14, QA-16). Windows work remains separate.

## Original handover

The branch `qa/web-gui-and-windows` collects both QA passes and the Windows audit. It starts at `0860de3` on `task/windows-one-click`.

- **Downloader and tagging fixes** — [QA_SMOKE.md](QA_SMOKE.md) and [tests/qa_workflows.py](tests/qa_workflows.py) cover `feature/web-gui-v1-foundation` at `d38fe7c`. The test counts below are from that revision.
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
