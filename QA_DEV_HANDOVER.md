# Developer handover

## Independent QA · integration and follow-up · 31 December 2026

**Release recommendation — HOLD.** Accept the seven integrated fixes within the tested scope and QA-44 on its own branch. Return QA-53 to development. Require recovery guidance before rolling out automatic rewrites. Keep WEB-03a conditional and Inspect URL open separately. No packaged Windows candidate was available.

### QA-53 · High · partial on `757c576`

The original worker overwrite is fixed. A tagged downloader can still publish into an unrelated report on both platforms. This violates the 29 December decision to reject changes even if the earlier row survives. The independent test deliberately occupies the CSV just before the downloader saves. No spontaneous collision or audio loss was observed on this candidate.

1. Run `python -m unittest -v tests.qa_followup_integration.WebReportPolicy` on `757c576` with the QA fixtures. A generated one-track web playlist enables Autotag and Save results. The test inserts one row with a blank job ID, the real output path and another URL. The real worker runs synchronously for deterministic observation.
2. Expect byte-identical CSV content and visible conflict handling. The service instead reports `completed` and `done`, with two rows and zero retry markers. The new job ID makes the downloader miss the path match. The worker subsequently finds that new ID. Audio decodes.
3. Run `python -m unittest -v tests.qa_followup_integration.ReportPolicy`. A batch containing an earlier unrelated item also commits changes when the conflicting arrival carries a job ID. An incoming blank ID rejects safely. Exchanging the CSV **after** the correct seed passes the full worker, retry and repair sequence.
4. **QA fixes developer** should check conflicting blank-ID path and URL pairs before publishing any row, including when a new job key is present. Keep the whole batch unchanged on conflict. Preserve legitimate repeated entries, matching-source claims and worker-first updates. Verify end-to-end status and repair with no repeated tag write. The web service currently saves the CSV before it records item references and dispatches tagging. Check how a rejected initial save exposes the downloaded item and pending work.

### Disposition by issue

Run `python -m unittest -v tests.<selector>` in a fresh process per selector. [Smoke evidence and fixture setup](QA_SMOKE.md) and [native outcomes](QA_WINDOWS.md) cover each entry. These verdicts supersede older results below only for the listed revisions.

| ID | Selector | Expected and observed | Next owner |
|---|---|---|---|
| QA-53 | `qa_followup_integration.WebReportPolicy` | Partial. Tagged seed changed a conflicting report as detailed above. | QA fixes developer, then independent retest |
| QA-44 | `qa_followup_integration.SavePolicy` | Accept `fcf376d`. One specific stderr warning, unchanged files, primary exit preserved. The archived nonzero assertion is superseded. | Integration owner, retest actual merge |
| QA-43 | `qa_candidate_cli` | Verified on `469c6f4`. All 30 slot and source combinations saved and reloaded the correct target. | Keep control |
| QA-45 | `qa_candidate_cli` | Verified. Unicode and apostrophe in the output path survived argv and the MP3 decoded. | Keep control |
| QA-46 | `qa_candidate_cli` | Verified. Both unmatched quote styles recovered without committing invalid edits. | Keep control |
| QA-38 | `test_save_download_results` | Verified. Duplicate job identities rejected, repeated untagged occurrences retained. | Keep control |
| QA-52 | `qa_publication_retest.ReportRepair` | Verified. Seeded wrong URL and path blocked until repair. | Keep control |
| QA-37 | `qa_publication_retest.Retained` | Late editor changes survived even after worker exit and pruning. CLI and browser reminders absent. | Guidance developer, expose storage cost and manual cleanup |
| QA-51 | `qa_publication_retest.Installed` | Originals survived interruption, truncation and replacement. Package path exists but Job Detail omits it. | Guidance developer, expose actual recovery paths |
| QA-39 | `qa_web_acceptance.WebAcceptance.test_noncooperating_editor_before_publication` | Accepted diagnostic still fails only in the known external writer window in this suite. | Keep diagnostic and warning |
| QA-47 | `qa_web_readiness.Readiness.test_older_poll_after_start_keeps_focused_job` | Open. Delayed history loses the new selection. | Main developer, supply polling candidate |
| QA-48 | `qa_web_inspection.Inspection.test_success_feedback_in_viewport` | Open. Successful results can be outside the visible viewport. | Web developer, make feedback visible near Inspect |
| QA-49 | `qa_web_inspection.Inspection.test_pending_inspection_feedback_and_repeat_click` | Open. A second click starts another metadata lookup. | Web developer, show progress and prevent duplicate requests |
| QA-50 | `qa_web_inspection.Inspection.test_unreachable_is_not_a_ready_preview` | Open. Unreachable metadata still yields a ready banner. | Web developer, report unavailability and allow retry |

