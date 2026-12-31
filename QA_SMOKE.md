# Smoke test log

## Independent QA · integration and follow-up · 29–31 December 2026

**Hold release.** QA-53 loses the original row on the merge. Its candidate protects that row in the worker case but still permits a tagged downloader to append into a conflicting CSV. Accept QA-44 independently. See [developer handover](QA_DEV_HANDOVER.md) for reproduction and ownership and [Windows audit](QA_WINDOWS.md) for native limitations.

| Role | Exact commit |
|---|---|
| Integration, parent of this QA branch | `469c6f4d95374b626abd3a0cc149599ea891c475` |
| QA-53 alone | `757c576c3010ff497a2b8c416b7e6bd26764b572` |
| QA-44 alone | `fcf376d4140b94bf63bff84c1478a80ae2aea759` |
| Unchanged CLI, candidate and publication fixtures | `e60ad4874c28b1abd7cfb61564eafc03ad6ea0ce` |
| Unchanged readiness and inspection fixtures | `28d07e62a5bf82d8d8c49d3c0b69c265ff022cbe` |

Verified merge ancestry and compared a clean export against the four candidate diffs applied to `68e8316` in order. CLI destinations `93ab8c1` entered at `cf57343`, arguments `39332c0` at `cb402e6`, report identity `3cae087 → aa3987b` at `1d13089`, and media `6de884b → 1d30f38 → c99cc5c` at `469c6f4`. No additional application differences. Both newer candidates have only the integration commit as parent. Compared the tracked file contents and four release fixtures to Git blobs on both platforms. No synthetic merge of the newer candidates was tested.

### Method and findings

Disposable source archives, separate homes, settings, job histories, reports, media and queues. Generated two-second FFmpeg media, local HTTP, explicit tagging metadata, real CSV writers and worker retries. Browser tests used Playwright Chromium with local or controlled responses. No live YouTube transfer, MusicBrainz enrichment, authentication, representative library measurement or physical mobile testing.

- **QA-53.** To test identity independent of filename, substitute another URL at the exact output path with a blank job ID. On the merge the worker overwrote the row. On `757c576` the post-seed conflict preserved every CSV byte, wrote the intended ID3 title, exposed `report update failed` and retained one report-only marker naming both paths. Unresolved retry returned 1. Restoring the original seeded row then retrying returned 0, cleared the marker, left one written row and restored `done`. Both retries preserved audio bytes and nanosecond mtime. Matching-source claims passed.
- **Residual QA-53.** Move that substitution earlier, immediately before the downloader seeds its row. With a blank incoming ID the candidate rejects the batch. With a fresh incoming ID both revisions publish into the conflicting CSV. The job and real worker produce `completed`, `done`, two rows and zero markers. The original unrelated row remains. This controlled case distinguishes an improper append from the original destructive replacement. See `ReportPolicy` for direct writers and `WebReportPolicy` for actual web job dispatch with deterministic worker timing.
- **QA-44.** For info, single and batch, test invalid target, malformed JSON, directory in place of a preset and an injected disk-full serialization error. Check streams separately, read back profile bytes and decode successful outputs. On `fcf376d` all 12 cases preserved files and returned 0 with one target-specific stderr warning. Omitted, false and successful controls passed in all modes. Per-batch audio overrides stayed out of saved settings. Simultaneous primary and save failures returned the same nonzero code as the primary failure alone. The fixture injects the info failure because its offline lookup accepts arbitrary strings. The old `test_failed_or_invalid_save_exits_nonzero` still fails in three subcases by design. Its assertion predates the 29 December decision.
- **QA-37 and QA-51.** Interrupt installation, truncate or replace the installed output and save edits through an old handle after worker exit. Verified recoverable originals and retention through queue pruning. A same-session receipt hit added no copy. Three separate sessions with one transfer produced three rewrites and three retained originals. Linux retained 77,810 bytes beside 26,295 published bytes. Windows retained 76,575 beside 25,883. These are fixture measurements. No automatic cleanup is expected. The completed package pointed to the correct bytes via `write_result.recovery_path`. The job detail omitted that path. No storage reminder appeared when the browser loaded with Autotag on, when switched on later, or when the CLI queued automatic tagging. The CLI probe suppresses worker launch and checks pre-write guidance only.
- **QA-47–50.** Existing offline browser reproductions remain on the merge. A delayed history response removed the new card and focus. At 375 × 667, success feedback began at y=764 on both platforms. It was also outside the viewport at 360 × 740, 1280 × 500 and 1366 × 768 with 150% CSS zoom. Repeated Inspect issued two lookups without a pending indication. An unreachable result displayed “Preview ready”. Video and playlist success, invalidation and error retry controls passed.
- **Permissions.** Deny creation separately in the selected destination and runtime jobs folder. Passive health left the directory tree unchanged. Readiness failed only the corresponding check. A direct submission produced a failed download or HTTP 503 with no saved job respectively. After access returned, readiness passed, a fresh job completed and its MP3 decoded. Sentinels survived.

### Environment and replay

Linux ran unprivileged on Debian 13.5 under WSL2, tmpfs, CPython 3.13.5, FFmpeg and FFprobe 7.1.6, pytubefix 11.4.0, Mutagen 1.48.1, FastAPI 0.168.4, Uvicorn 0.58.0, httpx 0.29.0, Playwright 1.66.1, Chromium headless shell build 1260. Windows versions and ACL opt-in appear in [QA_WINDOWS.md](QA_WINDOWS.md).

From the repository with dependencies active and browser cache configured, use a fresh archive per revision. Set `rev` to a SHA in the table. Use the suite names below in separate processes because discovery installs media stubs. To repeat the focused candidate checks, replace the example selectors with `qa_followup_integration.SavePolicy` for QA-44 or `qa_followup_integration.ReportPolicy` and `qa_followup_integration.WebReportPolicy` for QA-53.

```bash
(
  set -eo pipefail
  rev=469c6f4
  run=$(mktemp -d)
  git archive "$rev" | tar -xf - -C "$run"
  git archive qa/unresolved-followup tests/qa_{cli_surface,candidate_cli,candidate_media,publication_retest,web_readiness,web_inspection,followup_integration,followup_permissions}.py | tar -xf - -C "$run"
  cd "$run"
  export HOME="$run/home" PROJECT_ROOT="$run" PYTHONPATH="$run/source${PYTHONPATH:+:$PYTHONPATH}"
  mkdir "$HOME"
  unset YTRIPPER_QA_LIVE
  status=0
  python -m unittest discover -s tests -t . -v || status=1
  for suite in qa_followup_integration qa_followup_permissions; do
    python -m unittest -v "tests.$suite" || status=1
  done
  exit "$status"
)
```

All counts are **passed / failed / skipped methods**. Multiple failing subtests count once per method. Discovery and standalone suites overlap. The merge's ten new integration methods include four report probes, three guidance probes and three warning checks. Only the warning-free control passed on the merge. The separate candidate runs below target their own changes. QA-39 remains a retained diagnostic. Linux discovery skipped PowerShell. Native skips are detailed in the Windows audit. Each inspection suite skipped one live metadata test.

### Application at `469c6f4`

| Suite | Linux | Windows |
|---|---:|---:|
| `discover` | 175/0/11 | 163/0/23 |
| `qa_cli_surface` | 8/1/0 | 8/1/0 |
| `qa_candidate_cli` | 4/0/0 | 4/0/0 |
| `main_io_test` | 5/0/0 | 5/0/0 |
| `qa_web_presets` | 15/0/0 | 15/0/0 |
| `qa_tagging_integrity` | 7/0/0 | 4/0/3 |
| `qa_release_retest` | 16/0/0 | 11/0/5 |
| `qa_recovery` | 24/0/0 | 23/0/1 |
| `qa_candidate_media` | 9/0/1 | 10/0/0 |
| `qa_publication_retest` | 10/1/0 | 10/1/0 |
| `qa_browser` | 13/0/0 | 13/0/0 |
| `qa_web_jobs` | 5/0/0 | 5/0/0 |
| `qa_web_shutdown` | 1/0/0 | 1/0/0 |
| `qa_web_acceptance` | 13/1/1 | 14/1/0 |
| `qa_followup_permissions` | 2/0/0 | 2/0/0 |
| `qa_followup_integration` | 1/9/0 | 1/9/0 |
| `qa_web_readiness` | 7/1/0 | 4/1/3 |
| `qa_web_inspection` | 3/3/1 | 3/3/1 |
| `test_url_inspection_service` | 6/0/0 | 6/0/0 |

### Application at `757c576`

| Suite | Linux | Windows |
|---|---:|---:|
| `qa_followup_integration.ReportPolicy` | 1/2/0 | 1/2/0 |
| `test_save_download_results` | 6/0/0 | 6/0/0 |
| `autotagging.test_tagging_worker` | 8/0/0 | 8/0/0 |
| `qa_publication_retest` | 11/0/0 | 11/0/0 |
| `qa_candidate_media` | 9/0/1 | 10/0/0 |
| `qa_tagging_integrity` | 7/0/0 | 4/0/3 |
| `qa_release_retest` | 16/0/0 | 11/0/5 |
| `qa_recovery` | 24/0/0 | 23/0/1 |
| `discover` | 177/0/11 | 165/0/23 |
| `qa_followup_integration.WebReportPolicy` | 0/1/0 | 0/1/0 |

### Application at `fcf376d`

| Suite | Linux | Windows |
|---|---:|---:|
| `qa_followup_integration.SavePolicy` | 3/0/0 | 3/0/0 |
| `test_cli_save_warning` | 3/0/0 | 3/0/0 |
| `test_cli_arguments` | 2/0/0 | 2/0/0 |
| `test_cli_destinations` | 2/0/0 | 2/0/0 |
| `test_session_config_service` | 9/0/0 | 9/0/0 |
| `test_interactive_prompt` | 8/0/0 | 8/0/0 |
| `main_io_test` | 5/0/0 | 5/0/0 |
| `test_web_api_app` | 7/0/0 | 7/0/0 |
| `test_preset_service` | 6/0/0 | 6/0/0 |
| `qa_cli_surface` | 8/1/0 | 8/1/0 |
| `qa_candidate_cli` | 4/0/0 | 4/0/0 |
| `qa_web_presets` | 15/0/0 | 15/0/0 |
| `discover` | 178/0/11 | 166/0/23 |

## Independent publication retest · 28 December 2026

[Developer verdicts and QA-53](QA_DEV_HANDOVER.md) · [Native NTFS observations](QA_WINDOWS.md) · [Supplemental probes](tests/qa_publication_retest.py)

Each revision ran at its own detached HEAD with disposable storage. Used the unmodified `tests/qa_candidate_media.py` from `226c13429630cc38b21a8ffef168cdd6648a96ef`. Verified Git blob `2588c919415175482f241f1f2f0f163d4bac2f9a` in the Linux and Windows copies. New checks live in a separate module. The QA evidence branch carries the original application baseline. Run against the exact revisions below.

| Revision | Linux discovery passes / skips | Independent result |
|---|---|---|
| `6de884bec2b0a7701007049c8a4da6afd5fa0ff2` | 163 / 11 | Parent reproduced loss after stage truncation and the late edit. |
| `1d30f38bf502e4619c0fdd558bc397f02c10bacc` | 165 / 11 | QA-51 verified. Publication boundaries 2/3, only late edit failed. Developer publication 7/7. |
| `c99cc5cf96226c7b0b6efd4a76f13f60751e4ed4` | 168 / 11 | QA-51 and QA-37 verified together. Boundaries 3/3, developer publication 10/10. |
| `3cae087700b936f77688d8108284d06170ab8c2f` | 160 / 11 | Parent reproduced both first-update conflicts. Duplicate-ID replay passed. |
| `aa3987bb9ac66a45be9e1cf754ab141dff9160a8` | 161 / 11 | QA-52 verified. First update 2/2, replay 1/1, developer report 4/4. QA-53 remains open. |

Unprivileged Debian 13 under WSL2, Python 3.13.5, FFmpeg and FFprobe 7.1.6, Mutagen 1.48.1, pytubefix 11.4.0, FastAPI 0.168.4, Uvicorn 0.58.0, httpx 0.29.0, Playwright 1.66.1, Chromium headless shell build 1260. Generated media, explicit metadata and loopback only. No live YouTube or MusicBrainz testing. Discovery skipped 11 PowerShell installer tests per run.

### Publication, interruption and recovery

