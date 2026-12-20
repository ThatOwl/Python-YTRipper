# Smoke test log

Tested 2026-12-20 on `feature/web-gui-v1-foundation`. Started at `90e87b0` with local Web UI documentation edits. The branch advanced to `a1efafa` during the run. The follow-up included the working-tree installer, launcher and installer test changes. I compared the tested source, launchers, microtools and tests to the workspace at the end. No application changes were needed for the probes.

**Recommendation — fix QA-1 before release.** After a failed transfer the same command can exit successfully with no playable file. The ordinary suite passed 148/148, plus 5 CLI subprocess tests. The 10 additional opt-in probes passed 4 and reproduced the 6 issues below.

## Open findings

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

## Run log

| Scenario and reason | Expected | Observed |
|---|---|---|
| CLI help, malformed URL `bad`, `-f missing.txt` — check startup and error handling | Usage or specific error, nonzero on invalid input | Pass. Invalid cases both exited 1. |
| `./start_w_args.sh "$URL" -i` — isolate metadata from media transfer | Title, duration, stream list, no download | Pass. Blender, 635 s, up to 2160p60 and 160 kbps Opus. |
| CLI audio `-a true -a3 true -au 48k -o audio -sr true --prepare-tagging true -at false` — exercise stream choice and conversion | Select 48 kbps and produce MP3 | First run selected itag 139, then HTTP 403, exit 1. Left empty M4A. See QA-1. |
| Repeat in `-o "new audio"` — isolate transfer errors and test spaces in paths | Playable MP3 and pending package | Pass. Exit 0, 48,000 bit/s MP3, 634.72 s with MJPEG artwork. Full FFmpeg decode succeeded. |
| Interactive `--loop`, enter `--help` and `q` — check prompt recovery | Usage then clean exit | Pass via piped input, exit 0. Bare `help` inside the loop was treated as a URL. Five CLI subprocess tests also passed. |
| TXT batch with `param: -a false -q high`, `bad` and the live URL on separate lines, CLI `-a true -a3 true -at true -sr true -o "new audio"` — check precedence, duplicates and reporting | Ignore bad line, reuse MP3, start worker, save one row | Pass for processing. One skipped line, one success. Reporting caveat — CSV says downloaded even though CLI skipped the existing MP3. |
| Standalone `status`, then `run --idle-timeout 1 --poll-interval 0.1` for two prepared packages, plus batch worker — check queue and conservative writes | Pending packages reach terminal state, weak guesses never overwrite metadata | Both preparation jobs reached done. Batch worker skipped unsafe title split at 0.6 confidence and updated CSV. Live MusicBrainz returned HTTP 503, so successful live enrichment remains unverified. |
| Synthetic two-item playlist — test partial failure and automatic writes without changing user files | Missing audio fails, second converts and tags from explicit metadata | Pass. Mocked playlist and stream transport, generated AAC tone, actual FFmpeg conversion and worker. Mutagen read Studio / Tone from the MP3 and full decode passed. No live playlist transfer attempted. |
| Controlled selection matrix — check defaults and fallbacks | Numeric ordering, bitrate priority, quality aliases, unavailable FPS fallback and clear errors for empty lists | Pass for these cases. See QA-2, QA-3, QA-4 and QA-6 for exceptions. |
| Web launch with `YTRIPPER_WEB_UPDATE=0 YTRIPPER_WEB_OPEN_BROWSER=0 YTRIPPER_WEB_PORT=18651 ./start_web_ui.sh` — check manual startup and refresh | Reachable on loopback, health checks succeed | Pass. Chromium loaded the page, Refresh Health showed 5/5. Dark theme survived reload. |
| Load Data Saver, set output folder, 144p and 48k, disable autotag, apply and save — check preset edits | Start at 720p/30, save edits to default config | Pass. Verified JSON on disk and fields after reload. |
| Enter `bad`, a playlist-shaped URL and the live video — check validation | Block invalid job submission, identify both valid shapes | Pass. Start Job disabled for invalid text, enabled for playlist and video. |
| Inspect live URL, start job, edit URL to `bad` — check stale state and background work | Inspection request succeeds, editing disables start, original job still finishes | Pass for HTTP response and job flow. Inspection POST returned 200. Edited field showed Validate. |
| Open job after reload — check that success corresponds to playable media | Detail includes output, status and events. File matches requested streams | Pass. 1/1 completed, created/started/completed events. Selected 160 + 139. FFprobe showed 256×144 H.264 at 30 fps and AAC, about 635 s. Full FFmpeg decode succeeded. Page width was 375 px at a 375 px viewport. |
| Restart server and inspect again, then change to unavailable ID — verify persistence and error detail | Prior job and config survive, old preview marked stale, failed job explains why | Pass. History and 144p/48k persisted. Inspector showed Blender, 635 s, reachable, one item. Changing URL after inspection showed Stale preview. Failed item included unavailable error and job_failed event. QA-5 covers changing input before inspection finishes. |
| Local tag scan and write — protect existing metadata | Suggest untagged MP3 only, write reviewed values in place | Pass. Two 2-second FFmpeg tones, one pre-tagged. `./start_autotagger_w_args.sh scan-dir --directory music --no-enrich --report-csv review.csv` skipped one and proposed one. `apply-csv --csv review.csv` wrote one. FFprobe confirmed artist Example Artist, title Example Song and album music. |