**Pending independent gates.** Retest the eventual combined commit. No QA-47 or guidance candidate was supplied. Check reminders once per applicable session or run, with Autotag initially on, enabled later and off. Include playlists, receipt reuse, failed rewrites, focus, noninteractive output and discovery of retained files after pruning. Keep cleanup manual. Verify installer, upgrade and rollback with a fresh standard Windows user when available. Stream policy changes and live enrichment were outside this pass.

## Publication and report retest · 28 December 2026

**Accept the complete media fix at `c99cc5c` subject to the owner's retention decision. Accept `aa3987b` for QA-52.** QA-51 and residual QA-37 passed the unchanged regressions and additional Linux and native Windows recovery checks. Use the complete chain. The intermediate `1d30f38` fixes QA-51 but still loses a late save. See [exact revisions and commands](QA_SMOKE.md) and [native sharing tests](QA_WINDOWS.md).

**Owner decision before media rollout.** Retain one original per automatic rewrite until manual removal, or require a different recovery policy. I recommend keeping the recoverable originals for now and making the disk cost and cleanup instructions visible before rollout. In [three separate sessions](tests/qa_publication_retest.py#L225) the same URL triggered one transfer but three rewrites. The three backups plus the public file used about four times the final track size. A same-session receipt hit added no copy. Queue pruning left the recovery file intact. An editor saving through the old handle after worker exit updated the backup only. Close editors and compare versions before cleanup.

### QA-53 · Medium · first worker update can discard an unrelated untagged CSV row

**Reproduced on the parent and candidate, also in the combined archive.** Run `python -m unittest tests.qa_publication_retest.UntaggedConflict tests.qa_publication_retest.MatchingUntagged -v` against `aa3987b`. [The failing test](tests/qa_publication_retest.py#L209) uses the real report writer to make a valid replacement CSV with a blank job ID, the same output path and another video URL. Replace the seeded report before releasing the queued worker. The original replacement row disappears, the worker writes its own URL and tags, and Job Detail says done. The audio itself is correctly tagged. The test deliberately exchanges the report. No spontaneous report collision was observed.

In `source/autotagging/runtime_tagging/results_report.py` at `aa3987b`, lines 237–246 fall back to the output path. Lines 98–104 check identity only for an existing nonempty ID. Lines 92–94 remove the matched row. Preserve unrelated rows when a path matches but the populated source URL differs. Prefer a report-only conflict for ambiguous replacement reports. Keep matching untagged claims, genuine worker-first inserts, repeated playlist rows and nonempty-ID guards working. Retry after repair must leave audio unchanged.

QA-53 is separate from the verified nonempty-ID case QA-52. The previous QA-37 and QA-51 hold below concerns the superseded candidate. QA-44 remains deferred. These recommendations cover the requested changes, with no blanket release sign-off.

## Independent candidate verdicts · 28 December 2026

**Hold release and QA-37 integration.** Accept QA-43, QA-38 for duplicate IDs, and QA-45–46 on their own revisions. All five original reproductions passed on their respective fixes. Additional publication tests found two ways to lose data. QA-44 remains deferred to the owner. See [exact SHAs and retest commands](QA_SMOKE.md#independent-fix-candidates--28-december-2026) and [native Windows](QA_WINDOWS.md).

| Priority | Status and next action |
|---|---|
| P0 · QA-51 · new | On `6de884b` the backup is deleted **before** the worker verifies the published bytes. Keep a recoverable original through verification. Never overwrite a competing file while recovering. |
| High · QA-37 · partial | The original same-inode and rename cases pass. A writer retaining the old handle can still lose a saved edit after the last backup check. Provide recovery or get an explicit decision about this documented exposure. The preset exception QA-39 does not cover media. |
| Medium · QA-52 · pre-existing | A changed URL or output path with the same single job ID is overwritten on the first worker update. Protect this path as well as retry. Keep normal worker-first creation working. |

### QA-51 · failed publication can leave no intact recording

Run [test_stage_truncated_before_install](tests/qa_candidate_media.py#L170) against `6de884b`. The test deliberately truncates the private edit after its digest was computed, immediately before the real install. Linux lost a 25,220-byte original and NTFS lost 24,809 bytes. Only a zero-byte Song.mp3 remained. Both the package and report correctly indicated failure. No original was left for manual restoration.

The candidate removes the backup in `source/autotagging/runtime_tagging/media_identity.py:124`. The final identity and byte check is later in `worker.py:489–493`. Keep the backup until that check succeeds. On failure preserve a byte-identical original at the destination or a reported recovery path, refuse a success receipt and retain a way to retry. This was controlled damage to staging, with no evidence of spontaneous truncation.

### QA-37 · documented open-handle exposure reproduced

[Two timed writes](tests/qa_candidate_media.py#L185) use a second descriptor held across rename. An external editor saves a decodable MP3 titled “External edit”, flushes, syncs and reads it back. Before the final backup digest the worker fails safely and retains the edited backup. Immediately after that digest returns, the same write disappears when the backup is unlinked and the handle closes. The package ends in done and the CSV says written. Native Windows requires a delete-sharing handle for this reproduction. A normal open reader safely blocked publication.

The tested timings are deterministic and give no incident rate. Closing the check-to-unlink interval alone cannot protect writes to an old descriptor after unlink. Consider retaining the displaced original for a defined recovery period. Document any residual guarantee and have the owner decide before sign-off.

### QA-52 · first report write trusts a reused ID

[Change only the URL or only the path](tests/qa_candidate_media.py#L225) in the sole seeded row before allowing the worker to process its queued package. On the base and `3cae087`, the worker silently replaces the changed row and the job shows done. The audio is correctly tagged. No spontaneous ID collision was observed. The fixture models an externally edited report.

In `results_report.py`, identity checks in `update_from_package` run only for replay. If an existing nonempty ID now identifies another URL or destination, preserve the CSV bytes and surface a report-only failure. After repair, retry should update one row without retagging. Keep duplicate-ID rejection and legitimate inserts intact.

## Inspect URL · additional browser QA · 2026-12-26

**Keep Inspect URL open for QA-48 through QA-50.** Tested `3e7e328f34acd7120614386f9fe151c9fcc5240c` with application code from `68e8316a947284fbae826ea8fb4bb5899277dd1c`. Both live links produced metadata on Linux and Windows. A successful inspection can leave the visible screen unchanged. The reporter's exact URL and viewport were unavailable, so these reproductions establish plausible causes for the symptom. See [measurements and commands](QA_SMOKE.md) and [Windows results](QA_WINDOWS.md).

| ID | Reproduction and evidence | Suggested acceptance |
|---|---|---|
| QA-48 · Medium | [Tap Inspect on 375 × 667](tests/qa_web_inspection.py#L111). The button ends at 636 px. The [completed screen](docs/qa/inspection/mobile-complete.png) shows no result. The first banner starts at 764 px and the [preview appears after scrolling](docs/qa/inspection/mobile-after-scroll.png). Also reproduced at 360 × 740, 1280 × 500 and 1366 × 768 with 150% CSS zoom. [Opening the details element](source/web/assets/app.js#L686) does not bring it into view. | Show an obvious result or error at the action, with a way to reach the details. Preserve the user's focus and avoid scrolling away from subsequent edits. Verify actual viewport intersection before any test action that scrolls. |
| QA-49 · Medium | [Hold the first inspection response](tests/qa_web_inspection.py#L173). The button remains idle and enabled. A second click invokes a second remote check. The [handler](source/web/assets/app.js#L658) ignores superseded replies but gives no indication that work is underway. Live playlist checks took over six seconds. | Give immediate, accessible feedback. Keep one active lookup per unchanged URL, allow retry after failure and preserve QA-5 protection when the user edits the URL. |
| QA-50 · Medium | [Make the reachability check return false](tests/qa_web_inspection.py#L148). The [service](source/application/url_inspection_service.py#L63) returns HTTP 200 through the API with no fetched info and no error string. The UI displays [“Preview ready” alongside “Not reachable”](docs/qa/inspection/unreachable.png). | Use reachability and fetched-info flags when deciding whether a preview exists. Provide accurate failed or unavailable feedback and allow retry. Preserve local eligibility for Start while inspection remains optional. |

No automatic download was submitted. The repeated checks in QA-49 concern metadata requests only. No application edits were made.

## Independent QA · WEB-03a · 2026-12-26

**Conditional acceptance.** The new form, asset handling, readiness checks and WEB-01 regression cases passed on the tested paths at `68e8316a947284fbae826ea8fb4bb5899277dd1c`. Keep the polling focus requirement open for QA-47. The [Linux test matrix](QA_SMOKE.md) and [native Windows results](QA_WINDOWS.md) document coverage on `qa/web-03-acceptance`. No application changes.

### QA-47 · Medium · an older history poll hides a newly accepted job and drops keyboard focus

Run `python -m unittest tests.qa_web_readiness.Readiness.test_older_poll_after_start_keeps_focused_job -v`. The [probe](tests/qa_web_readiness.py#L227) holds the real empty GET /api/jobs reply. Start a job, let its newer refresh populate the list and details, focus the new card and then release the older response. The list reads “No jobs yet.” The card and detail disappear and the active element loses its job ID. A later poll restores the card. The acceptance banner still shows the ID, the stored job survives and the recording runner was called exactly once.

**Reproduced on Linux and native Windows.** The same probe failed on pre-WEB-03a `846af2c` on Linux. Ordinary polling retained field, card and summary focus. [refreshJobs](source/web/assets/app.js#L587) can apply stale history before it checks the focused card. Track request order across interval, manual and post-submit refreshes. Discard superseded list and detail replies before changing selection or focus. Verify that a stale empty list cannot replace the accepted job and that newer legitimate empty histories still render.

- **QA-17 verified fixed.** Removing either executable independently from the Linux server PATH identified only the missing tool. Restoring it and retrying worked. Both platforms passed the focused FFprobe test.
- **QA-40 through QA-42 verified.** Delayed Save, failure and retry, custom identities, malformed formats, cancellation, confirmation and two-tab conflicts passed. Native file contention, read-only and open-handle retry checks passed.
- **QA-39 remains an accepted limitation.** The owner accepted only the external rename after validation and before publication. This supersedes the earlier open status below. The unmodified diagnostic still fails as expected. Conflicts during staging remain protected.

This assessment covers WEB-03a. The separate release risks QA-37 and QA-43 from earlier QA branches were outside this pass.

## CLI regression and WEB-01 decision · 2026-12-25

**Decision recorded by request of the project owner.** QA-39 is an **accepted limitation** and no longer blocks WEB-01. An external program that bypasses the lock can still lose an edit made after the last revision check and before replacement. Keep the [user warning](README_WebUI.md#api-routes) and deterministic probe. Only this precise interval is accepted. Earlier changes during staging and conflicting writes from participating clients must still be protected. QA-40 through QA-42 passed on Linux and [native Windows](QA_WINDOWS.md). The Windows run used a reduced token with high integrity. A fresh standard user profile remains unverified.

**Hold the broader release for QA-43 and QA-37.** The CLI can overwrite an unintended preset, and an in-place media replacement can still receive stale tags. The QA-39 decision does not extend to either. Linux tests used `846af2c` with application code from `d2b625d841c5c0dcc4fcc170cf019525dc2ea5dd`. All four CLI issues reproduced on native Windows at `f962261` and on Linux before WEB-01 at `8cfc60a`. [Full test results](QA_SMOKE.md).

Run `python -m unittest tests.qa_cli_surface -v` on `qa/cli-regression` with FFmpeg, FFprobe, pytubefix and loopback access. The [subprocess cases](tests/qa_cli_surface.py) supply disposable copies and local streams. **Avoid manual CLI saves to slots 0 and 1 in working configurations.**

| Priority | Finding and reproduction | Acceptance for Dev |
|---|---|---|
| QA-43 · High | [Numeric destinations](tests/qa_cli_surface.py#L91). On successful info commands `-sc 0` writes nothing, `-sc 1` overwrites the default, and `-lp 2 -sc 1` overwrites slot 2. All exit 0. [Resolution](source/application/session_config_service.py#L217) tests boolean aliases before digits. | Honor the advertised custom slots 0–9. Change only the selected destination, preserve existing valid identity and unrelated keys, and leave the loaded source and default byte-identical where distinct. Check explicit true and false separately. |
| QA-44 · Medium | [Failed Save](tests/qa_cli_surface.py#L128). `-sc bad`, an unwritable destination represented by a directory, or malformed JSON logs a save error while `--info` succeeds and the process exits 0. The malformed file survives. [Save](source/cli/cli_command.py#L363) does not propagate failure. | Return nonzero when an explicitly requested save fails, even if the primary operation succeeds. Exercise both single and batch exit handling. Keep the successful operation and the failed save distinguishable. |
| QA-45 · Medium | [Apostrophe in argv](tests/qa_cli_surface.py#L141). Passing `O'Brien Music` as one output argument produces an argparse error and exit 2. The [entry point](source/yt_ripper.py#L44) re-quotes argv before [non-POSIX splitting](source/cli/interactive_prompt.py#L64). | Preserve literal argument boundaries in command mode. Download and decode at the requested path. Retain interactive support for quoted paths and Windows backslashes. |
| QA-46 · Medium | [Interactive quoting](tests/qa_cli_surface.py#L147). In loop mode enter `"unfinished`, then `--help` and `exit`. A `ValueError` traceback ends the session before Help. [Parsing](source/cli/cli_command.py#L298) handles argparse exits only. | Report the invalid line and return to the prompt with session options intact. Help and Exit should still work. |

QA-44 uses the QA expectation that automation can detect failure of an explicit save. The CLI currently has no separate save status contract. The previous sections retain their original assessments for traceability.

## Independent QA · WEB-01 retest · 2026-12-25

**Accept QA-40, QA-41 and QA-42 on Linux.** Tested `d2b625d841c5c0dcc4fcc170cf019525dc2ea5dd`. The [smoke log](QA_SMOKE.md) records all seven suites and four additional checks on `qa/web-01-retest`. No new failures surfaced.

1. **QA-39 · accepted limitation.** Run `python -m unittest tests.qa_web_acceptance.WebAcceptance.test_noncooperating_editor_before_publication -v`. The probe forces a real external replacement after [the last revision check](source/utility/preferences.py#L176) and before [the staged rename](source/utility/atomic_json.py). PUT returned 200 and discarded the other writer's bytes. The original assertion for 409 and intact external bytes remains visible as a diagnostic. An earlier edit during staging was protected, as were competing tabs and processes using the preset service.
2. **Native Windows · retested.** [The Windows run](QA_WINDOWS.md) passed 10/10 contention trials, read-only and open-handle preservation, and replacement retry. Both link tests passed separately with the original host token.

| ID | Independent disposition |
|---|---|
| QA-40 | **Verified fixed.** Later explicit toggles and Autotag-only changes survived. Two Start requests bracketing the held reply used identical later options through execution. A successful Save advanced the revision. A failed Save kept the previous revision and the edits for retry. |
| QA-41 | **Verified fixed.** In both custom slots all six invalid identities required confirmation and used the destination ID on repair. Three valid strings survived unchanged, including a Unicode name. |
| QA-42 | **Verified fixed.** Unsupported formats triggered warnings and confirmation. Cancel kept the file and draft. Confirmed M4A persisted through browser reload with the identity and extra field intact. |

The documented symbolic-link behavior passed. Legacy reads followed the link. Named preset access and writes refused it. Earlier media findings were outside this retest. The entries below describe prior revisions.

## Independent QA · WEB-01 combined · 2026-12-23

**Hold unconditional WEB-01 acceptance.** Tested `bugfix/web-preset-saves` at `59f9943482e757908a458acb5057150393f303ef`, including WEB-01A. All seven requested suites passed on Linux. Two independent processes and two real browser tabs respected revision conflicts. The P0 external-editor guarantee has a documented exception, reproduced as QA-39. The P1 delayed-save requirement also has a reproducible failure under QA-40. See [the smoke log](QA_SMOKE.md) for the complete matrix.

**QA-5 verified fixed.** Slow local and remote successes and failures no longer invalidated the current preview or Start after A → B → A. The previous QA-37 release hold and QA-38 report conflict are separate from WEB-01. Neither was retested in this pass.

### QA-39 · P0 · external edit after the last check can be lost

[Reproduce the final interval](tests/qa_web_acceptance.py#L211) by replacing slot 0 from an independent editor immediately before the staged file's real rename. The HTTP PUT returned 200 and discarded the editor's bytes. [Revision validation](source/utility/preferences.py#L176) has already finished when [publication](source/utility/atomic_json.py) runs. This is the exception documented in [the API guide](README_WebUI.md#api-routes). The timing is forced. No ordinary two-tab loss was observed.

The control [during serialization](tests/qa_web_acceptance.py#L250) returned 409, preserved the editor's bytes, kept the draft dirty and allowed Save As. Cooperating writers also produced exactly one winner. Decide whether WEB-01 requires protection against noncooperating editors through the final replacement. If it does, investigate a publication strategy that preserves the displaced version for conflict handling. A further preflight check alone leaves another interval. If the narrower guarantee is accepted, keep the limitation explicit in release guidance.

### QA-40 · P1 · delayed Save reverses a later Save results edit

[Hold a real PUT response](tests/qa_web_acceptance.py#L126) after enabling Autotag with Save results initially off. While waiting, disable Autotag, explicitly check and uncheck Save results, then release the response. The checkbox turns on and the next POST /api/jobs accepts `save_results=true`. The later directory edit survives. [The merge](source/web/html_shell.py#L1786) uses equality with submitted values to infer that a field was untouched. Track edits since submission, including changes back to the original value and the dependency between Autotag and Save results. Keep the saved snapshot as baseline. Both the checkbox and next job must retain the user's latest choice.

### QA-41 and QA-42 · P1 · malformed custom presets

| ID | Reproduction and acceptance |
|---|---|
| QA-41 | [Repair slot 1](tests/qa_web_acceptance.py#L230) containing `current_preset: null`. A warning and confirmation appear, and the correct file is written. Its saved identity becomes `default`. [Save logic](source/application/preset_service.py#L63) preserves the normalized fallback whenever the key exists. Preserve a valid identity. For an invalid one, use the destination catalog ID, consistent with a newly initialized slot. This fallback expectation needs product confirmation if a different repair rule is intended. |
| QA-42 | [API](tests/qa_web_acceptance.py#L240) and [browser](tests/qa_web_acceptance.py#L307) with `preferred_format` set to unsupported `flac`. GET returns no warning or confirmation requirement. The UI initially requires an output choice. Selecting M4A then saves over the original without confirmation, and a valid PUT draft is accepted directly. Treat unsupported stored formats consistently with [other invalid fields](source/application/session_config_service.py#L56). Keep valid but conflicting output choices distinguishable. This expectation applies the damaged-preset rule to invalid field values as well as invalid JSON. |

### Retest

Run `python -m unittest tests.qa_web_acceptance -v` separately. Native Windows verification remains open. Run the cross-process, read-only and open-handle cases on Windows with an ordinary user, then repeat the injected replacement failure and successful retry in `tests.qa_web_presets`. No application changes, merge or publication were made by QA.

## Independent QA · 2026-12-23 · `a89fdd0`

**Recommend HOLD for QA-37.** QA-29 through QA-36 passed their original reproductions on `task/tagging-integrity` at `a89fdd009ef5cbbec3b15143e57c3bd6d255c3cd`. The two additional failures below require an external edit or an ambiguous report. Ordinary downloads, same-path replacements by rename, concurrent duplicate tagging and normal report recovery passed. See [the latest smoke log](QA_SMOKE.md) for all suites, live measurements and coverage limits. This assessment supersedes earlier recommendations.

### QA-37 · High · concurrent in-place copy can receive the previous recording's tags

Reproduce with [test_in_place_copy_during_tagging](tests/qa_tagging_integrity.py#L143). Start with an automatically queued MP3 and a different two-second MP3 with title Mine. Copy the latter over the destination with `shutil.copyfile`, which preserves the destination inode. The test synchronizes this external edit at two points around the real Mutagen call.

- **Control** — Copying before the worker processes the package is safe. The old digest fails, the new bytes survive and automatic reuse is refused. Replacing the path by rename during the write also passed the original QA-29 tests.
- **Immediately before writing** — After the [worker's input digest check](source/autotagging/runtime_tagging/worker.py#L403), an in-place copy changes the bytes behind the verified handle. The writer changes the replacement's title immediately.
- **Immediately after writing** — The replacement initially retains Mine. [The output digest](source/autotagging/runtime_tagging/worker.py#L420) binds the copied recording to the original URL. Repeating the original download succeeds and changes the title.

The directory lock coordinates cooperating processes. A separate copier can change contents while the descriptor still identifies the same file. Investigate editing a private verified copy and checking the original again before publishing. Derive the new receipt from the worker's own output. Verify the replacement stays byte-identical in both tests and a subsequent automatic download cannot reuse it. Keep the existing rename and duplicate tests passing. The forced timing demonstrates a possible race, with no frequency estimate for real users.

### QA-38 · Medium · report replay silently drops a conflicting row

Reproduce with [test_retry_rejects_ambiguous_duplicate_job_id](tests/qa_tagging_integrity.py#L79). Make a web report read-only during tagging, restore permissions and insert a conflicting row before the original, using the same nonempty job ID and a different video URL. Run `retry-run --job-id`. The command exits 0 and two rows become one. [Report indexing](source/autotagging/runtime_tagging/results_report.py#L120) collapses the rows before replay checks the surviving identity.

With the conflicting row last, the same retry safely exited 1 and preserved both rows. Reject ambiguous nonempty job IDs before indexing any existing report. Preserve the bytes, retain the retry marker and exit nonzero for both orders. Keep repeated untagged playlist occurrences valid. QA deliberately introduced the duplicate ID to model a merged or edited CSV. No application-generated duplicate ID was observed.

### Retest scope for development

```bash
python -m unittest -v tests.qa_tagging_integrity.Integrity.test_in_place_copy_during_tagging
python -m unittest -v tests.qa_tagging_integrity.Integrity.test_retry_rejects_ambiguous_duplicate_job_id
python -m unittest tests.qa_tagging_integrity -v
python -m unittest tests.qa_release_retest -v
```

The eight older findings QA-2 through QA-6, QA-11, QA-15 and QA-17 still reproduce. Successful live MusicBrainz enrichment remains unverified. Keep native Windows observations in [QA_WINDOWS.md](QA_WINDOWS.md).

## Developer retest · 2026-12-23 · task/tagging-integrity

**HOLD pending independent retest.** The application revision is `89d387185c182186d7c1df3234b35be5be362ffc`, based on `qa/release-blocker-retest` at `66548fcdbbd1777da9f6636070674f505b72988f`. Commit `cc06dc4` addresses QA-29 through QA-32. Commit `89d3871` addresses QA-33 through QA-36. All eight reproduced before editing and passed developer checks. The [smoke log](QA_SMOKE.md) includes test counts and timing.

For the next independent pass, run `python -m unittest tests.qa_release_retest -v` separately from discovery. Use disposable storage, loopback access and a non-root account. Prioritize both media swaps and both replacement CSV schemas. Also check a mixed session retry, recovery after retention, duplicate MP3 and M4A writes, and interrupted writes with and without a matching saved outcome. Check the visible reason for skipped and review states in Chromium. Compare package preparation timing separately from transfer, decoding and enrichment.

Earlier findings QA-2 through QA-6, QA-11, QA-15 and QA-17 remain open. Native Windows verification remains separate.

## Independent QA · 2026-12-22 · `4ac3b3a`

**HOLD for QA-29 and QA-30.** The original QA-18 through QA-28 reproductions all pass at `task/qa-release-blockers` commit `4ac3b3af9288bf0bd6d2af467b367dc5e3801b22`. The two data loss cases below involve replacements at later points in the workflow. [The independent smoke log](QA_SMOKE.md) supersedes the earlier release assessments. New IDs describe observations at this revision without assuming when they first appeared.

Run `python -m unittest tests.qa_release_retest -v` separately from discovery. To isolate one method, run `python -m unittest -v tests.qa_release_retest.ReleaseRetest.test_retry_preserves_replacement_csv` with the desired method name from [the new suite](tests/qa_release_retest.py). The HTTP and restart cases need loopback access. The permission cases use a non-root POSIX account.

### High priority · prevent data loss

**QA-29 · Metadata written to a replacement during worker processing.** In `test_replace_during_tagging`, the recording changes after the [worker's digest comparison](source/autotagging/runtime_tagging/worker.py#L388). In one interleaving, replacing the MP3 just before the real writer opens it overwrites the new owner's title immediately. In the other, replacing it after the writer returns but before the digest refresh binds the new recording to the old URL. The next duplicate download is accepted and changes the title. Both probes use controlled timing, real files, Mutagen and the normal queue.

Keep the verified recording, the write and the post-write identity tied to the same file. A pathname can refer to another file after validation. Ensure the worker cannot refresh identity for a replacement. Check both interleavings, preserve the replacement byte-for-byte, and retain legitimate duplicate handling. QA-18's missing-digest guard and the pre-processing replacement check both passed.

**QA-30 · Report-only retry overwrites an unrelated CSV.** In `test_retry_preserves_replacement_csv`, make the original results CSV read-only while tagging, then replace it with a writable catalogue CSV. Run the documented `retry-run --job-id` command. [The report editor](source/autotagging/runtime_tagging/results_report.py#L93) accepts the other schema and publishes a normalized results file. The catalogue columns and values disappear. Atomic replacement protects against a failed write but still commits the wrong content here.

Validate report identity and schema before merging into an existing file. Preserve unrelated contents, keep the retry actionable and return a failure. Include an unrelated valid results CSV in follow-up tests. Preserve worker-first creation for a new report and existing concurrent writer guarantees.

### Medium priority · recovery and accurate outcomes

| ID and failing method | Observed behavior and acceptance check |
|---|---|
| QA-31 · `test_retry_while_still_read_only_fails_in_shell` | [retry-run](source/autotagging/standalone/app.py#L239) exits 0 with final_state failed and a marker still in failed. Propagate a failed retry to the shell, including mixed results. The same command succeeded after restoring permissions. |
| QA-32 · `test_report_retry_after_done_retention` | [Retention](source/autotagging/runtime_tagging/worker.py#L419) prunes the done package after seven days while its report-only marker can live for 30. Simulating eight days leaves a retry without the required payload and a blank CSV state. Retain the dependency or store enough immutable report data for independent replay. |
| QA-33 · `test_skipped_legacy_item_has_visible_review_status` | [Job Detail](source/application/download_job_service.py#L155) displays the queue folder. A legacy package requiring review and all 18 skipped live packages appeared as “Tagging done”. Surface the stored outcome and review reason, keeping download completion separate. |
| QA-34 · `test_identical_playlist_entries_share_tag_outcome` | Two occurrences of the same URL with explicit music metadata have two successful downloads and two report rows. The first write changes the digest, so the second package fails as changed media. Share or reconcile the verified result for identical occurrences without weakening protection for different URLs, manual edits or replacements. |
| QA-35 · `test_interruption_after_tag_write_before_queue_save` | Interrupt after the worker writes the title and refreshes identity, before it saves the written state. Restart preserves the updated media but marks the job failed with “Media changed since download”. Persist enough evidence to reconcile the outcome, or explicitly require review when ambiguous. Never blindly repeat the write. |
| QA-36 · `test_optional_caption_timeout_keeps_explicit_music_metadata` | A [source snapshot](source/autotagging/runtime_tagging/package_builder.py#L105) reads captions synchronously. An optional timeout drops the whole package even with explicit artist and song data. The live CLI also paused after media verification. Bound optional lookups, retain available fields, and allow the remaining playlist and report to finish. |

**Earlier findings.** QA-2 through QA-6, QA-11, QA-15 and QA-17 still reproduce. QA-19, QA-20, QA-21, QA-23, QA-25, QA-26, QA-27 and QA-28 are verified for their reported scenarios. QA-18 is verified for legacy write safety. QA-22 and QA-24 are partially resolved across the expanded recovery scenarios. The live MusicBrainz success path remains blocked. [Native Windows QA](QA_WINDOWS.md) remains separate.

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
