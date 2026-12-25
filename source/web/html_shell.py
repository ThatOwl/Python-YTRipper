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
    <header>
      <h1>
        <svg class="logo" aria-hidden="true" viewBox="0 0 36 36">
          <rect width="36" height="36" rx="10" fill="currentColor"/>
          <path d="M13 8v14l12-7zM10 26h16" fill="var(--on-accent)" stroke="var(--on-accent)" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
        </svg>
        Python-YTRipper
      </h1>
      <button id="diagnostics-btn" aria-controls="diagnostics" aria-expanded="false" class="quiet" type="button">
        <span id="health-summary">Checking app...</span> · Diagnostics
      </button>
      <button id="theme-toggle-btn" class="quiet" type="button" aria-pressed="false">Dark Mode</button>
    </header>
    <div id="health-warning" role="status" class="action-banner fail" hidden></div>
    <section id="diagnostics" class="panel stack" hidden>
      <div class="toolbar">
        <h2>Application health</h2>
        <button id="health-refresh-btn" class="secondary" type="button">Refresh health</button>
        <span id="health-checked-at" class="note"></span>
      </div>
      <div id="health-output" class="health-list"></div>
    </section>

    <div class="control-grid">
      <section class="panel stack">
        <h2>New download</h2>
        <div>
          <label for="url">YouTube URL</label>
          <input id="url" disabled type="url" aria-describedby="url-status" placeholder="Paste a video or playlist link" />
          <div id="url-status" class="pill" role="status">Links are checked locally as you type.</div>
        </div>
        <div class="destination-row">
          <div>
            <label for="output-select">Output</label>
            <select id="output-select" disabled>
              <option value="" disabled>Choose an output</option>
              __CHOICES__
            </select>
          </div>
          <div>
            <label for="download-dir">Download directory</label>
            <input id="download-dir" disabled spellcheck="false" placeholder="~/Downloads/RipperDownloads" />
          </div>
        </div>
        <div id="draft-effects" class="field-note"></div>
        <div class="toolbar actions">
          <button id="download-btn" type="button" disabled>
            <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>
            </svg>
            Start download
          </button>
          <button id="inspect-btn" class="secondary" type="button" disabled>Inspect URL</button>
          <button id="readiness-btn" class="secondary" type="button" aria-describedby="readiness-status" disabled>Check readiness</button>
        </div>
        <div id="readiness-status" class="action-banner" role="status">Optional readiness check verifies tools and write access. It creates missing folders.</div>
        <div id="start-status" role="status" class="action-banner">Loading settings...</div>
        <button id="retry-config" type="button" class="secondary" hidden>Retry loading settings</button>
        <button id="refresh-jobs" type="button" class="secondary" hidden>Refresh history</button>
        <div id="action-output" role="status" class="action-banner" hidden></div>
        <div class="toggles-grid">
          <label><input id="autotag" type="checkbox" /> Autotag</label>
          <label><input id="save-results" type="checkbox" /> Save results</label>
        </div>
        <details id="advanced">
          <summary>Additional settings</summary>
          <div class="field-grid">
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
            <label><input id="no-dir-date" type="checkbox" /> Omit date from playlist folder</label>
          </div>
        </details>
        <details id="inspector">
          <summary>Inspection details</summary>
          <div id="inspect-state" class="subtle-card">
            <div class="subtle-card-head">
              <div class="subtle-card-title">Inspection Guidance</div>
              <span id="inspect-state-pill" class="job-badge queued">Waiting</span>
            </div>
            <div id="inspect-state-body" class="subtle-card-body">
              Local validation runs automatically after a short pause. Inspect URL performs the deeper preview step.
            </div>
            <div id="inspect-state-meta" class="subtle-card-meta">
              Inspecting the URL is optional.
            </div>
          </div>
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
        </details>
      </section>

      <section class="panel stack">
        <h2>Presets</h2>
        <div>
          <label for="preset-select">Load in this tab</label>
          <select id="preset-select" disabled></select>
          <div id="config-source-banner" class="action-banner">Loading source...</div>
        </div>
        <div>
          <label for="save-target">Save to</label>
          <select id="save-target" disabled></select>
          <div id="config-sync-banner" class="action-banner">Checking save target...</div>
        </div>
        <details id="preset-differences" hidden>
          <summary>Compare loaded settings with the save target</summary>
          <div class="field-note" style="white-space:pre-wrap;overflow-wrap:anywhere"></div>
        </details>
        <div class="toolbar">
          <button id="save-config-btn" class="secondary" type="button" disabled>Save preset</button>
          <button id="reload-preset" class="secondary" type="button" disabled>Reload from disk</button>
        </div>
        <div id="preset-status" class="action-banner" role="status" hidden></div>
        <div id="config-form-note" class="field-note">Loading settings...</div>
        <div class="session">
          <button id="apply-session-btn" class="quiet" type="button" disabled>Apply to shared session</button>
          <p class="note">Sets defaults for new tabs and legacy jobs. No file is written.</p>
        </div>
      </section>
    </div>

    <div class="workspace-grid">
      <section class="panel stack">
        <h2>Jobs</h2>
        <div id="history-warning" role="status" class="action-banner fail" hidden></div>
        <div id="jobs-output" class="jobs-list"><div class="status">No jobs yet.</div></div>
      </section>
      <section class="panel stack">
        <h2>Job details</h2>
        <div id="job-detail-output" class="status">Select a job to inspect its items and events.</div>
      </section>
    </div>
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
