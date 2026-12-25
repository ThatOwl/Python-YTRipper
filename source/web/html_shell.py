from __future__ import annotations

import json
from pathlib import Path

from .output_choices import OUTPUT_CHOICES


ASSET_DIR = Path(__file__).with_name("assets")
ASSET_TYPES = {
    "app.css": "text/css",
    "app.js": "text/javascript",
    "ui.js": "text/javascript",
    "draft.js": "text/javascript",
    "presets.js": "text/javascript",
}


def render_index_html() -> str:
    page = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Python-YTRipper Web UI</title>
  <link id="app-style" rel="stylesheet" href="/assets/app.css">
</head>
<body>
  <main>
    <div id="startup-error" role="alert" hidden>Could not load the Web UI files. Reload the page or restart the updated server.</div>
    <section class="hero">
      <div class="hero-topbar">
        <div class="hero-copy">
          <h1>Python-YTRipper Web UI</h1>
          <p>
            This is the first working web shell for the downloader. It is intentionally simple:
            inspect a video or playlist URL, choose settings for this tab, start a job, and watch the job list grow.
          </p>
        </div>
        <button id="theme-toggle-btn" class="secondary inline-button" type="button" aria-pressed="false">Dark Mode</button>
      </div>
    </section>

    <section class="panel health-grid">
      <div class="health-topbar">
        <div class="health-summary-stack">
          <h2>Health & Status</h2>
          <div id="health-summary" class="health-summary">Checking backend health...</div>
        </div>
        <div class="health-controls">
          <button id="health-refresh-btn" class="secondary inline-button" type="button">Refresh Health</button>
          <div id="health-checked-at" class="health-meta">No health check completed yet.</div>
        </div>
      </div>
      <div class="health-reference">Paths are shown for reference only. Browser-side folder opening stays deferred for now.</div>
      <div id="health-output" class="health-list">
        <div class="status">Checking backend health...</div>
      </div>
    </section>

    <section class="control-grid">
      <div class="panel stack">
        <h2>Download</h2>
        <label for="url">YouTube URL</label>
        <input id="url" disabled placeholder="https://www.youtube.com/watch?v=..." />
        <div id="url-status" class="pill">Paste a video or playlist URL to validate it locally.</div>
        <div class="row">
          <button id="inspect-btn" class="secondary" type="button" disabled>Inspect URL</button>
          <button id="download-btn" type="button" disabled>Start Job</button>
        </div>
        <div id="draft-effects" class="field-note" style="overflow-wrap:anywhere"></div>
        <div id="start-status" role="status" class="action-banner">Loading settings...</div>
        <button id="retry-config" type="button" class="secondary" hidden>Retry loading settings</button>
        <button id="refresh-jobs" type="button" class="secondary" hidden>Refresh history</button>
        <div id="inspect-state" class="subtle-card">
          <div class="subtle-card-head">
            <div class="subtle-card-title">Inspection Guidance</div>
            <span id="inspect-state-pill" class="job-badge queued">Waiting</span>
          </div>
          <div id="inspect-state-body" class="subtle-card-body">
            Local validation runs automatically after a short pause. Inspect URL performs the deeper preview step.
          </div>
          <div id="inspect-state-meta" class="subtle-card-meta">
            Start Job needs a supported locally validated URL. Inspection is recommended, not required.
          </div>
        </div>
        <div id="action-output" class="action-banner">Ready. Start with a valid YouTube video or playlist URL.</div>
        <p class="note">The current UI supports one top-level video or playlist URL per job. Batch/file workflows can follow later.</p>
      </div>

      <div class="panel stack">
        <h2>Settings for this tab</h2>
        <div id="config-source-banner" class="action-banner">Loading config source...</div>
        <div id="config-sync-banner" class="action-banner">Checking save target state...</div>
        <details id="preset-differences" hidden>
          <summary>Compare loaded settings with the save target</summary>
          <div class="field-note" style="white-space:pre-wrap;overflow-wrap:anywhere"></div>
        </details>
        <div>
          <label for="output-select">Output</label>
          <select id="output-select">
            <option value="" disabled>Choose an output to resolve conflicting settings</option>
            __CHOICES__
          </select>
        </div>
        <div class="toggles-grid">
          <label><input id="autotag" type="checkbox" /> Autotag</label>
          <label><input id="save-results" type="checkbox" /> Save results</label>
          <label><input id="no-dir-date" type="checkbox" /> Do not prefix playlist folder with date</label>
        </div>
        <div class="field-grid">
          <div>
            <label for="download-dir">Download directory</label>
            <input id="download-dir" placeholder="~/Downloads/RipperDownloads" />
          </div>
          <div>
            <label for="preset-select">Load preset in this tab</label>
            <select id="preset-select"></select>
            <div class="field-note">Loading replaces this draft only.</div>
          </div>
          <div>
            <label for="quality-select">Video quality</label>
            <select id="quality-select">
              <option value="">Best available</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>
          <div>
            <label for="audio-quality-select">Audio quality</label>
            <select id="audio-quality-select">
              <option value="">Best available</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>
          <div>
            <label for="resolution-select">Preferred resolution (may be exceeded)</label>
            <select id="resolution-select">
              <option value="">Best available</option>
              <option value="144p">144p</option>
              <option value="240p">240p</option>
              <option value="360p">360p</option>
              <option value="480p">480p</option>
              <option value="720p">720p</option>
              <option value="1080p">1080p</option>
              <option value="1440p">1440p</option>
              <option value="2160p">2160p</option>
            </select>
          </div>
          <div>
            <label for="abr-select">Audio bitrate</label>
            <select id="abr-select">
              <option value="">Best available</option>
              <option value="48k">48 kbps</option>
              <option value="50k">50 kbps</option>
              <option value="56k">56 kbps</option>
              <option value="64k">64 kbps</option>
              <option value="96k">96 kbps</option>
              <option value="128k">128 kbps</option>
              <option value="192k">192 kbps</option>
              <option value="256k">256 kbps</option>
              <option value="320k">320 kbps</option>
            </select>
          </div>
          <div>
            <label for="fps-select">Frame rate</label>
            <select id="fps-select">
              <option value="0">Any</option>
              <option value="30">Prefer 30 fps</option>
              <option value="60">Prefer 60 fps</option>
            </select>
            <div class="field-note">Applied only when video streams offer multiple frame-rate choices.</div>
          </div>
        </div>
        <div>
          <label for="save-target">Save to</label>
          <select id="save-target" disabled></select>
          <div class="field-note">Choose another target to save a copy. Apply changes shared defaults only.</div>
        </div>
        <div class="row">
          <button id="save-config-btn" type="button" disabled>Save preset</button>
          <button id="reload-preset" class="secondary" type="button" disabled>Reload from disk</button>
          <button id="apply-session-btn" class="secondary" type="button" disabled>Apply to shared session</button>
        </div>
        <div id="preset-status" class="action-banner" role="status" hidden></div>
        <div id="config-form-note" class="field-note">Loading session config...</div>
      </div>
    </section>

    <section class="workspace-grid">
      <div class="panel stack workspace-panel">
        <h2>Inspector</h2>
        <div class="inspector-shell">
          <div id="inspect-summary" class="inspector-summary">
            <strong>No inspection yet.</strong>
            <span>Inspect a URL to see a readable summary here before opening the raw payload.</span>
          </div>
          <div id="inspect-readable" class="inspector-readable">Quick facts and preview items will appear here after inspection.</div>
          <div class="inspector-raw">
            <details>
              <summary>Raw inspection payload</summary>
              <div id="inspect-output" class="status raw-output">No inspection yet.</div>
            </details>
          </div>
        </div>
      </div>
      <div class="panel stack workspace-panel">
        <h2>Jobs</h2>
        <div id="jobs-output" class="jobs-list">
          <div class="status">No jobs yet.</div>
        </div>
      </div>
    </section>

    <section class="panel stack detail-panel">
      <h2>Job Detail</h2>
      <div id="job-detail-output" class="status">Select a job to inspect its items and events.</div>
      <div class="note">
        V1 note: this detail view is intentionally simple and summary-focused. It is here to make playlist and failed-job inspection useful before the larger next iteration.
      </div>
    </section>
  </main>

  <script type="application/json" id="output-settings">__OUTPUT_SETTINGS__</script>
  <script type="module">
    try {
      if (!document.getElementById("app-style").sheet?.cssRules.length) throw new Error("Missing stylesheet");
      await import("/assets/app.js");
    } catch (error) {
      document.getElementById("startup-error").hidden = false;
      document.getElementById("download-btn").disabled = true;
      console.error(error);
    }
  </script>
</body>
</html>
"""
    choices = "".join(
        f'<option value="{key}">{label}</option>' for key, (label, _) in OUTPUT_CHOICES.items()
    )
    settings = {key: variants for key, (_, variants) in OUTPUT_CHOICES.items()}
    return page.replace("__CHOICES__", choices).replace("__OUTPUT_SETTINGS__", json.dumps(settings))