- **Damaged output.** In both media candidates, truncating staging preserved the good original. [Immediately after real installation](tests/qa_publication_retest.py#L69) I separately truncated the public file and replaced it with another decodable MP3. Both failures preserved the competing bytes, kept the source record unchanged, reported failure in the queue and CSV and gave the correct recovery path. Moving the damaged or competing file aside, restoring the original to the vacant path and retrying yielded written tags and a full decode. Neither recovery copy nor competing bytes changed.
- **Abrupt termination.** Killing a child after displacement left the destination missing. Resume failed safely, manual restore and retry passed. Exit after installation or after retention but before the receipt left the original recoverable. Resume produced review without another write or a media mtime change. The latter boundary applies to `c99cc5c` only. Both media revisions passed 3/3 Linux publication checks with one Windows-only skip. Link, read-only, rename, copy, receipt failure and MP3/M4A duplicate controls passed.
- **Late saves.** On `c99cc5c`, forced edits on either side of the backup digest retained the edited bytes and failed safely. A [real save after the worker process exited](tests/qa_publication_retest.py#L116) reached the inode recorded by both the package and receipt at `write_result.recovery_path`. The external title and bytes survived close and queue pruning. The public track, receipt and written CSV stayed unchanged. Both files decoded.
- **Storage.** A verified same-session duplicate reused the recovery path. Three fresh downloader sessions against one URL and queue made one transfer and three tag rewrites. Linux retained 77,810 bytes across three originals plus a 26,295-byte published track. Originals persist beside the track as `.ytripper-*/media.original` until manual removal. Publication temporarily moves the original out of the public path. POSIX requires hard links. File identity changes and ACLs, ownership and extended attributes can differ. No power-loss guarantee was tested.

### Reporting and combined controls

QA-52 rejected a changed URL or output path with a matching nonempty job ID in either writer order. In each [repair test](tests/qa_publication_retest.py#L175), the conflict preserved the CSV and left a report-only marker. Retry exited 1 until the seed was restored, then exited 0 with one written row, no failed marker, and unchanged audio bytes and mtime. Valid worker-first and downloader-first updates, duplicate-ID rejection and legitimate untagged claims passed. A blank-ID replacement row with the same path and a different URL was lost on both revisions (QA-53). Four threads and four processes each merged 120 updates into 60 correct rows.

Each candidate passed worker 8/8, release 16/16 and recovery 24/24. Integrity passed 6/7 on each independent branch. The media branches lacked QA-38 and the report branch lacked QA-37. A disposable archive of `68e8316` with the full diffs for `93ab8c1`, `c99cc5c`, `aa3987b` and `39332c0` applied in order passed discovery 175 with 11 skips, integrity 7/7, original candidate media 9 with one Windows skip, release 16/16 and recovery 24/24. Supplemental checks were 10/11 with QA-53 outstanding. CLI was 8/9 with only deferred QA-44 failing. There is no combined commit.

### Focused reproduction

Use a disposable copy per SHA with project requirements and FFmpeg and FFprobe on PATH. The following Bash example uses the full media fix. Repeat setup for the report SHA before running report tests. Install httpx and Playwright with Chromium for the wider suites and set PLAYWRIGHT_BROWSERS_PATH before changing HOME. Run discovery in its own process to isolate its stubs.

```bash
set -eo pipefail
rev=c99cc5cf96226c7b0b6efd4a76f13f60751e4ed4
run=$(mktemp -d)
git archive "$rev" | tar -xf - -C "$run"
git archive 226c134 tests/qa_candidate_media.py | tar -xf - -C "$run"
git archive qa/publication-retest tests/qa_publication_retest.py | tar -xf - -C "$run"
cd "$run"
export HOME="$run/home" PROJECT_ROOT="$run" PYTHONPATH="$run/source"
mkdir "$HOME"
python -m unittest tests.qa_candidate_media.PublicationBoundaries tests.qa_candidate_media.Publication -v
python -m unittest tests.qa_publication_retest.Installed tests.qa_publication_retest.Retained tests.qa_publication_retest.Storage -v
```

For `1d30f38` omit Retained and Storage and expect the original late-save assertion to fail. For `aa3987b` use the following commands after setup. The last test reproduces QA-53.

```bash
python -m unittest tests.qa_candidate_media.FirstReportUpdate tests.qa_candidate_media.Replay -v
python -m unittest tests.qa_publication_retest.ReportRepair tests.qa_publication_retest.MatchingUntagged -v
python -m unittest tests.qa_publication_retest.UntaggedConflict -v
```

## Independent fix candidates · 28 December 2026

**HOLD for QA-51 and residual QA-37.** [Detailed findings](QA_DEV_HANDOVER.md) · [Native Windows](QA_WINDOWS.md). Each candidate has the single parent `68e8316a947284fbae826ea8fb4bb5899277dd1c`. Tested at detached HEAD in its own worktree. The separate evidence branch contains QA files and the baseline application. Run candidate tests against the listed SHAs.

| Candidate and tested SHA | Linux discovery passed / skipped | Independent verdict |
|---|---|---|
| QA-43 · bugfix/cli-save-destinations · `93ab8c15a3bd3afa637a40bd447e3cd74267ebbc` | 160 / 11 | Verified. Accept. |
| QA-37 · bugfix/tagging-in-place-edits · `6de884bec2b0a7701007049c8a4da6afd5fa0ff2` | 163 / 11 | Partial. Original cases pass. Block on publication risks. |
| QA-38 · bugfix/report-duplicate-ids · `3cae087700b936f77688d8108284d06170ab8c2f` | 160 / 11 | Verified for duplicate IDs. Accept with separate QA-52 follow-up. |
| QA-45–46 · bugfix/cli-argument-handling · `39332c0d161e9bf4d9fae0dab47d33942111ffc5` | 160 / 11 | Verified. Accept both. |

Debian 13 under WSL2, unprivileged CPython 3.13.5, FFmpeg and FFprobe 7.1.6, pytubefix 11.4.0, Mutagen 1.48.1, FastAPI 0.168.4, Uvicorn 0.58.0, httpx 0.29.0, Playwright 1.66.1, Chromium headless shell build 1260. Tests used isolated homes, queues, configurations, generated audio, explicit metadata and loopback. No live YouTube or MusicBrainz requests. Discovery skipped 11 PowerShell installer tests per run. CLI fixture copied unchanged from `f96226129671096ce3699cfeb661a22f491f5cc1`.

### Controlled checks

- **Baseline.** CLI 4/9, integrity 5/7. Reproduced QA-43 through QA-46, both QA-37 timings and QA-38 matching-last. Counts are methods, including failures with several subcases.
- **QA-43.** CLI 6/9. Remaining failures were QA-44–46. In 30 subprocess save/reload pairs, every digit 0–9 changed only its target from default, a different custom slot and immutable ah. File listings, identity, extra fields and reloaded directory agreed. Invalid JSON, symlink, non-ASCII zero and false preserved the profiles. All 36 legacy web POST combinations kept boolean aliases including 0 and 1. Named web presets 15/15, API 7/7, preset service 6/6 and developer destination tests 2/2 passed.
- **QA-37.** Integrity 6/7 with QA-38 outstanding. Publication tests 5/5, tagging worker 8/8, report 1/1. Queued and both timed in-place copies retained Mine and rejected reuse. Rename controls passed. Three concurrent occurrences produced one real write per MP3/M4A group and three correct report rows. Link, read-only and competing-create checks passed. Denied install restored the original. Forced child exit 73 between displacement and install left the original under .ytripper-* and the public path missing. Resume failed safely. Manual restoration followed by retry produced a decodable tagged file. Receipt failure showed review. Additional publication boundaries passed 1/3. See QA-51 and QA-37.
- **QA-38.** Integrity 6/7 with QA-37 outstanding. Tagging worker 8/8 and report 3/3. Retry rejected both conflicting orders and an identical duplicate with exit 1, unchanged CSV bytes, unchanged media bytes and mtime, and a report-only marker. After repair exit 0, one written row, no marker. Repeated untagged entries, duplicate input rejection, single-row updates and four threads then four processes each merging 120 events into 60 correct rows passed. First-update identity checks failed 0/2 on base and candidate, recorded as QA-52.
- **QA-45–46.** CLI 6/9 with only QA-43 and QA-44 outstanding. Argument tests 2/2. FFmpeg decoded the generated download under Música 東京/O'Brien Music. Both unmatched quotes produced errors, Help worked and Exit returned 0. Saved session resolution stayed 720p. The quoted drive path resolved to the expected /mnt/d mapping on WSL and kept its drive on Windows.
- **Shared controls.** Both CLI branches passed config 9/9, prompt 8/8 and main I/O 5/5. Both media branches passed release retest 16/16 and recovery 24/24.
- **Integration check only.** Applied the four complete diffs in table order to a disposable archive of the base. No combined commit. Discovery 169 passed / 11 skipped, integrity 7/7, release 16/16, recovery 24/24, CLI 8/9 with only deferred QA-44 failing. All four expanded CLI and legacy API checks passed. The expanded media module had five passes, one Windows-only skip and four failed methods covering QA-37, QA-51 and both QA-52 variants.

### Repeat from any local checkout

Use a disposable worktree per SHA, unprivileged Python with project requirements plus httpx, Playwright and Chromium, and FFmpeg and FFprobe on PATH. The example uses QA-37. For other candidates change the SHA and select only the relevant modules below. Run discovery separately because it installs media stubs.

```bash
revision=6de884bec2b0a7701007049c8a4da6afd5fa0ff2
run=$(mktemp -d)
git worktree add --detach "$run/app" "$revision" &&
git archive qa/candidate-verification tests/qa_cli_surface.py tests/qa_candidate_cli.py tests/qa_candidate_media.py | tar -xf - -C "$run/app" &&
cd "$run/app" || exit 1
export PROJECT_ROOT="$PWD" PYTHONPATH="$PWD/source" HOME="$run/home"
mkdir "$HOME"
python -m unittest tests.qa_candidate_media.Publication -v
python -m unittest tests.qa_candidate_media.PublicationBoundaries -v
python -m unittest tests.qa_tagging_integrity -v
python -m unittest tests.qa_release_retest -v
python -m unittest tests.qa_recovery -v
python -m unittest discover -s tests -t .
```

Save the Playwright browser cache location in PLAYWRIGHT_BROWSERS_PATH before changing HOME. For QA-38 substitute `tests.qa_candidate_media.Replay` and `tests.qa_candidate_media.FirstReportUpdate` for the two publication classes. On each CLI branch run `python -m unittest tests.qa_cli_surface -v` and the relevant methods below in fresh processes.

```bash
# QA-43
python -m unittest tests.qa_candidate_cli.Commands.test_numeric_matrix tests.qa_candidate_cli.Commands.test_unsafe_slots tests.qa_candidate_cli.LegacyAPI -v
# QA-45 and QA-46
python -m unittest tests.qa_candidate_cli.Commands.test_argv_and_prompt -v
```

## Inspect URL · real browser smoke · 2026-12-26

**Reproduced missing visible feedback.** Tested `qa/web-03-acceptance` at `3e7e328f34acd7120614386f9fe151c9fcc5240c` with unchanged application code from `68e8316`. [QA-48 through QA-50](QA_DEV_HANDOVER.md) reproduced in Linux and native Windows Chromium. The exact user link and viewport were unknown.

The [new suite](tests/qa_web_inspection.py) runs Playwright against real Uvicorn, page assets, URL validation, inspection services and controls. The default tests substitute external reachability and metadata, delay a real response, and inject one HTTP 503. They check the raw response against what was rendered, keyboard and touch input, result bounds, repeated clicks and recovery. Each test uses disposable storage. Run each command separately from discovery with the project dependencies, httpx, Playwright and its Chromium headless shell installed.

```sh
python -m unittest tests.test_url_inspection_service -v
python -m unittest tests.qa_browser -v
python -m unittest tests.qa_web_inspection -v
YTRIPPER_QA_LIVE=1 python -m unittest tests.qa_web_inspection.Inspection.test_live_video_and_playlist -v
```

Debian 13.5 x86_64, Python 3.13.5, FastAPI 0.168.4, Starlette 1.11.2, Uvicorn 0.58.0, httpx 0.29.0, pytubefix 11.4.0, Playwright 1.66.1, Chromium 161.0.8219.4. [Native Windows](QA_WINDOWS.md) used the same QA module. Both platforms used separate temporary environments for test dependencies.

| Check | Result |
|---|---|
| Existing service and Chromium regressions | Linux 6/6 and 13/13 passed. Their assertions did not catch the three findings. |
| New offline tests | On each platform 3 methods passed, 3 failed and the live method skipped. Seven failed assertions include four viewport cases, two pending-state checks and one unreachable case. Linux took 22.09 s and Windows took 20.38 s. |
| Successful workflow | Enter activated inspection. Switching from video to a playlist cleared old details, rendered six entries and preserved the selected output. Invalid input disabled Inspect and Start. |
| Failure and retry | A metadata exception and an HTTP 503 each displayed a problem. Both could be retried without edits. An unreachable response without an error string incorrectly claimed success. |
| Live, explicitly enabled | [Video](https://youtu.be/aqz-KE-bpKQ) and [six-item playlist](https://www.youtube.com/playlist?list=PLK-wX9rC-lPPgFaXPQuyVX-WfW8EWHA_3) both returned titles and item counts and rendered the expected preview. Linux times were 1.59 s and 6.74 s. These are individual samples. No jobs, credentials or media downloads were involved. |

### QA-48 · first feedback after clicking Inspect

Linux CSS pixel bounds before any scrolling to the result. The acceptance check looks for an in-view banner, title summary or state badge. DOM visibility alone passes for elements outside the viewport. Widths below 500 used mobile touch emulation. CSS zoom does not test physical devices or browser toolbar zoom.

| Viewport | Zoom | Banner top–bottom | Summary top | Result |
|---|---:|---:|---:|---|
| 1366 × 768 | 100% | 533–553 | 819 | Title banner visible |
| 390 × 844 | 100% | 764–784 | 1091 | Title banner visible |
| 375 × 667 | 100% | 764–784 | 1091 | All result indicators below viewport |
| 360 × 740 | 100% | 764–784 | 1122 | All below |
| 1280 × 500 | 100% | 533–553 | 819 | All below |
| 1366 × 768 | 150% | 913–943 | 1340 | All below |

Compare [completed](docs/qa/inspection/mobile-complete.png) and [after scrolling](docs/qa/inspection/mobile-after-scroll.png) at 375 × 667. The controlled server returned a valid preview before the first screenshot. The [unreachable example](docs/qa/inspection/unreachable.png) is a separate failure.

## Independent QA · WEB-03a · 2026-12-26

**QA-17 and QA-40 through QA-42 passed.** The only newly logged issue is [QA-47](QA_DEV_HANDOVER.md), an out-of-order job history response that disrupts focus. It predates the form change. QA-39 remains accepted. [Native Windows](QA_WINDOWS.md) was tested separately.

Branched `qa/web-03-acceptance` directly from `task/web-download-form` at `68e8316a947284fbae826ea8fb4bb5899277dd1c`. Used archived source, disposable settings, jobs, queues, output paths and temporary homes. Debian 13.5 x86_64 under WSL2, non-root, Python 3.13.5, FastAPI 0.168.4, Starlette 1.11.2, Pydantic 2.14.4, Uvicorn 0.58.0, httpx 0.29.0, Playwright 1.66.1, Chromium headless shell 161.0.8219.4, pytubefix 11.4.0, FFmpeg and FFprobe 7.1.6. Starlette issued its httpx deprecation warning. The checks used loopback Uvicorn, TestClient, controlled responses and local fixtures. No live YouTube or MusicBrainz testing.

### Linux runs

Each row ran as a fresh process with `python -m unittest` followed by the arguments below. Counts overlap. Discovery installs media stubs.

| Arguments | Result |
|---|---|
| `tests.test_web_api_app tests.test_session_config_service tests.test_download_job_service -v` | 18 passed |
| `discover -s tests -t .` | 158 passed, 11 PowerShell skips, 169 total |
| `tests.qa_browser -v` | 13 passed |
| `tests.qa_web_jobs -v` | 5 passed |
| `tests.qa_web_presets -v` | 15 passed |
| `tests.qa_web_shutdown -v` | 1 passed |
| `tests.test_health_check_service tests.test_web_launcher -v` | 12 passed. Separate module runs also passed 8 and 4 respectively. |
| `tests.qa_workflows.WorkflowChecks.test_health_flags_missing_ffprobe -v` | 1 passed |
| `tests.test_preset_service -v` | 6 passed |
| `tests.qa_web_acceptance -v` | 13 passed, 1 native Windows skip, 1 accepted QA-39 failure |
| `tests.qa_web_readiness -v` | 7 passed, 1 failure under QA-47 |

### Initial control bounds

Bottom edges in CSS pixels from the top of the document after local URL validation, before any scrolling. [Real server checks](tests/qa_web_readiness.py#L75) used a fresh Chromium context per viewport and mobile emulation on the narrower two. Light and dark results matched. The destination length and font wrapping can change the last edge.

| Viewport | URL | Output | Destination | Start |
|---|---:|---:|---:|---:|
| 1366 × 768 | 238 | 353 | 353 | 445 |
| 390 × 844 | 246 | 361 | 448 | 580 |
| 320 × 640 | 279 | 394 | 481 | 613 |

All four controls were enabled and fully visible. Tab advanced through them in that order. Theme choice persisted on navigation. A long Unicode path produced no page-level horizontal overflow at 100%, 150% or 200% CSS zoom. Physical phones, browser toolbar zoom and on-screen keyboards remain outside this emulation. The original browser test with its shorter destination measured Start at 540 on 390 × 844.

### Independent checks and rationale

| Scenario | Expected behavior and actual evidence |
|---|---|
| Cold startup and reload | **Pass.** [Remove each asset](tests/qa_web_readiness.py#L35) from a disposable copy to test actual server errors. CSS, app, draft, presets and UI modules each gave 404, a visible alert and disabled Start. Cache-disabled reload after restoration fetched all five with 200 and restored Start. The launcher marker, MIME types and route restrictions passed. |
| QA-17 and recovery | **Pass.** [Limit PATH](tests/qa_web_readiness.py#L114) to one real executable at a time. Passive diagnostics and explicit readiness named the missing executable. Python dependencies remained healthy. A failed check disabled Start. Restoring the binary, retrying and refreshing cleared the failure. |
| Saved versus active permissions | **Pass.** [Real directory permissions](tests/qa_web_readiness.py#L141) denied a control write. The saved warning allowed a healthy alternate through to the recorded runner. Reversing the paths allowed passive health but blocked Start after explicit checking. Restoring permission and retrying succeeded without editing the path. Preset bytes and checked folders stayed clean. |
| Permission lost after checking | **Pass.** [Revoke access after success](tests/qa_web_readiness.py#L281) to verify execution still handles the failure. With remote lookup substituted, the normal job failed during staging, displayed permission denied and left no output or tagging package. A fresh check failed. |
| Delayed readiness and retry | **Pass.** [Held failure](tests/qa_web_readiness.py#L196) from a real invalid destination could not replace a later success after a path and WebM edit. The original browser suite also covered A → B → A, delayed success, delayed 503, current failure and retry. |
| Polling | **Partial.** History and health polling preserved a long path, caret selection and focus without creating the draft, saved or runtime directories. Ordinary card and accepted-options focus passed. QA-47 reproduced when the earlier empty history arrived after the new job. |
| Preset and tab safety | **Pass except accepted QA-39.** Later Save results edits, Autotag-only changes, failed Save, two competing tabs, both slot identities, damaged format confirmation and cancellation passed. An edit during staging returned 409. The forced external rename after the final check still returned 200. |

## Native Windows follow-up · 2026-12-25

On `f962261`, the Windows read-only and open-handle cases returned 403 then 200 on retry, and 10/10 contention runs passed. QA-40 through QA-42 passed. QA-39 reproduced within the accepted interval. Two symlink skips passed separately with the original administrator token. The CLI baseline passed 5/5. The exploratory suite passed 4/9 methods and reproduced QA-43 through QA-46. [Native results, account limitations and repeat steps](QA_WINDOWS.md) and [test evidence](docs/qa/native-windows-f962261.txt) are separate from the Linux records below.

## CLI regression and controlled end-to-end checks · 2026-12-25

**Decision.** The project owner accepted the documented QA-39 external-editor interval. Its deterministic reproduction remains visible and can make the acceptance command exit nonzero. The waiver covers only an external writer bypassing the lock after the final check. No change to required conflict handling for participating clients or edits during staging. See the [developer handover](QA_DEV_HANDOVER.md) and [native Windows checklist](QA_WINDOWS.md).

**Scope.** Tested `846af2c4c8d996dc862c7688c4b4fb80c4056913` on a temporary worktree branched as `qa/cli-regression`. Application files match `d2b625d841c5c0dcc4fcc170cf019525dc2ea5dd`. Ran isolated archives with temporary home, settings, media, results and queues. Debian 13.5 x86_64, non-root, Python 3.13.5, pytubefix 11.4.0, FFmpeg and FFprobe 7.1.6. Browser dependencies match the WEB-01 retest below. Requests stayed local. No live YouTube, MusicBrainz or native Windows results in this run.

Run each row separately with `python -m unittest tests.MODULE -v`. The table counts methods. Subtest failures are listed separately to explain unittest totals.

| Module | Passed / run | Evidence |
|---|---|---|
| main_io_test | 5 / 5 | Basic entry, help, interactive exit and invalid flag |
| qa_cli_surface | 4 / 9 | Five failing methods with eight failing assertions across QA-43 through QA-46. Details below. |
| qa_smoke | 5 / 9 | QA-2, QA-3, QA-4 and QA-6 reproduced for resolution, FPS and DASH selection |
| qa_workflows | 22 / 25 | QA-11 malformed queue history raised an error. QA-15 interrupted history and QA-17 missing FFprobe failed assertions. |
| qa_recovery | 24 / 24 | Recovery and safety checks passed |
| qa_release_retest | 16 / 16 | Retry, report, duplicate and interruption checks passed |
| qa_retry_http | 1 / 1 | All 15 loopback scenarios passed in 108.45 seconds |
| qa_tagging_integrity | 5 / 7 | QA-37 failed at both copy timings. QA-38 failed with the matching row last. Browser passed on rerun with the Chromium path configured. |
| test_preset_service | 6 / 6 | Storage and normalization passed |
| qa_web_presets | 15 / 15 | Including partial write, replacement failure and retry |
| qa_web_acceptance | 13 / 15 | QA-39 accepted, one native handle skip. Standalone process contention and read-only probes also passed on Linux. |

### Exploratory CLI cases

[The new suite](tests/qa_cli_surface.py) launches a subprocess in a fresh source copy per method. A fixture supplies video metadata and suppresses thumbnails. Real CLI parsing, local HTTP stream reads, FFmpeg processing, report and queue writes exercise the path from arguments to files.

| Scenario and expectation | Observed |
|---|---|
| Split-stream video should merge both tracks without generating a standalone report. | **Pass.** Full MP4 decode and FFprobe found one audio and one video track. Only the MP4 was present. |
| CSV with a UTF-8 BOM, quoted comma and local parameters should produce two prepared MP3s without saving batch parameters. | **Pass.** Both files in a Unicode directory decoded. The zero-byte MP3 recovered, the unrelated empty M4A survived, two pending packages remained and one report contained two matching URLs and paths. No staging directory remained. |
| Explicit false should preserve defaults and true should persist changes. Invalid inputs should fail cleanly. | **Pass.** A new CLI process loaded 720p and the extra setting survived. Missing file, URL plus file, unknown preset and invalid flag returned nonzero without tracebacks. |
| Numeric Save should update only the requested custom slot. | **QA-43 High.** Slot 2 control passed. Slot 0 made no change. Slot 1 updated the default or the loaded slot 2 instead. |
| Explicit Save errors should be visible to automation. | **QA-44 Medium.** Invalid ID, directory at the target and malformed JSON each logged an error but returned 0 alongside successful info output. Damaged bytes survived. |
| A literal apostrophe should survive argv parsing. | **QA-45 Medium.** A single output path argument containing `O'Brien Music` failed with exit 2. |
| A bad interactive line should allow recovery. | **QA-46 Medium.** An unmatched quote caused a traceback and ended loop mode before Help or Exit. |

**Comparison.** Ran the same nine methods in an isolated archive of pre-WEB-01 `8cfc60a8fa5e587fadc3fb92be3a708273da4c76`. Numeric misrouting, silent failure status on invalid and blocked targets, apostrophe parsing and loop termination all predate WEB-01. The older writer additionally replaced malformed bytes and lost existing identity or unrelated fields. These controls now pass on the tested revision.

**Transfer behavior.** The 15 controlled cases included exhausted 403s, disconnects, timeouts, stalls, partial payloads, 5xx recovery and permanent 400/404. Ordinary retry starts were 5.001–5.007 seconds apart. A timeout plus retry took 10.006 seconds. Two audio failures after video success fetched the video three times within the shared budget. This is still a bandwidth cost.

## Independent QA · WEB-01 retest · 2026-12-25

**QA-40 through QA-42 verified on Linux. QA-39 remains reproducible.** Tested `bugfix/web-preset-edits` at `d2b625d841c5c0dcc4fcc170cf019525dc2ea5dd` from an isolated archive. The QA additions on `qa/web-01-retest` leave the application and all existing assertions unchanged. See [developer priorities](QA_DEV_HANDOVER.md).

Debian 13.5 Linux x86_64, non-root, Python 3.13.5, FastAPI 0.168.4, Starlette 1.11.2, Pydantic 2.14.4, Uvicorn 0.58.0, httpx 0.29.0, Playwright 1.66.1, Chromium headless shell 161.0.8219.4, pytubefix 11.4.0, FFmpeg and FFprobe 7.1.6. Starlette warned that TestClient support for httpx is deprecated.

Used a temporary home, preset files, settings, job records, queue and output directories. Real Chromium tabs connected to loopback Uvicorn for acceptance. Other tests used TestClient and controlled responses. A recording runner captured Start options. Shutdown testing used generated media. No live YouTube transfers or native Windows tests were performed.

### Requested baseline on the unmodified revision

Each command ran in a separate Python process. Discovery loads media stubs and overlaps focused tests.

| Command | Result |
|---|---|
| `python -m unittest tests.qa_web_acceptance -v` | 9 passed, QA-39 failed, 1 native Windows skip |
| `python -m unittest tests.qa_web_presets -v` | 15 passed |
| `python -m unittest tests.test_preset_service -v` | 6 passed |
| `python -m unittest tests.qa_browser -v` | 8 passed, including superseded inspection and preset reads |
| `python -m unittest tests.qa_web_jobs -v` | 3 passed |
| `python -m unittest tests.qa_web_shutdown -v` | 1 passed |
| `python -m unittest discover -s tests -t .` | 156 passed, 11 PowerShell skips, 167 total |

Rerunning [acceptance](tests/qa_web_acceptance.py) with the four added methods yielded **13 passed, 1 failed, 1 skipped**. All four passed again in each of two separate repeat runs.

### Evidence and expected behavior

| Scenario | Why and expected result | Observed |
|---|---|---|
| QA-39 · two writers | Keep the external bytes and signal 409 for overlapping changes. | **Open.** Forcing an independent replacement after the last check and immediately before rename gave 200 and lost the external bytes in both acceptance runs. During staging, 409 preserved the file and dirty draft for Save As. Cooperating processes produced one winner and one conflict. |
| QA-40 · delayed success | Start must use the latest edits even if a submitted Autotag choice implied Save results. | **Pass.** Held a real successful PUT. Turned off Autotag, toggled Save results on then off, changed directory and chose WebM. A stale second tab conflicted. Jobs started before and after releasing the reply had distinct IDs and identical latest options in the response, job store and runner. The saved file retained the submitted choices until the follow-up Save used the new revision. |
| QA-40 · controls and failure | Normalize untouched fields without losing later choices or advancing the revision on failure. | **Pass.** Untouched and directory-only cases normalized Save results. An Autotag-only edit preserved the later unchecked pair. Injected replacement failure returned 503, kept the draft dirty and left the file unchanged. Retry used the original revision and succeeded. |
| QA-41 · 18 round trips | Repair invalid identities from the destination and preserve valid identities. | **Pass.** Each of slots 0 and 1 rejected unconfirmed repair of null, empty string, spaces, 0, 1 and 2.5 with 422 and unchanged bytes. Confirmed repair persisted the slot ID. Strings `"0"`, `"default"` and `"Studio Å 東京"` survived. All round trips preserved unrelated data. |
| QA-42 · unsupported formats | Warn before replacement, keep edits on cancellation and persist only after confirmation. | **Pass.** API coverage included `flac`, `.` and whitespace, distinct from supported formats with conflicting modes. Chromium warned on `.FLAC` and required an output choice. Cancel retained the original bytes and M4A draft. Confirm sent `confirm_replace=true`. Reload showed M4A without warnings and retained the name and note. |
| Symbolic link | Maintain legacy read compatibility while protecting the target. | **Pass.** Legacy web load and the CLI preferences reader followed the link. Named GET and PUT returned 503. Legacy web save returned 400 and the preferences writer returned false. Link and target bytes survived. |
| Access and retry | Preserve all original bytes through permission, serialization or replacement errors. | **Pass on Linux.** File mode 0400 and parent mode 0500 blocked saves. Restoring access permitted retry. Injected serialization and replacement errors also recovered. **Windows pending** for native contention, read-only attributes, open handles and replacement retry. The native handle test skipped on Linux. |

## Independent QA · WEB-01 combined · 2026-12-23

**Hold unconditional acceptance.** All seven requested suites passed. Additional tests reproduced one documented limit for external editors and three cases involving later edits or damaged settings. [The developer handover](QA_DEV_HANDOVER.md) records QA-39 through QA-42 with proposed acceptance checks. QA-5 is verified fixed on this revision.

Tested `bugfix/web-preset-saves` at `59f9943482e757908a458acb5057150393f303ef`, including `e27aa00` and `d9d7d90`. QA branch `qa/web-01-acceptance` starts directly at that revision. Used an isolated archive and temporary HOME, preset files, settings, job history, events, queue and output directories. Real Chromium tabs used a local Uvicorn server and a recording runner that captured submitted options without YouTube traffic. Separate controlled browser checks delayed responses. The restart suite used generated media. This pass covers submission and preset persistence. Live transfers and earlier media findings are outside this pass.

**Environment.** Debian 13.5 Linux x86_64, non-root account, Python 3.13.5, FastAPI 0.168.4, Starlette 1.11.2, Pydantic 2.14.4, Uvicorn 0.58.0, httpx 0.29.0, Playwright 1.66.1, Chromium headless shell 161.0.8219.4, pytubefix 11.4.0, FFmpeg and FFprobe 7.1.6. Starlette issued a TestClient deprecation warning about httpx. The HTTP tests completed.

### Results and reproduction

Run each command as a separate process with the project environment, Playwright Chromium and HTTP test dependencies. Discovery installs media stubs. Counts overlap across focused runs and discovery.

```bash
python -m unittest tests.test_web_api_app tests.test_session_config_service tests.test_download_job_service -v
python -m unittest discover -s tests -t .
python -m unittest tests.qa_browser -v
python -m unittest tests.qa_web_shutdown -v
python -m unittest tests.qa_web_jobs -v
python -m unittest tests.qa_web_presets -v
python -m unittest tests.test_preset_service -v
python -m unittest tests.qa_web_acceptance -v
```

| Suite | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Focused API, session and job services | 18 | 0 | 0 |
| Discovery | 155 | 0 | 11 PowerShell |
| Browser | 8 | 0 | 0 |
| Web shutdown | 1 | 0 | 0 |
| Web jobs | 3 | 0 | 0 |
| Web presets | 8 | 0 | 0 |
| Preset service | 5 | 0 | 0 |
| [Supplemental WEB-01 acceptance](tests/qa_web_acceptance.py) | 5 | 5 | 1 native Windows |

### Acceptance evidence

| Priority and scenario | Expected behavior | Independent observation |
|---|---|---|
| P0 · A and B edit slot 0 | One save wins, the other draft survives | **Pass.** Browser tests covered both winner orders. The loser received 409, retained directory and output, could start a job and save a copy to slot 1. Two spawned processes using the same revision also produced one saved document and one conflict. |
| P0 · B loads, saves and applies while A edits | A's Start and Save remain independent | **Pass.** A's request, accepted snapshot, stored detail and gated runner agreed after normalization. A's later edits and Save left B's file and applied options intact. The local server run also combined conflict, Start and Save As using distinct Unicode paths and WebM versus MP3. |
| P0 · serialization or replacement failure | Preserve original bytes, session and draft, then allow retry | **Pass on Linux.** Injected partial JSON then disk error, and failed replacement. Both gave 503 with visible error and dirty settings. Retrying succeeded. A real 0400 file and 0500 parent each prevented publication. Restoring access allowed the same revision to save. |
| P0 · external edits | Return 409 and keep the external bytes | **Partial, QA-39.** Whitespace change, deletion, recreation and an editor replacing the file during serialization were detected. Chromium kept the draft after canceling reload and saved it elsewhere. Forcing the editor's rename after the last content check but before the application's rename returned 200 and lost the external bytes. This is the documented noncooperating-writer interval. |
| P1 · custom 0 and 1 | Correct destination, identity and unrelated keys | **Pass for valid and empty slots.** Slot 0 retained slot_zero and its extra list. Empty slot 1 acquired identity 1. Unrelated files stayed byte-identical. Repairing a null identity in slot 1 instead stored default (QA-41). |
| P1 · empty, malformed and immutable | Warn and require confirmation where appropriate | **Partial, QA-42.** Empty slots showed defaults. Broken JSON warned and allowed cancellation. Audio High required a writable target. Confirmed Save As kept separate audio and video qualities. An unsupported format string required an output choice but triggered neither an invalid-field warning nor replacement confirmation. |
| P1 · delayed save and superseded load | Preserve later edits and newest selection | **Partial, QA-40.** Later directory edits survived. Late successful and failed preset reads did not redirect Save. A held Save reply re-enabled Save results despite a later explicit uncheck. The next accepted job also had Save results enabled. |
| P1 · QA-5 and A → B → A | Current inspection controls preview and Start | **Pass.** Superseded local and remote successes and errors left the latest URL, title and enabled Start intact. |

Other passing controls include no dispatch on invalid requests, no fallback to legacy submission on older servers, single submission while pending, preservation of accepted job ID on history failure and automatic tagging recovery after restart.

**Native Windows pending.** No Windows host was available. The added suite includes cross-process revision contention, a read-only preset and a Windows-only open-handle replacement test. Run these with `tests.qa_web_presets` on native Windows. Linux locking and permission results do not establish Windows behavior.

## Independent QA · 2026-12-23 · tagging integrity

**QA-29 through QA-36 verified for their original scenarios. Recommend HOLD for QA-37.** Two additional controlled probes found a concurrent in-place media overwrite and loss of a conflicting CSV row. [The developer handover](QA_DEV_HANDOVER.md) includes reproductions and acceptance checks for QA-37 and QA-38.

QA branch `qa/media-and-report-safety` starts at `task/tagging-integrity` commit `a89fdd009ef5cbbec3b15143e57c3bd6d255c3cd`. Application revision `89d387185c182186d7c1df3234b35be5be362ffc` includes `cc06dc4`. Only documentation changed between that application revision and the tested tip. Tests ran against an archive with a disposable HOME, runtime, queues, settings, media and download roots. Original assertions and application files are unchanged.

**Environment.** Debian 13.5 Linux x86_64, Python 3.13.5, FFmpeg and FFprobe 7.1.6-0+deb13u1, pytubefix 11.4.0, pytube 16.2.1, ffmpeg-python 0.2.0, Mutagen 1.48.1, musicbrainzngs 0.7.1, requests 2.34.2, urllib3 2.8.1, FastAPI 0.168.4, Starlette 1.11.2, Uvicorn 0.58.0, Pydantic 2.14.4, httpx 0.29.0, Playwright 1.66.1, Chromium headless shell 161.0.8219.4. No native Windows run. PowerShell was unavailable.

### Results and reproduction

Run each command in its own Python process because discovery installs media stubs. The permission probes require a non-root POSIX account. The browser and network probes require Chromium and loopback access.

```bash
python -m unittest discover -s tests -t . -p 'test*.py' -v
python -m unittest tests.main_io_test -v
python -m unittest tests.qa_smoke -v
python -m unittest tests.qa_workflows -v
python -m unittest tests.qa_browser -v
python -m unittest tests.qa_recovery -v
python -m unittest tests.qa_retry_http -v
python -m unittest tests.qa_release_retest -v
python -m unittest tests.qa_web_shutdown -v
python -m unittest tests.qa_tagging_integrity -v
```

| Suite | Independent result | Interpretation |
|---|---|---|
| Discovery and CLI | 148 passed and 11 PowerShell skips out of 159. CLI 5/5. | Matched developer baseline. |
| Smoke, workflows, browser | 5/9, 22/25 and 0/1 | QA-2, QA-3, QA-4 and QA-6 reproduced in stream selection. QA-11 malformed history, QA-15 interrupted downloads, QA-17 absent FFprobe and QA-5 delayed inspection remain open. |
| Recovery and expanded release retest | 24/24 and 16/16 | All previous integrity and recovery reproductions passed. |
| Controlled HTTP | 15/15 subcases in 109.189 s | Real loopback requests and waits. A persistent 403 stopped after three attempts. A stalled body triggered refresh after one GET. A 404 failed immediately. Audio retries can still retransfer video. |
| Uvicorn restart | 1/1 | One processing and one pending became two done automatically. The separate active-claim restart also passed in the release suite. |
| [Additional integrity checks](tests/qa_tagging_integrity.py) | 5/7 methods passed | Three assertions failed across two methods. Both copy timings failed under QA-37. A conflicting duplicate report ID failed under QA-38. |

### Controlled evidence

| ID | Setup, expectation and observed result |
|---|---|
| QA-29 | Replace the MP3 by rename before and after the writer call to test file identity. Both replacements retained the curated tags and original bytes. Neither was accepted on retry. |
| QA-30 | Replace the report with a catalogue or a valid results CSV from another job. Both survived byte-for-byte. Keeping the same job ID but changing either the URL or output path also blocked replay, returned 1 and left the marker available. |
| QA-31 | Retry a still-read-only CSV and a mixed session with one missing row. Both returned 1. The mixed retry updated only the valid job and retained the other marker. Restoring access to an intact CSV allowed replay with unchanged media. |
| QA-32 | Age a completed package eight days. Retention protected it with the report marker in failed, pending and processing. Replay repaired the CSV, preserved media and allowed the next retention pass to prune the expired package. |
| QA-33 | Drive a real local Uvicorn instance in Chromium. A digestless package showed skipped and the missing-digest reason. Interrupted work showed review and “Manual review required”. A successful edit showed done and “Tags written”. All three remained visible after reload. |
| QA-34 | Submit the same item three times through the web service. Process the three packages concurrently, once with MP3 and again with M4A. Each format produced one Mutagen call, three distinct written rows, the expected title and a fully decodable recording. |
| QA-35 | Interruption after identity refresh recovered the written result. Interrupting before the saved outcome or changing the receipt's session produced review. No repeat edit occurred. |
| QA-36 | A throwing optional caption property no longer prevents explicit music metadata writes. See live timings below. |
| QA-37 | Copy a different MP3 onto the same inode. A copy before processing was refused safely. Copies timed after input verification or before the output digest led to an immediate or subsequent wrong-file title change. |
| QA-38 | Introduce two rows with one nonempty job ID and different URLs. With the matching original last, report-only retry returned 0 and discarded the first row. With the conflicting row last, retry correctly exited 1 and preserved both rows. |

### Live playlist and preparation timing

Used [the six-track UAF playlist](https://www.youtube.com/playlist?list=PLK-wX9rC-lPPgFaXPQuyVX-WfW8EWHA_3), MP3 audio only, 48 kbps, no date prefix, Autotag and Save results. Seeded an exact empty `neutral market starsector UAF mod ost.mp3` and an unrelated empty `friendly market  starsector UAF mod ost.m4a` in each fresh playlist folder. Started Chromium against Uvicorn without a separate worker. Repeated in the CLI using `-nd true -a true -a3 true -au 48k -sr true -at true` in a fresh destination and then the browser destination using the same queue.

| Run | Outcome | Per-item preparation |
|---|---|---|
| Chromium job `6b28b56b` | 6/6 completed. Reloaded detail matched the real directory, report and skipped reasons. | 0.745–0.959 ms |
| Fresh CLI | Exit 0, 6/6 completed. | 0.693–0.949 ms |
| CLI reuse of web files | Exit 0, 6/6 completed. All original six hashes unchanged. | 0.758–0.946 ms |

A temporary wrapper timed only `DownloadOrchestrator._prepare_tagging_package` with `time.perf_counter`. A Python audit hook counted `urllib.Request`, `http.client.send` and `socket.connect` events on the calling thread. Zero such events occurred in 18 calls. Timings exclude transfer, decoding, worker execution and enrichment. The previous 137-second pause did not recur.

All 12 MP3s passed full FFmpeg decoding. Both seeded M4As remained empty. No staging debris remained. Three six-row reports had 18 distinct job IDs, with matching package paths, digests and states. No live 403 occurred.

**Live enrichment remains unverified.** All 18 tag writes were skipped. MusicBrainz returned 16 HTTP 503 errors, one connection EOF and one no-match result. Separate live queries with generated media for Queen and The Beatles returned HTTP 503 and a timeout respectively. Actual writes were verified with explicit fixtures.

## Developer retest · 2026-12-23 · task/tagging-integrity

Reproduced QA-29 through QA-36 at `66548fc` and retested the application at `89d3871`. The table records developer checks ahead of independent verification.

| Finding | Outcome |
|---|---|
| QA-29 | Mutagen uses the same open recording for the input digest, tag edit and output digest. The worker checks that the path still identifies the open file. Replacements just before and just after the write retained their bytes and curated tags. Neither replacement was accepted on retry. |
| QA-30 | Report replay checks the schema, tagging job ID, URL and output path under the report lock. A catalogue and a valid results CSV from another job survived byte-for-byte. The failed marker remained available. |
| QA-31, QA-32 | A read-only report and a session with mixed results returned failure. Restoring access allowed replay without writing the media again. Automatic retention kept the required completed package after simulating eight days. |
| QA-33 | Job Detail exposed skipped and review states with a reason. Successful writes retained the existing done status with a written indication. The service and API were tested. Browser rendering still needs independent verification. |
| QA-34 | Two identical playlist entries produced two written report rows. A separate M4A probe counted one Mutagen write, verified the title and decoded the result. |
| QA-35 | Interruption after identity refresh recovered the saved write. Interrupting before the outcome was recorded produced review status. Neither recovery repeated the edit. |
| QA-36 | Package preparation used supplied or cached caption data. A throwing caption property did not prevent explicit metadata writes. A discovery test checks that neither lazy caption property is accessed. |

**Regressions.** Discovery ran 159 tests with 148 passes and 11 PowerShell skips. CLI subprocess passed 5/5, recovery 24/24, release retest 16/16 and server restart 1/1. The release suite includes QA's original 12 probes and four new cases. Smoke stayed at 5/9 (QA-2, QA-3, QA-4, QA-6) and workflows at 22/25 (QA-11, QA-15, QA-17). The standalone 15-case HTTP suite and browser QA-5 were not rerun this cycle. The release suite did exercise short second ranges and restart with an active standalone worker.

**Live timing.** Two fresh runs of the six-track UAF fixture completed 6/6 transfers and 6/6 prepared packages each. Used the download orchestrator with MP3, 48 kbps, no date prefix, isolated storage and prepare-only mode. Timed the package preparation call and counted pytubefix requests during that call. The final run took 0.7–1.1 ms per track with zero extra requests. This measurement excludes download, verification, worker execution and MusicBrainz enrichment. Native Windows and live enrichment were not verified.

## Independent QA · 2026-12-22 · release blocker retest

**HOLD.** All eleven original QA-18 through QA-28 cases passed. Two additional controlled checks demonstrated data loss during a media replacement and a CSV retry. See [the handover](QA_DEV_HANDOVER.md) for QA-29 through QA-36 and proposed acceptance checks.

Tested `task/qa-release-blockers` at `4ac3b3af9288bf0bd6d2af467b367dc5e3801b22` on `qa/release-blocker-retest`. Application revision `c374220415639223c64ec88e60101ddf74ce4c21` includes `5673c22`. The diff from `c374220` to `4ac3b3a` is documentation only. Used disposable archives with isolated HOME, media, settings, queues, web state and download roots. No application changes, credentials or persistent authentication.

**Environment.** Debian 13.5 Linux x86_64, Python 3.13.5, FFmpeg and FFprobe 7.1.6-0+deb13u1. Python package freeze unchanged from the previous independent pass. pytubefix 11.4.0, pytube 16.2.1, ffmpeg-python 0.2.0, mutagen 1.48.1, musicbrainzngs 0.7.1, requests 2.34.2, urllib3 2.8.1, FastAPI 0.168.4, Starlette 1.11.2, Uvicorn 0.58.0, httpx 0.29.0, Pydantic 2.14.4, Playwright 1.66.1, Chromium headless shell 161.0.8219.4 build 1260. PowerShell unavailable. No native Windows testing.

### Independent runs

Run each command separately from the QA checkout with an activated disposable environment. Discovery installs media stubs. The new suite also needs a non-root POSIX account for permission checks, loopback networking and FFmpeg.

```bash
python -m unittest discover -s tests -t . -p 'test*.py' -v
python -m unittest tests.main_io_test -v
python -m unittest tests.qa_smoke -v
python -m unittest tests.qa_workflows -v
python -m unittest tests.qa_browser -v
python -m unittest tests.qa_recovery -v
python -m unittest tests.qa_retry_http -v
python -m unittest tests.qa_web_shutdown -v
python -m unittest tests.qa_release_retest -v
```

| Suite | Outcome | Scope |
|---|---|---|
| Discovery and CLI | 147 passed, 11 PowerShell skips out of 158. CLI 5/5. | Matched developer totals. |
| Smoke, workflows, browser | 5/9, 22/25 and 0/1 | QA-2, QA-3, QA-4 and QA-6 reproduced in selection. QA-11 malformed history, QA-15 interrupted download and QA-17 missing FFprobe reproduced. QA-5 left Start disabled for a newer valid URL. |
| Recovery | 24/24 | Legacy package, concurrent publication, damaged AAC, worker claims, report locking, write ordering and duplicate rows. |
| HTTP and shutdown | 15/15 subcases in 109.637 s and 1/1 restart | Real waits, real loopback requests, actual server processes. |
| [Additional checks](tests/qa_release_retest.py) | 4/12 methods passed in 22.651 s | Eight failing methods produced nine assertion failures because QA-29 exercises two replacement timings. QA-29 through QA-36 have dedicated probes. |

### Controlled checks

| ID and scenario | Expected and observed |
|---|---|
| QA-18 · legacy package with no digest | Automatic writes skipped, original bytes retained, manual review recorded. Job Detail still obscures this outcome (QA-33). |
| QA-19 · stale empty-file cleanup | Both delayed thread and separate process preserved the winner. Links, corrupt targets and simultaneous publication checks passed. |
| QA-20 and QA-26 · ordinary HTTP downloads | The stalled response now made one GET before URL refresh. A stream 404 made one GET and failed immediately. Ordinary 403s used one GET per attempt with a maximum of three attempts. Attempt gaps were 5.001–5.008 s for immediate failures and 10.004 s including socket timeout. Two failed audio attempts still caused three video transfers. SABR was outside this range test. |
| QA-20 · failure after a complete first range | Added a valid free-space box to an M4A. Serve 9 MiB, then send only 18,763 of the last 18,764 bytes. A new URL succeeded after 5.020 s. Persistent truncation stopped at three attempts with gaps of 5.011 and 5.020 s. Each attempt issued exactly two GETs. No staging debris, published failure or extra package. Successful output decoded. |
| QA-21 · report failure | Original disk-full test preserved the report. Separately denied replacement after the temporary CSV was written. Old bytes survived, no temporary file remained and report-only retry succeeded. Both 60-job concurrent writer checks passed. |
| QA-22 · real permission failure | Set a web report to 0400. The worker wrote the MP3 and Job Detail showed “report update failed”. Restore 0600 and run `python source/run_tagging_worker.py retry-run --queue-dir QUEUE --job-id TAG_ID`. One written row, no failed marker, unchanged tagged bytes. See QA-30 through QA-32 for unresolved retry cases. |
| QA-23 and QA-24 · competing workers and restart | Both claim orders passed. A server shutdown with one processing and one pending package recovered to two done automatically. Separately started a new Uvicorn process against saved job details with an active standalone claim. Its API showed processing, then both done. Both real titles matched the CSV and the unrelated pending recording stayed byte-identical. An interruption after media modification still gives a misleading failure (QA-35). |
| QA-25 and QA-27 · occurrence and filename collisions | Repeated untagged items kept two rows. Same-second same-title CLI invocations produced unique reports. With explicit tags enabled, duplicate rows survived but the second package failed (QA-34). |
| QA-28 · corrupt media | A damaged middle AAC packet in an otherwise valid M4A failed verification on fresh transfer and reuse in CLI and web. Existing bytes survived. No false completion or package. |

### Live YouTube, CLI and Chromium

Repeated [the six-track playlist](https://www.youtube.com/playlist?list=PLK-wX9rC-lPPgFaXPQuyVX-WfW8EWHA_3) using the exact seeds and commands in the previous independent pass below. Used MP3 at 48 kbps, no date prefix, Autotag and Save results. For multi-range coverage used `-r 360p` on the same Big Buck Bunny video. A temporary wrapper around the CLI entry point recorded range offsets, itags and lengths without retaining stream URLs.

- Chromium job `ef6882f7` started with no separate worker and recovered the empty exact MP3. The other empty M4A remained zero bytes. CLI then verified and reused 6/6 in the same queue with exit 0. Restarted Chromium job `39136efa` also completed 6/6. Reload and restart retained job details and the actual directory. All six SHA-256 values stayed unchanged. Three reports contained six unique package IDs each. URLs, paths, digests and tag states matched persisted details and queue results.
- Live enrichment remained blocked. Of these 18 packages, 17 recorded MusicBrainz HTTP 503 and one recorded a network-unreachable error. All 18 tag states were skipped. Chromium displayed pending and processing, then “Tagging done” for skipped tracks (QA-33). Explicit music fixtures verified actual writes independently.
- The live video used itag 134 ranges 0–9,437,183, 9,437,184–18,874,367 and 18,874,368–19,844,233 plus itag 139 audio 0–3,871,020. All returned the expected sizes. The merged H.264 640×360 30 fps (634.567 s) and AAC (634.694 s) and six MP3s passed `ffmpeg -v error -xerror -i FILE -map 0 -f null -`. No live 403 occurred.
- A second disposable checkout with fresh queue and both seeds completed a first CLI download 6/6 with exit 0. Six MP3s decoded, the empty M4A survived, six rows matched package digests and states, and no staging directories remained. These six enrichment attempts recorded five HTTP 503s and one network-unreachable error. Across four runs there were 24 skipped packages.
- **QA-36.** On the same-queue CLI run there were 136.913 s between verifying item six and preparing its package. On the fresh CLI run 136.497 s elapsed between saving its audio and preparing the package. Python stack samples taken 50, 100 and 150 seconds after starting the fresh run all showed `_build_source_snapshot → captions → watch_html` waiting in the network connection. Both calls eventually returned. This delay was outside the media transfer retry loop. A controlled caption timeout produced a playable file with `queue_failed` despite available explicit music metadata.

## Developer retest · 2026-12-22 · task/qa-release-blockers

Reproduced all eleven findings against the application at `9eaa596` using the recovery suite, the no-progress and 404 origin cases, and the isolated restart fixture. The two later documentation and tooling commits were present. Fixes are in `5673c22` and `c374220`. Keep the original QA evidence below as the baseline.

| Finding | Developer verification |
|---|---|
| QA-18 | Missing digests now result in a skipped package available for manual review. The replacement recording retained all original bytes and tags. Existing packages never acquire evidence from their current destination. |
| QA-19 | Empty-file cleanup rechecks the file under the publication lock. Delayed cleanup in another thread and another process preserved the winning MP3. Concurrent publication and link tests passed. |
| QA-20, QA-26 | Ordinary byte-range transfers check the exact response size. Premature EOF consumed one GET on the stalled URL, down from nine. The next URL succeeded after five seconds. HTTP 404 failed after one GET. The separate SABR transport remains library-managed. |
| QA-21 | CSV updates lock across read, merge, temporary write and atomic replacement. Simulated disk-full preserved the previous bytes. The 60-job thread and process stress tests passed. |
| QA-22, QA-23 | A failed report write preserves the completed tag package and creates a report-only retry under failed. Requeueing it repaired the CSV with no tag writer call or media changes. Both worker claim orders passed. |
| QA-24 | The local server stopped with one processing and one pending job. Both reached done automatically after restart. An active worker retained its claim in a concurrent resume probe. Recovery depends on the new stored package references and applies to completed web downloads with Autotag enabled. |
| QA-25, QA-27 | Repeated playlist occurrences retained both rows. Two same-title CLI invocations within one second produced distinct CSVs. Batch items use one invocation ID. |
| QA-28 | FFmpeg now decodes all audio and non-cover video streams before publication or reuse. All four damaged AAC cases failed safely in CLI and web. FFprobe plus decoding a generated ten-minute mono AAC recording took 0.62 s on this host. Video cost depends on codec, duration and resolution. |

**Results.** Recovery passed 24/24 including three new probes. Controlled HTTP passed 15/15 with real delays in 108.41 s on the blocker changes. Restart passed 1/1. Discovery passed 147 with 11 PowerShell skips. CLI subprocess passed 5/5. Smoke remained 5/9 (QA-2, QA-3, QA-4, QA-6). Workflows remained 22/25 (QA-11, QA-15, QA-17).

A fresh live download of the Big Buck Bunny fixture merged H.264 256×144 (634.57 s) and AAC (634.69 s) and passed full decode. The 403 scenarios were controlled. A failed audio transfer can still restart the video transfer within the shared three-attempt limit. Browser QA-5, the live six-track workflow, MusicBrainz enrichment and native Windows were not retested in this pass.

## Independent QA · 2026-12-22 · web tagging and retries

**Hold release.** [The current developer handover](QA_DEV_HANDOVER.md) lists fixes and reproduction methods for QA-18 through QA-28. QA-1, QA-9, QA-10 and QA-14 are partially resolved. QA-16 is verified. Ordinary retries passed, with exceptions for no-progress transfers, cleanup races, damaged packets and a stream 404 policy question.

Tested `bugfix/download-retries` at `aec415cac2afa0ff0bdd0f799d02a827563a87d5`, including `2990dbd` and `3c1c65b`. QA branch `qa/web-tagging-and-retries` uses that exact base. Ran from disposable archives with isolated HOME, settings, queues, web stores, download roots and generated media. Only QA tests and documentation changed. No OAuth, credentials or token changes.

**Environment.** Debian 13 Linux x86_64, Python 3.13.5, FFmpeg and FFprobe 7.1.6-0+deb13u1, ffmpeg-python 0.2.0, pytubefix 11.4.0, pytube 16.2.1, requests 2.34.2, urllib3 2.8.1, mutagen 1.48.1, musicbrainzngs 0.7.1, FastAPI 0.168.4, Starlette 1.11.2, Uvicorn 0.58.0, httpx 0.29.0, Pydantic 2.14.4, Playwright 1.66.1 and Chromium headless shell 161.0.8219.4 (build 1260). No native Windows run. PowerShell was unavailable. [Windows QA](QA_WINDOWS.md) is unchanged.

### Baseline and reproduction

Use a disposable checkout with its own activated virtual environment. Run each command in its own Python process because discovery installs media stubs. The last three suites are new opt-in probes. The HTTP and shutdown suites bind ephemeral loopback ports. Run the permissions test as a non-root POSIX user.

```bash
python -m unittest discover -s tests -t . -p 'test*.py' -v
python -m unittest tests.main_io_test -v
python -m unittest tests.qa_smoke -v
python -m unittest tests.qa_workflows -v
python -m unittest tests.qa_browser -v
python -m unittest tests.qa_recovery -v
python -m unittest tests.qa_retry_http -v
python -m unittest tests.qa_web_shutdown -v
```

| Suite | Observed | Interpretation |
|---|---|---|
| Discovery | 156 run, 145 passed, 11 PowerShell skips | Matches developer baseline. |
| CLI subprocess | 5/5 passed | Existing exit-code probes passed. |
| Smoke | 5/9 passed | QA-2 selects 1080p with a 480p maximum and 360p available, assuming a hard ceiling. QA-3 parses 30 as 60. QA-4 selects 24 instead of 30 at exact resolution. QA-6 chooses progressive over adaptive at equal resolution. |
| Workflows | 22/25 passed | QA-11 raises JSONDecodeError on malformed history. QA-15 leaves an interrupted download running. QA-17 reports healthy without FFprobe. QA-7, QA-8, QA-12 and QA-13 still pass. |
| Chromium | 0/1 passed | QA-5 reproduced. A late inspection left Start disabled for a newer valid URL. Normal live navigation worked. |
| [Recovery and reports](tests/qa_recovery.py) | 13/21 methods passed | Six failing methods produced nine assertion failures, including four AAC subcases. Two worker methods raised FileNotFoundError. QA-18, QA-19, QA-21, QA-22, QA-23, QA-25, QA-27 and QA-28. |
| [HTTP origin](tests/qa_retry_http.py) | 13/15 subcases passed in 117.939 s | One test method. QA-20 and QA-26 exceeded the expected request or attempt count. |
| [Server restart](tests/qa_web_shutdown.py) | 0/1 passed | QA-24 left two packages unfinished. Forced stale recovery and manual processing succeeded. |

### Live YouTube and Chromium

Used [the six-track UAF playlist](https://www.youtube.com/playlist?list=PLK-wX9rC-lPPgFaXPQuyVX-WfW8EWHA_3). In each new download root create `UAF ost (starsector mod)/` with an empty `neutral market starsector UAF mod ost.mp3` and an empty `friendly market  starsector UAF mod ost.m4a` (two spaces after market). The exact MP3 should recover. The unrelated M4A should stay empty. Select audio only, MP3, 48 kbps, no date prefix, Autotag and Save results. Start the web server without a separate worker. Use a second clean checkout for the independent queue.

```bash
URL='https://www.youtube.com/playlist?list=PLK-wX9rC-lPPgFaXPQuyVX-WfW8EWHA_3'
YTRIPPER_WEB_UPDATE=0 YTRIPPER_WEB_OPEN_BROWSER=0 YTRIPPER_WEB_PORT=18669 ./start_web_ui.sh
# Use the browser at 127.0.0.1:18669, then run the CLI from the same checkout.
./start_w_args.sh "$URL" -o web-mix -nd true -a true -a3 true -au 48k -sr true -at true
./start_w_args.sh https://youtu.be/aqz-KE-bpKQ -o real-video -r 144p -hf false -au 48k -at false
```

| Run and reason | Evidence |
|---|---|
| Fresh Chromium job `42791667` for actual empty-target recovery | Invalid input blocked. Inspection found six items. Download completed 6/6. The MP3 was replaced, M4A stayed empty, and Job Detail showed the actual playlist directory and CSV. Reload and a fresh server retained the job. |
| CLI on the same files and queue, then restarted Chromium job `a7de89f2` for verified reuse | CLI exited 0 and skipped all six verified outputs. Browser completed 6/6 again. All original SHA-256 values matched. Three separate CSVs in the download root held six unique package IDs each. URLs and paths matched web items. Paths, digests and tag states matched all 18 done packages. |
| Independent CLI queue pointed at the same absolute web download root to remove source evidence | Exit 1. All six files preserved byte-for-byte, six download_failed rows, no tagging IDs. |
| Fresh CLI destination `first-cli` with both empty seeds for independent first transfer | Exit 0, 6/6 downloaded, six distinct report rows and six matching done packages. Exact MP3 recovered. Unrelated M4A remained zero bytes. |
| Separate live audio and video transfer | Exit 0. H.264 256×144 at 30 fps, 634.567 s and AAC 634.694 s merged into one MP4. |

All six web MP3s (64.18–70.45 s), six fresh CLI MP3s and the video passed full `ffmpeg -v error -xerror -i FILE -map 0 -f null -` decoding. No leftover playlist staging directories. **Live enrichment blocked.** All 24 processed packages recorded skipped tags with MusicBrainz HTTP 503. Actual metadata writes were verified separately with explicit fixtures. No genuine YouTube 403 was observed. Retry timing below comes exclusively from a controlled HTTP origin.

### Controlled transfers and file integrity

[The loopback suite](tests/qa_retry_http.py) runs an HTTP server, installed pytubefix Stream.download, real waits, staging, FFmpeg and FFprobe. Synthetic video objects expose fresh attempt-specific URLs and two-second AAC/H.264 tracks. The fixture uses `L.P. Rhythm - Versatile (tiktok version, slowed+low honour/mog sound)`. The slash was removed in the MP4 name. Each case seeds an exact empty output and a separate empty M4A. Expect at most three item attempts, a five-second pause after transient failure, no partial output or package on failure and exactly one playable result plus one prepared package on success.

| Origin responses in order | Item attempts | Measured seconds between attempt starts | Result |
|---|---:|---|---|
| 403 then success | 2 | 5.007 | Passed |
| Two 403s then success | 3 | 5.002, 5.002 | Passed |
| Three 403s | 3 | 5.002, 5.002 | Failed once as expected |
| Zero-length then success | 2 | 5.003 | Passed |
| Zero-length, 403, success | 3 | 5.002, 5.002 | Passed |
| No headers before timeout, then success | 2 | 10.006 | Five-second socket timeout and five-second pause |
| Disconnect before headers then success | 2 | 5.001 | Passed |
| 500 followed by 503, then success | 3 | 5.002, 5.002 | Passed |
| 502 followed by 504, then success | 3 | 5.002, 5.002 | Passed |
| Partial nonzero body, 503 on range resume, then success | 2 | 5.003 | Three GETs on the first URL. Staged partial removed. |
| HTTP 400 | 1 | None | Failed immediately |
| Persistent stream 404 | 3 | 5.002, 5.002 | QA-26. Library returned empty output. Assumed permanent in this test. |
| Video succeeds, audio 403 twice, third pair succeeds | 3 | 5.003, 5.003 | Three video payloads and three audio attempts. Two full video retransfers cost bandwidth. |
| Video 403, video succeeds but audio 503, video 403 | 3 | 5.001, 5.004 | Shared budget exhausted. No published file or package. |
| Positive Content-Length, EOF without data | 2 with fixture cutoff | 5.007 | QA-20. Eight no-progress GETs in attempt one. The server forced a 403 on GET nine to bound the experiment. Attempt two succeeded. |

Every ordinary 403 caused one GET. Successful streams used a data request and a length probe. No extra library 403 retries occurred with `max_retries=0`. The no-progress loop can remain on the same URL while the downloaded offset stays fixed. The test stopped it deliberately, so its natural duration is unknown. All 15 cases met output, queue, staging cleanup and decoding checks before the two count assertions failed.

| Additional controlled scenario and expectation | Observed |
|---|---|
| Exercise 11 transfer plans through both CommandCLI.run and the default web job service. Replace transport and capture application sleep calls to check final status and playlist continuation. | One row per distinct input. Success returned 0 or completed. Permission errors and 400 failed immediately. Three 403s followed by a playable second item gave CLI 1 and web partial. Only playable outputs queued. Invalid URL and unavailable metadata failed without transfer retry. Standalone single-video runs produced no playlist CSV. |
| Recover exact empty MP3, M4A, MP4, WebM, raw audio and raw video plus separate audio while preserving adjacent files. | All decoded. Unrelated files, symlinks, broken symlinks, hard links and nonempty junk survived. A structured M4A with one damaged AAC packet passed the application checks and failed decoding in both interfaces on reuse and fresh transfer (QA-28). |
| Two simultaneous downloads to one name should preserve the winner. | Normal publication produced one valid file and one package. Pausing an empty-file check until the winner had published allowed the late cleanup to delete it (QA-19). |

### Controlled tagging, reports and web jobs

Generated audio and explicit artist/title metadata avoid any dependency on a successful MusicBrainz response. Read tags with Mutagen and compare file bytes, queue states, job details and parsed CSV rows.

| Scenario and expectation | Observed |
|---|---|
| Same-name unrelated MP3s of one and twelve seconds for a one-second request. Change the source URL, remove or damage identity JSON, supply an outdated record or use a different queue. | Existing files stayed byte-identical. Unverified automatic reuse failed. Same-source reuse after an actual tag write succeeded without transfer. A later manual title edit blocked automatic reuse and was preserved. |
| Replace the file between queueing and worker execution. Compare current and legacy packages. | Current digest rejected the replacement. Removing the digest and identity record to simulate an older package resulted in an actual overwrite (QA-18). Disabled Autotag and prepare-only did not write metadata. |
| Successful, partial and all-failed web playlists with Save results on and off. Check isolation, output paths and job details. | Normal results matched each item, including all three failed rows. Autotag forces Save results per existing tests. With both off, no report. A repeated URL with Autotag off lost one row (QA-25). Prepare-only left a pending package. Unrelated older work remained untouched. |
| Four simultaneous web jobs sharing a Unicode title and output root. Compare filenames, actual tags, rows and Job Detail. | Four unique reports, correct URLs, paths and written titles. Date prefix produced `YYYY_MM_Música 東京  Live/Á0.mp3` and equivalent files. No-date and partial cases matched their folders. Two same-second CLI playlists with different tracks shared a single report (QA-27). |
| Worker-first and downloader-first, then 120 updates to 60 IDs with four threads and again with four processes. | Both orders retained written fields. Both stress runs finished with 60 unique correctly associated rows. No final truncation or duplicates under normal writes. |
| Deny initial report access, fail a rewrite after truncation, then make an existing report read-only during tagging. | Initial failure preserved old bytes and failed the job. A simulated disk write failure erased the old CSV (QA-21). After tagging, the worker lost the report update and raised FileNotFoundError (QA-22). Restoring permissions and replaying the done payload via update_from_package restored the written state. |
| Interleave standalone and web claims in both directions. Stop a real local Uvicorn process during the first tag write and start a fresh process against the same stores. | Web tolerated a lost claim. Standalone stopped before the next package (QA-23). Before shutdown and three seconds after restart, the completed job had one processing, one pending and zero done (QA-24). With both servers stopped, simulating stale age via recover_stale_processing(max_age_seconds=0) and running the worker completed both CSV updates. This forced-age step is for isolated QA only. |

## Earlier results

## Transfer recovery · 2026-12-22 · bugfix/download-retries

The old exact-target zero-byte conflict in the playlist retest below is now recoverable. The prior branch failed before transfer on an empty MP4 and stopped on the first HTTP 403. The new behavior applies to each item in CLI and web downloads. No authentication changes.

- Simulated a 403 after creating an empty file with the reported L.P. Rhythm filename. Starting with an empty target, the second attempt produced an MP4 that decoded with both tracks and one pending tagging package.
- Three consecutive 403s produced two five-second waits and one final failure. No partial data, staging directories or packages remained. A permission error failed immediately. Cleanup preserved unrelated files, hard links and symlinks.
- An empty audio response followed by 403 recovered on attempt three. A separate run used the installed pytubefix file writer, a simulated HTTP error and the actual delay. It recovered in 5.11 seconds.
- Discovery passed 145 with 11 PowerShell skips. CLI subprocess passed 5/5. Smoke passed 5/9 and workflows passed 22/25. The outstanding findings are QA-2, QA-3, QA-4, QA-6, QA-11, QA-15 and QA-17 in these suites. Live YouTube, browser and native Windows behavior were not retested.

For independent QA, retry the same playlist with a zero-byte exact MP3 and an unrelated empty M4A. Expect the MP3 to be downloaded or reported failed after bounded retries, the unrelated M4A preserved and one result per item. Confirm the web and CLI reports agree with the files.

## Developer retest · 2026-12-22 · bugfix/web-tagging

Reproduced the five findings on the QA baseline `b412c86`. Offline retest used disposable queues and generated media with real FFmpeg, FFprobe, Mutagen, the default web runner and controlled stream sources.

| ID | Verified result |
|---|---|
| QA-1 | Same-name one-second and twelve-second recordings retained their original bytes and tags. A source URL mismatch, manual edit or missing identity record blocked automatic reuse. A replacement after queueing failed the worker check. An unchanged download remained reusable after a successful tag write. |
| QA-9, QA-16 | A partial web playlist recorded the actual folder and CSV path. Both success and failure rows were present. Disabling Save results produced no report. |
| QA-10 | The web worker wrote explicit metadata and updated the report. An older pending job remained untouched. Prepare-only mode left its package pending. |
| QA-14 | Both sequential write orders preserved the written title and state. Concurrent downloader and worker updates for 20 job IDs retained all 20 tagged rows. |

Discovery passed 142 with 11 PowerShell skips. CLI subprocess passed 5/5. Smoke passed 5/9 with QA-2, QA-3, QA-4 and QA-6 outstanding. Workflows passed 20/23 with QA-11, QA-15 and QA-17 outstanding. Browser, live network and native Windows tests were not run in this pass. The new web worker handles only packages created by its job. Legacy packages lack the new digest check and should be reviewed before manual processing.

## Independent QA retest · 2026-12-22 · `950e7be`

**Verified QA-7, QA-8, QA-12 and QA-13. QA-1 remains partially open.** Invalid files and wrong extensions no longer caused false completion in the original probes. Autotagging an existing MP3 by filename can still overwrite another recording's metadata.

Tested an isolated archive of `bugfix/media-and-csv` with disposable media, settings and queues. Debian 13, Python 3.13.5, FFmpeg and FFprobe 7.1.6, pytubefix 11.4.0, FastAPI 0.168.4 and Playwright 1.66.1 with headless Chromium. No native Windows run in this pass.

### Remaining risks

| Finding | Reproduction and outcome | Acceptance check |
|---|---|---|
| QA-1 High, existing MP3 | Request a one-second 440 Hz clip with explicit metadata and an existing same-name 250 Hz MP3. Repeated with existing durations of 1 and 12 seconds. Both transfers were skipped. After processing the queue, artist/title changed from Original / Old to Replacement / Incoming. | Reject materially longer duplicates as well as short ones. [Duration validation](source/infrastructure/media_assembler.py#L155) only checks a lower bound. Before [queuing an existing file](source/application/download_orchestrator.py#L299) for automatic edits, require evidence of the same source or explicit user approval. Preserve existing metadata when identity is ambiguous. |
| QA-17 Medium, new dependency | With FFmpeg on PATH and FFprobe absent, Health still reported 5/5. A generated audio conversion then failed at verification with a missing executable. No MP3 was published and no tagging package was queued. | [Startup checks](source/application/health_check_service.py#L37) should flag FFprobe explicitly. The current [healthy fixture](tests/test_health_check_service.py#L31) only supplies FFmpeg. |

### Live and offline checks

| Scenario and expectation | Result |
|---|---|
| Inspect the six-track playlist in Chromium. Use MP3, 48k, no date prefix, Autotag and Save results. Put a zero-byte MP3 at item 2's exact target and an empty same-stem M4A beside item 3's intended MP3. Expect no false success. | Correct partial state after reload. Four successes, two failures. Item 2 reported empty media, item 3 exhausted network retries. Both seeded files remained empty. Only four packages queued. No web CSV appeared. |
| CLI retry in the same folder, keeping both conflicts. Expect the UI and CLI to agree and only successful items to queue. | Exit 1. Four verified matches, two failures, four packages. The six-row CSV recorded the correct statuses, no path or job ID for failures. |
| Move only the empty MP3 aside and retry. Leave the unrelated M4A in place. | Exit 0. Six successes in the CSV and six matching package IDs. The four previous MP3s stayed byte-identical across both retries. All six fully decoded at 48 kbps. The zero-byte M4A was preserved and no staging directory remained. |
| Restart the server and resubmit the same playlist through Chromium with all six files present. Expect verified reuse, persisted history, results and automatic tags. | Six verified duplicates, no file changes. Reload showed both completed (6/6) and earlier partial (4 successes, 2 failures) jobs. QA-9, QA-10 and QA-16 reproduced on both jobs. Only the two CLI CSVs existed. Both web summaries had blank result and playlist paths. All ten web autotag packages remained pending, separate from ten CLI prepare-only packages. |
| QA-8 mixed live CSV, UTF-8 BOM, quoted fields, output path containing a comma, unavailable URL first. Expect processing to continue and the exit code to reflect partial failure. | Exit 1. Two rows, one failure and one fully decoded MP3 under `Music, New`. |
| QA-7 pass a download report to `apply-csv`. QA-12/13 scan an empty MP3 and explicitly submit empty and missing files for writing. | Wrong report rejected byte-for-byte unchanged, exit 1. No scan suggestion for the empty file. Explicit writes returned `empty_source` and `source_not_found`, exit 1. Neither target was written. |

To repeat the live CLI checks after the web job, use the same output directory and playlist folder `UAF ost (starsector mod)`. The conflict was `neutral market starsector UAF mod ost.mp3`. Item 3's M4A used the title's double space after “market”. Use disposable files only. Network failures are variable.

```bash
./start_w_args.sh 'https://www.youtube.com/playlist?list=PLK-wX9rC-lPPgFaXPQuyVX-WfW8EWHA_3' \
  -o web-mix -nd true -a true -a3 true -au 48k -sr true -at false --prepare-tagging true
./start_w_args.sh -f mix.csv
```

The batch input used the following rows.

```csv
"params: -o ""Music, New"" -a true -a3 true -sr true -at false -au 48k"
"https://youtu.be/BaW_jenozKc","Unavailable, first"
"https://youtube.com/watch?v=-RFEfW8pavY","Available, second"
```

Discovery passed 141 of 152 with 11 PowerShell skips. CLI subprocess tests passed 5/5. Smoke passed 5/9. The original workflows passed 11/17. The expanded [workflows](tests/qa_workflows.py) passed 11/19, including two new failing methods for QA-1 and QA-17. Both duration subcases failed. The browser race probe still reproduced QA-5. QA-14 still failed specifically when the worker finished first.

## Developer retest · 2026-12-22 · bugfix/media-and-csv

Reproduced QA-1, QA-7, QA-8, QA-12 and QA-13 before editing. All five now pass their offline regression probes. Historical observations below describe earlier revisions.

| Finding | Current behavior and coverage |
|---|---|
| QA-1 | Transfers and assembly use a private temporary directory. FFprobe checks packets, media types, container and codecs for converted profiles, and checks for short output when source duration is known. Exact compatible duplicates still prepare tags. Conflicting targets fail safely. Raw mode preserves separate streams and refuses collisions. |
| QA-7 | Incompatible headers, unknown or duplicate columns and malformed rows are rejected before edits. The wrong report remained byte-identical. Unicode, missing-only and explicit overwrite tests passed. |
| QA-8 | TXT and CSV loaded the same URLs. Quoted CSV input with and without parameters passed, including a comma in the output directory. |
| QA-12, QA-13 | Empty files are skipped during scanning and rejected at write time. Missing media produced a row error and nonzero CLI exit. |

A controlled two-item playlist retry left the empty M4A intact, produced an MP3 that decoded fully, saved one failure and one success, and queued only the success. A subsequent verified duplicate queued tagging again. Media checks cannot distinguish unrelated recordings with identical names and compatible media properties. FFprobe is now required on PATH.

Discovery ran 152 tests with 141 passes and 11 PowerShell skips. All 5 CLI subprocess tests passed. Smoke passed 5/9 and workflows passed 11/17. Remaining failures cover QA-2, QA-3, QA-4, QA-6, QA-9 through QA-11 and QA-14 through QA-16. QA-5 was not rerun. Live six-track retry, mixed live CLI batch, browser status and Windows checks remain for QA.

## Original baseline

Tested 2026-12-20 on `feature/web-gui`. Started at `90e87b0` with local Web UI documentation edits. The branch advanced to `a1efafa` during the run. The follow-up included the working-tree installer, launcher and installer test changes. I compared the tested source, launchers, microtools and tests to the workspace at the end. No application changes were needed for the probes.

**Release recommendation — address QA-1 and QA-7 first.** Both can overwrite existing user data. The ordinary suite passed 148/148, plus 5 CLI subprocess tests. The first 10 targeted probes passed 4 and reproduced QA-1 through QA-6.

## Follow-up at `d38fe7c` on 2026-12-20

The application source matched the first run. I used the same isolated environment, fresh output directories for control runs, and disposable files for all overwrite checks. No user media was involved.

### What blocks testing

| Workflow | Blocker | What could still be verified |
|---|---|---|
| Retry a failed item or change formats in a populated directory | QA-1 bypasses the transfer and may retag the wrong file. | Fresh-folder download and decoding succeeded for the same failed item. |
| End-to-end CSV batch processing | QA-8 fails before the first URL. | The identical TXT batch continued after an unavailable video, wrote two result rows and returned 1. |
| Web playlist report and automatic metadata writes | QA-9 and QA-10 stop the workflow after download. | CLI result saving and the manual tagging worker ran independently. |
| Successful live MusicBrainz enrichment | All five new lookups returned HTTP 503. | Conservative skip worked, and an offline explicit-metadata fixture verified actual writes. |
| Numeric 30 fps, strict maximum resolution, editing during inspection | QA-2 through QA-5 prevent specific acceptance cases. | Normalized selector inputs and waiting for inspection before editing allowed other cases to run. No blocker for general playback or basic job submission. |

### New evidence and findings

| ID and priority | Reproduction and reason | Expected and observed |
|---|---|---|
| QA-1 High, expanded | Request video with Autotag on beside a pre-tagged, same-title MP3. Supply explicit music metadata, no video stream and process the queued package. | Expected video failure and untouched audio. The result succeeded with the MP3 path. Artist/title changed from Original / Old to Replacement / Incoming. The worker trusts the path supplied by the downloader. |
| QA-7 High | Pass a disposable batch result CSV to `apply-csv`. Both kinds of report are CSVs, so picking the wrong one is plausible. | Expected schema rejection without modification. Exit 0, original columns and data replaced by an empty suggestion row. [Reader and writer](source/autotagging/standalone/local_directory.py#L704) discard unknown fields and rewrite the input. |
| QA-8 High | Run `./start_w_args.sh -f fresh.csv` with one valid video URL per row. | Expected the same URLs as TXT. Exit 1, `name 'csv' is not defined` at [csv.reader](source/infrastructure/os_interactions.py#L104). Reproduced with and without a params line. |
| QA-9 Medium | Enable Save results on a web playlist with successful and failed tracks. | Expected a CSV and link or path. No CSV on disk, empty `results_path`. CLI saved a report for the playlist. The [web runner](source/application/download_job_service.py#L123) calls the orchestrator directly. |
| QA-10 Medium | Enable Autotag on a web job without a separate worker running. | Expected automatic processing as in CLI. All five packages remained pending until a manual worker was started. Also reproduced with explicit metadata that requires no remote enrichment. The [worker launch](source/cli/cli_command.py#L432) is in CLI code. |
| QA-11 Medium | Leave a truncated JSON file in a disposable queue's done folder, then run a worker with one healthy pending item. | Expected the pending item to proceed. Worker startup raises JSONDecodeError while [loading queue history](source/autotagging/runtime_tagging/package_builder.py#L261). |
| QA-12 Medium | Scan a zero-byte `Artist - Empty.mp3` with `--no-enrich`, then apply suggestions. | Expected error or skip. The entry became write-ready and was marked written. It gained ID3 tags but FFprobe still found no audio frames. |
| QA-13 Medium | Move an approved file after scanning, then run `apply-csv`. | The row correctly says source_not_found. The command reports errors but [exits 0](source/autotagging/standalone/app.py#L656), including when every write fails. A nonzero exit is the QA expectation for shell automation. |
| QA-14 Medium | Force the worker to finish before the downloader saves the batch row, then test the reverse order. | Expected identical final reports. Worker-first lost the written state and title when [the download row replaced it](source/autotagging/runtime_tagging/results_report.py#L56). Audio tags were correct in both orders. Controlled ordering, frequency in live runs unknown. |
| QA-15 Medium | Seed a persisted running job from an earlier process, then construct a fresh job service. | Expected an interrupted state or recovery. The service reports no thread left to wait for but still displays running. Simulated restart state, no live server crash required. |
| QA-16 Low | Compare web playlist detail with the output folder. | Each successful item has the right path, but the playlist directory field is blank even though the directory exists. |

### Live playlist and recovery controls

- Used the [six-track fixture](https://www.youtube.com/playlist?list=PLK-wX9rC-lPPgFaXPQuyVX-WfW8EWHA_3) from `tests/manual_testing.py`. CLI info and Chromium inspection agreed on the title and six entries. Applied audio-only MP3, 48k, no date prefix, Autotag and Save results. Changed the directory and disabled Autotag after submission. The active job kept its original settings.
- The web job finished partial with five successes, one transfer retry exhaustion and the correct event. All five MP3s decoded fully. Progress stayed at 0/0 while two MP3s were on disk, then jumped to 6/6 processed with one failure. Only final item reporting was verified.
- Retried the same playlist through CLI with `-a true -a3 true -au 48k -nd true -sr true -at false` and the same directory. Exit 0, six successes. The CSV marked item three (`-RFEfW8pavY`) downloaded, pointing to its zero-byte M4A. A new TXT batch with unavailable `BaW_jenozKc` followed by item three produced a playable MP3 and one correctly recorded failure.
- Manual `run --idle-timeout 2 --poll-interval 0.2` drained the five pending web packages. Each unsafe candidate was skipped. Separately, moving a generated MP3 caused a worker failure, dry-run retry preserved the queue, and restoring the file then retrying wrote the expected title once.
- Reviewed Unicode M4A tags survived a CSV round trip. Default missing-only mode preserved a title edited after scanning, filled the album and skipped an identical rerun. Explicit overwrite-all applied the reviewed artist and title.

Run `.venv/bin/python -m unittest tests.qa_workflows -v` separately. [The 13 follow-up probes](tests/qa_workflows.py) produced 2 passes, 9 assertion failures and 2 application exceptions (QA-8 and QA-11). They deliberately expose unfixed behavior. The tests use temporary directories, generated tones, real conversion and tagging, and controlled stream sources.

## First pass findings

| ID and priority | Reproduction and expectation | Actual behavior and likely cause |
|---|---|---|
| QA-1 High | Retry the audio command below after a failed transfer leaves an empty same-title M4A. Expect a playable MP3 or a failure without a tagging package. | Exit 0, skipped the transfer and queued the **zero-byte M4A**. A fresh directory worked. [download_single](source/application/download_orchestrator.py#L259) accepts [any matching stem](source/infrastructure/os_interactions.py#L210) without verifying size, type or completeness. Check the final artifact before skipping and keep unfinished transfers distinct. |
| QA-2 Medium | Web UI, set Max resolution to 480p with only 360p and 1080p available. Expect 360p if the label denotes a ceiling. | Selected 1080p. [Selector](source/domain/stream_selector.py#L89) falls back to quality or best when the exact resolution is unavailable. CLI docs describe a target. Decide whether to enforce a cap or label the Web UI as a preference. |
| QA-3 Medium | Run `./start_w_args.sh bad -hf 30 -sp true` and inspect preferences before the intentional URL rejection. README lists 30 as a valid setting. | Prints 60. [FPS parser](source/application/session_config_service.py#L152) sends "30" through boolean parsing, which treats the nonempty string as true. `-hf false` gives 30. |
| QA-4 Medium | Choose 720p and prefer 30 fps among 24, 30 and 60 fps variants. Expect 30. | Selected 24. [Exact-resolution path](source/domain/stream_selector.py#L91) chooses the lowest FPS for 30. Reproduced with normalized options, independent of QA-3. |
| QA-5 Medium | Start inspecting A. Change to valid B and wait for Start Job to enable before A responds. Expect B to remain usable. | A's late response disabled Start Job and left the UI waiting for validation that already finished. [Remote inspection](source/web/html_shell.py#L1827) overwrites the new URL state. The local validator already checks whether the input changed. Re-editing B triggers validation again. |
| QA-6 Low | Offer progressive 360p first and adaptive 360p second. The [selector](source/domain/stream_selector.py#L86) specifies DASH first. | Selected progressive. In pytubefix 11.4.0, `progressive=False` adds no filter. Check the adaptive query explicitly. This is an internal ordering discrepancy. The test did not demonstrate playback damage. |

QA-1 was observed live and reproduced offline. QA-3 was observed via CLI and parser. QA-2, QA-4 and QA-6 use controlled stream lists with the real pytubefix query implementation. QA-5 uses the actual page in Chromium with controlled HTTP response ordering.

## Setup

- Debian 13, Python 3.13.5, FFmpeg 7.1.6. The checkout's existing virtual environment lacked FastAPI. I copied source, scripts, tests, config, shell launchers and requirements to a temporary directory, created a fresh venv and set HOME to that directory for application runs. Save and tagging tests therefore used disposable settings and media.
- Installed `-r requirements.txt`, HTTPX and Playwright in the copy. Versions included pytubefix 11.4.0, FastAPI 0.168.3, Mutagen 1.48.1 and Playwright 1.66.1. Chromium headless shell required local copies of libnspr4 and libnss3. Live tests required network and loopback access outside the sandbox.
- Live fixture `URL=https://youtu.be/aqz-KE-bpKQ` (Blender Foundation, Big Buck Bunny). Use fresh output directories unless testing retries. The older test ID `BaW_jenozKc` returned unavailable here.
- Initial discovery passed 126 tests. The expanded run passed 148, including 11 Bash and 11 PowerShell installer tests with local Git and stub interpreters. PowerShell 7.4.19 was available in a temporary directory and required `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1` here. This covers Linux PowerShell. Native Windows startup remains untested.

## Repeat the automated checks

Use the project venv with requirements installed. The browser test additionally needs `python -m pip install playwright` and `python -m playwright install chromium --only-shell`. Run each command in its own process because the standard suite installs stubs for media dependencies. The new QA files are outside default discovery so they can exercise the real libraries and report known failures directly.

```bash
.venv/bin/python -m unittest discover -s tests -t . -p 'test*.py' -v
.venv/bin/python -m unittest tests.main_io_test -v
.venv/bin/python -m unittest tests.qa_smoke -v
.venv/bin/python -m unittest tests.qa_browser -v
```

The last two commands return nonzero on this snapshot. [qa_smoke.py](tests/qa_smoke.py) runs 9 tests with 5 failures. [qa_browser.py](tests/qa_browser.py) runs 1 failing test without contacting YouTube. The legacy `pytube_interface_test.py` imports the retired `Old.pytube_interface` and was excluded.

## First pass run log

| Scenario and reason | Expected | Observed |
|---|---|---|
| CLI help, malformed URL `bad`, `-f missing.txt` — check startup and error handling | Usage or specific error, nonzero on invalid input | Pass. Invalid cases both exited 1. |
| `./start_w_args.sh "$URL" -i` — isolate metadata from media transfer | Title, duration, stream list, no download | Pass. Blender, 635 s, up to 2160p60 and 160 kbps Opus. |
| CLI audio `-a true -a3 true -au 48k -o audio -sr true --prepare-tagging true -at false` — exercise stream choice and conversion | Select 48 kbps and produce MP3 | First run selected itag 139, then HTTP 403, exit 1. Left empty M4A. See QA-1. |
| Repeat in `-o "new audio"` — isolate transfer errors and test spaces in paths | Playable MP3 and pending package | Pass. Exit 0, 48,000 bit/s MP3, 634.72 s with MJPEG artwork. Full FFmpeg decode succeeded. |
| Interactive `--loop`, enter `--help` and `q` — check prompt recovery | Usage then clean exit | Pass via piped input, exit 0. Bare `help` inside the loop was treated as a URL. Five CLI subprocess tests also passed. |
| TXT batch with `param: -a false -q high`, `bad` and the live URL on separate lines, CLI `-a true -a3 true -at true -sr true -o "new audio"` — check precedence, duplicates and reporting | Ignore bad line, reuse MP3, start worker, save one row | Pass for processing. One skipped line, one success. Reporting caveat — CSV says downloaded even though CLI skipped the existing MP3. |
| Standalone `status`, then `run --idle-timeout 1 --poll-interval 0.1` for two prepared packages, plus batch worker — check queue and conservative writes | Pending packages reach terminal state, weak guesses never overwrite metadata | Both preparation jobs reached done. Batch worker skipped unsafe title split at 0.6 confidence and updated CSV. Live MusicBrainz returned HTTP 503, so successful live enrichment remains unverified. |
| Synthetic two-item playlist — test partial failure and automatic writes without changing user files | Missing audio fails, second converts and tags from explicit metadata | Pass. Mocked playlist and stream transport, generated AAC tone, actual FFmpeg conversion and worker. Mutagen read Studio / Tone from the MP3 and full decode passed. See the follow-up above for live playlist coverage. |
| Controlled selection matrix — check defaults and fallbacks | Numeric ordering, bitrate priority, quality aliases, unavailable FPS fallback and clear errors for empty lists | Pass for these cases. See QA-2, QA-3, QA-4 and QA-6 for exceptions. |
| Web launch with `YTRIPPER_WEB_UPDATE=0 YTRIPPER_WEB_OPEN_BROWSER=0 YTRIPPER_WEB_PORT=18651 ./start_web_ui.sh` — check manual startup and refresh | Reachable on loopback, health checks succeed | Pass. Chromium loaded the page, Refresh Health showed 5/5. Dark theme survived reload. |
| Load Data Saver, set output folder, 144p and 48k, disable autotag, apply and save — check preset edits | Start at 720p/30, save edits to default config | Pass. Verified JSON on disk and fields after reload. |
| Enter `bad`, a playlist-shaped URL and the live video — check validation | Block invalid job submission, identify both valid shapes | Pass. Start Job disabled for invalid text, enabled for playlist and video. |
| Inspect live URL, start job, edit URL to `bad` — check stale state and background work | Inspection request succeeds, editing disables start, original job still finishes | Pass for HTTP response and job flow. Inspection POST returned 200. Edited field showed Validate. |
| Open job after reload — check that success corresponds to playable media | Detail includes output, status and events. File matches requested streams | Pass. 1/1 completed, created/started/completed events. Selected 160 + 139. FFprobe showed 256×144 H.264 at 30 fps and AAC, about 635 s. Full FFmpeg decode succeeded. Page width was 375 px at a 375 px viewport. |
| Restart server and inspect again, then change to unavailable ID — verify persistence and error detail | Prior job and config survive, old preview marked stale, failed job explains why | Pass. History and 144p/48k persisted. Inspector showed Blender, 635 s, reachable, one item. Changing URL after inspection showed Stale preview. Failed item included unavailable error and job_failed event. QA-5 covers changing input before inspection finishes. |
| Local tag scan and write — protect existing metadata | Suggest untagged MP3 only, write reviewed values in place | Pass. Two 2-second FFmpeg tones, one pre-tagged. `./start_autotagger_w_args.sh scan-dir --directory music --no-enrich --report-csv review.csv` skipped one and proposed one. `apply-csv --csv review.csv` wrote one. FFprobe confirmed artist Example Artist, title Example Song and album music. |
