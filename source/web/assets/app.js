import { api, setBanner, escapeHtml } from "./ui.js";
import { captureJob, captureOptions, draft, draftRevision, outputChoice } from "./draft.js";
import { initPresets, reading } from "./presets.js";

const urlInput = document.getElementById("url");
const urlStatus = document.getElementById("url-status");
const inspectButton = document.getElementById("inspect-btn");
const downloadButton = document.getElementById("download-btn");
const themeToggleButton = document.getElementById("theme-toggle-btn");
const actionOutput = document.getElementById("action-output");
const inspectSummary = document.getElementById("inspect-summary");
const inspectReadable = document.getElementById("inspect-readable");
const healthSummary = document.getElementById("health-summary");
const healthOutput = document.getElementById("health-output");
const healthRefreshButton = document.getElementById("health-refresh-btn");
const healthCheckedAt = document.getElementById("health-checked-at");
const inspectOutput = document.getElementById("inspect-output");
const jobsOutput = document.getElementById("jobs-output");
const jobDetailOutput = document.getElementById("job-detail-output");
const inspectState = document.getElementById("inspect-state");
const inspectStatePill = document.getElementById("inspect-state-pill");
const inspectStateBody = document.getElementById("inspect-state-body");
const inspectStateMeta = document.getElementById("inspect-state-meta");

const readinessButton = document.getElementById("readiness-btn");
const readinessStatus = document.getElementById("readiness-status");
const readinessHint = readinessStatus.textContent;
let checkedRevision = null;
let readiness = "unchecked";
const startStatus = document.getElementById("start-status");

const refreshHistory = document.getElementById("refresh-jobs");
const outputSelect = document.getElementById("output-select");

let submitting = false;
let acceptedMessage = "";
let inputGeneration = 0;
let inspectionGeneration = 0;
let selectedJobId = "";
let validationTimer = null;
let lastInspection = null;
const THEME_STORAGE_KEY = "python-ytripper-web-theme";
let currentUrlValidation = {
  url: "",
  valid: false,
  isPlaylist: false,
};

function loadStoredTheme() {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (stored === "dark" || stored === "light") {
      return stored;
    }
  } catch (error) {
    // Ignore localStorage failures and fall back to system preference.
  }
  return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

function applyTheme(theme) {
  const resolved = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = resolved;
  themeToggleButton.textContent = resolved === "dark" ? "Light Mode" : "Dark Mode";
  themeToggleButton.setAttribute("aria-pressed", resolved === "dark" ? "true" : "false");
}

function saveTheme(theme) {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch (error) {
    // Ignore localStorage failures and keep the in-memory theme only.
  }
}

function formatHealthDetails(details) {
  const entries = Object.entries(details || {});
  if (!entries.length) {
    return "";
  }
  return entries
    .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(", ") : value}`)
    .join(" | ");
}

function formatHealthName(name) {
  const names = {
    ffmpeg_binary: "FFmpeg binary",
    ffprobe_binary: "FFprobe binary",
    download_directory: "Download directory",
    config_directory: "Config directory",
    web_runtime_directory: "Web runtime directory",
    default_download_directory: "Saved default directory",
    python_dependencies: "Python dependencies",
  };
  return names[name] || String(name || "Health check").replaceAll("_", " ");
}

function renderHealthItemDetails(item) {
  const details = item.details || {};
  const blocks = [];
  const path = details.path ? `
    <div class="health-item-detail">
      <div class="health-detail-label">Path</div>
      <code class="health-path">${escapeHtml(details.path)}</code>
    </div>
  ` : "";
  if (path) {
    blocks.push(path);
  }

  if (Array.isArray(details.checked) && details.checked.length) {
    blocks.push(`
      <div class="health-item-detail">
        <div class="health-detail-label">Checked</div>
        <ul class="health-detail-list">
          ${details.checked.map(entry => `<li>${escapeHtml(entry)}</li>`).join("")}
        </ul>
      </div>
    `);
  }

  if (Array.isArray(details.missing) && details.missing.length) {
    blocks.push(`
      <div class="health-item-detail">
        <div class="health-detail-label">Missing</div>
        <ul class="health-detail-list">
          ${details.missing.map(entry => `<li>${escapeHtml(entry)}</li>`).join("")}
        </ul>
      </div>
    `);
  }

  if (details.error) {
    blocks.push(`
      <div class="health-item-detail">
        <div class="health-detail-label">Error</div>
        <span>${escapeHtml(details.error)}</span>
      </div>
    `);
  }

  if (!blocks.length) {
    const fallback = formatHealthDetails(details);
    return fallback ? `<div class="health-item-detail"><span>${escapeHtml(fallback)}</span></div>` : "";
  }

  return blocks.join("");
}

const diagnostics = document.getElementById("diagnostics");
const diagnosticsButton = document.getElementById("diagnostics-btn");
const healthWarning = document.getElementById("health-warning");
diagnosticsButton.addEventListener("click", () => {
  diagnostics.hidden = !diagnostics.hidden;
  diagnosticsButton.setAttribute("aria-expanded", String(!diagnostics.hidden));
});

function describeFailure(item) {
  const name = item.name ? formatHealthName(item.name) : "";
  return [name, item.details?.path, item.message, item.details?.error].filter(Boolean).join(" · ");
}

function renderHealth(payload) {
  const items = payload.items || [];
  const failures = items.filter(item => !item.ok);
  healthSummary.textContent = payload.ok ? "App checks passed" : "Check app";
  diagnosticsButton.classList.toggle("fail", !payload.ok);
  healthWarning.hidden = !!payload.ok;
  healthWarning.textContent = failures.map(describeFailure).join(" ") || "Health check incomplete. Open Diagnostics.";
  healthCheckedAt.textContent = `Last checked at ${new Date().toLocaleTimeString()}.`;

  healthOutput.innerHTML = items.map(item => {
    const itemClass = item.ok ? "ok" : "fail";
    const detailMarkup = renderHealthItemDetails(item);
    return `
      <div class="health-item ${itemClass}">
        <div class="health-item-head">
          <div class="health-item-title">${escapeHtml(formatHealthName(item.name || ""))}</div>
          <span class="job-badge ${item.ok ? "completed" : "failed"}">${item.ok ? "OK" : "Issue"}</span>
        </div>
        <div class="health-item-body">
          <span>${escapeHtml(item.message || "")}</span>
          ${detailMarkup}
        </div>
      </div>
    `;
  }).join("");
}

async function refreshHealth() {
  if (healthRefreshButton.ariaBusy === "true") return;
  healthRefreshButton.ariaBusy = "true";
  try {
    renderHealth(await api("/api/health"));
  } catch (error) {
    renderHealth({ ok: false, items: [{ message: `Health check failed. ${error.message} Retry in Diagnostics.` }] });
  } finally {
    healthRefreshButton.ariaBusy = "false";
  }
}

function setActionMessage(message, tone = "") {
  actionOutput.hidden = false;
  actionOutput.className = tone ? `action-banner ${tone}` : "action-banner";
  actionOutput.textContent = message;
}

function formatPathValue(value, fallback = "Not recorded for this job.") {
  return value
    ? `<span class="summary-value">${escapeHtml(value)}</span>`
    : `<span class="summary-value empty">${escapeHtml(fallback)}</span>`;
}

function formatSummaryRow(label, value, fallback = "Not recorded for this job.") {
  return `
    <div class="summary-row">
      <strong>${escapeHtml(label)}</strong>
      ${formatPathValue(value, fallback)}
    </div>
  `;
}

function renderInspectionSummary(payload) {
  const typeLabel = payload.is_playlist ? "Playlist" : "Video";
  const accessLabel = payload.remote_checked
    ? (payload.remotely_accessible ? "Reachable" : "Not reachable")
    : "Local-only check";
  const itemCountLabel = payload.item_count == null ? "Unknown" : String(payload.item_count);
  const summaryUrl = payload.url || payload.cleaned_url || payload.normalized_url || "";
  const checkedAtLabel = lastInspection?.url === summaryUrl
    ? lastInspection.checkedAtLabel
    : "";

  inspectSummary.innerHTML = `
    <strong>${escapeHtml(payload.title || "Inspection ready")}</strong>
    <span>${escapeHtml(typeLabel)} | ${escapeHtml(accessLabel)} | Items: ${escapeHtml(itemCountLabel)}</span>
    <span>${escapeHtml(payload.cleaned_url || payload.normalized_url || payload.url || "")}</span>
    ${checkedAtLabel ? `<span>Inspected at ${escapeHtml(checkedAtLabel)}</span>` : ""}
  `;
}

function cleanInspectionLine(line) {
  return String(line || "")
    .trim()
    .replace(/,$/, "")
    .replace(/^["']|["']$/g, "")
    .trim();
}

function buildInspectionPreview(payload) {
  const cleanedLines = (payload.info_lines || [])
    .map(cleanInspectionLine)
    .filter(Boolean);
  const previewItems = [];
  const extraLines = [];

  for (const line of cleanedLines) {
    if (/^videos:$/i.test(line)) {
      continue;
    }

    if (/^\d+\.\s+/.test(line)) {
      previewItems.push(line.replace(/^\d+\.\s+/, ""));
      continue;
    }

    if (/^(playlist title|number of videos):/i.test(line)) {
      continue;
    }

    extraLines.push(line);
  }

  return {
    previewItems,
    extraLines,
  };
}

function renderReadableInspection(payload) {
  const preview = buildInspectionPreview(payload);
  const checkedAtLabel = lastInspection?.url === (payload.url || payload.cleaned_url || payload.normalized_url || "")
    ? lastInspection.checkedAtLabel
    : "Just now";
  const facts = [
    { label: "Type", value: payload.is_playlist ? "Playlist" : "Video" },
    { label: "Access", value: payload.remote_checked ? (payload.remotely_accessible ? "Reachable" : "Not reachable") : "Local only" },
    { label: "Items", value: payload.item_count == null ? "Unknown" : String(payload.item_count) },
    { label: "Checked", value: checkedAtLabel },
  ];

  const previewMarkup = preview.previewItems.length
    ? `
      <div class="inspector-section">
        <div class="inspector-caption">${payload.is_playlist ? "Preview items" : "Preview details"}</div>
        <ol class="inspect-preview-list">
          ${preview.previewItems.slice(0, 6).map(item => `<li>${escapeHtml(item)}</li>`).join("")}
        </ol>
        ${payload.is_playlist && payload.item_count && payload.item_count > preview.previewItems.length
          ? `<div class="inspect-preview-note">Showing ${escapeHtml(String(Math.min(6, preview.previewItems.length)))} of ${escapeHtml(String(payload.item_count))} discovered entries in the preview.</div>`
          : ""}
      </div>
    `
    : "";

  const extraMarkup = preview.extraLines.length
    ? `
      <div class="inspector-section">
        <div class="inspector-caption">Additional info</div>
        <ul>
          ${preview.extraLines.map(line => `<li>${escapeHtml(line)}</li>`).join("")}
        </ul>
      </div>
    `
    : "";

  if (!previewMarkup && !extraMarkup) {
    inspectReadable.innerHTML = `
      <div class="inspector-section">
        <div class="inspector-caption">Quick scan</div>
        <div class="inspect-fact-grid">
          ${facts.map(fact => `
            <div class="inspect-fact">
              <div class="inspect-fact-label">${escapeHtml(fact.label)}</div>
              <div class="inspect-fact-value">${escapeHtml(fact.value)}</div>
            </div>
          `).join("")}
        </div>
        <div class="inspect-preview-note">No additional media info lines were returned yet.</div>
      </div>
    `;
    return;
  }

  inspectReadable.innerHTML = `
    <div class="inspector-section">
      <div class="inspector-caption">Quick scan</div>
      <div class="inspect-fact-grid">
        ${facts.map(fact => `
          <div class="inspect-fact">
            <div class="inspect-fact-label">${escapeHtml(fact.label)}</div>
            <div class="inspect-fact-value">${escapeHtml(fact.value)}</div>
          </div>
        `).join("")}
      </div>
    </div>
    ${previewMarkup}
    ${extraMarkup}
  `;
}

function setInspectionGuidance(statusClass, label, body, meta) {
  inspectState.className = `subtle-card ${statusClass || ""}`.trim();
  inspectStatePill.className = `job-badge ${statusClass || "queued"}`;
  inspectStatePill.textContent = label;
  inspectStateBody.textContent = body;
  inspectStateMeta.textContent = meta;
}

function refreshInspectionGuidance() {
  const currentUrl = urlInput.value.trim();
  if (!currentUrl) {
    setInspectionGuidance(
      "queued",
      "Waiting",
      "Local validation runs automatically after a short pause. Inspect URL performs the deeper preview step.",
      "Start download needs a supported locally validated URL. Inspection is recommended, not required."
    );
    return;
  }

  if (urlStatus.classList.contains("fail")) {
    setInspectionGuidance("failed", "Check URL", urlStatus.textContent, "Enter a YouTube video or playlist link.");
    return;
  }

  if (!currentUrlValidation.valid || currentUrlValidation.url !== currentUrl) {
    setInspectionGuidance(
      "validating",
      "Validate",
      "Wait for the local URL check to finish before inspecting or starting a job.",
      "The checkmark-style validation happens automatically after a short pause in typing."
    );
    return;
  }

  if (!lastInspection) {
    setInspectionGuidance(
      "partial",
      "Preview recommended",
      currentUrlValidation.isPlaylist
        ? "This playlist URL is locally valid. Inspect URL can fetch a title and rough item preview before download."
        : "This video URL is locally valid. Inspect URL can fetch a title and accessibility preview before download.",
      "Start also needs a destination and compatible output settings."
    );
    return;
  }

  if (lastInspection.error) {
    setInspectionGuidance(
      "failed",
      "Inspection issue",
      "The current URL matches the last inspected input, but the remote inspection reported a problem.",
      `Last inspected at ${lastInspection.checkedAtLabel}. You can retry Inspect URL or start anyway if local validation is enough for this run.`
    );
    return;
  }

  const itemLabel = lastInspection.itemCount == null
    ? "item count unknown"
    : `${lastInspection.itemCount} ${lastInspection.isPlaylist ? "items" : "item"}`;
  setInspectionGuidance(
    "completed",
    "Preview ready",
    lastInspection.title
      ? `Inspection matches the current URL: ${lastInspection.title}.`
      : "Inspection matches the current URL.",
    `Checked at ${lastInspection.checkedAtLabel}. ${lastInspection.isPlaylist ? "Playlist" : "Video"} preview loaded with ${itemLabel}.`
  );
}

function updateUrlControls() {
  const hasUrl = !!urlInput.value.trim();
  const sameUrl = currentUrlValidation.url === urlInput.value.trim();
  const canUseUrl = hasUrl && sameUrl && currentUrlValidation.valid;
  inspectButton.disabled = !canUseUrl;
  if (checkedRevision !== draftRevision) {
    checkedRevision = draftRevision;
    readiness = "unchecked";
    setBanner(readinessStatus, readinessHint);
  }
  const invalidDraft = reading === "source" || !draft || !outputChoice(draft) || !draft.default_download_directory.trim();
  readinessButton.disabled = invalidDraft || submitting || readiness === "checking";
  downloadButton.disabled = !canUseUrl || invalidDraft || submitting || refreshHistory.disabled ||
    readiness === "checking" || readiness === "failed";
  refreshInspectionGuidance();
}

readinessButton.addEventListener("click", async () => {
  const revision = draftRevision;
  readiness = "checking";
  setBanner(readinessStatus, "Checking tools, job storage and the download directory...");
  updateUrlControls();
  try {
    const report = await api("/api/readiness", {
      method: "POST",
      body: JSON.stringify(captureOptions())
    });
    if (revision !== draftRevision) return;
    const failures = report.items.filter(item => !item.ok);
    const destination = report.items.find(item => item.name === "download_directory");
    if (failures.length) throw new Error(failures.map(describeFailure).join(" "));
    if (!report.ok || !destination?.details?.path) throw new Error("Incomplete check response.");
    readiness = "passed";
    setBanner(readinessStatus,
      `FFmpeg, FFprobe and Python modules found. Write checks passed for job storage and ${destination.details.path}.`, "ok");
  } catch (error) {
    if (revision !== draftRevision) return;
    readiness = "failed";
    setBanner(readinessStatus, `${error.message} Edit settings or retry Check readiness.`, "fail");
  } finally {
    updateUrlControls();
  }
});

function renderUrlValidation(result, pending = false) {
  if (pending) {
    urlStatus.className = "pill warn";
    urlStatus.textContent = "Checking URL format...";
    updateUrlControls();
    return;
  }

  if (!result.url) {
    urlStatus.className = "pill";
    urlStatus.textContent = "Paste a video or playlist URL to validate it locally.";
    updateUrlControls();
    return;
  }

  if (!result.looks_like_youtube_url || result.supported === false) {
    urlStatus.className = "pill fail";
    urlStatus.textContent = "This does not look like a supported YouTube URL.";
    updateUrlControls();
    return;
  }

  urlStatus.className = "pill ok";
  urlStatus.textContent = result.is_playlist
    ? "Looks like a YouTube playlist URL."
    : "Looks like a YouTube video URL.";
  updateUrlControls();
}

async function validateUrlLocally(url, generation) {
  const result = await api("/api/url/inspect", {
    method: "POST",
    body: JSON.stringify({ url, remote_check: false, fetch_info: false })
  });

  if (generation !== inputGeneration || urlInput.value.trim() !== url) {
    return;
  }

  currentUrlValidation = {
    url,
    valid: !!result.looks_like_youtube_url && result.supported !== false,
    isPlaylist: !!result.is_playlist,
  };
  renderUrlValidation(result);
}

async function renderJobDetail(jobId) {
  selectedJobId = jobId;
  const detail = await api(`/api/jobs/${jobId}`);
  if (selectedJobId !== jobId) return;
  const summary = detail.summary || {};
  const items = detail.items || [];
  const events = detail.events || [];

  const itemMarkup = items.length
    ? `<ol class="detail-list">${items.map(item =>
        `<li>
          <strong>${item.success === true ? "OK" : item.success === false ? "Fail" : "Pending"} | ${escapeHtml(item.label || item.source_url || item.item_id)}</strong>
          <div class="detail-meta">Status: ${escapeHtml(item.status)}</div>
          ${item.tagging_status ? `<div class="detail-meta">Tagging ${escapeHtml(item.tagging_status)}</div>` : ""}
          ${item.tagging_reason ? `<div class="detail-meta">${escapeHtml(item.tagging_reason)}</div>` : ""}
          ${item.output_path ? `<div class="detail-meta">Output: ${escapeHtml(item.output_path)}</div>` : ""}
          ${item.error ? `<div class="detail-meta">Error: ${escapeHtml(item.error)}</div>` : ""}
        </li>`
      ).join("")}</ol>`
    : '<p class="note">No item results recorded yet.</p>';

  const eventMarkup = events.length
    ? `<ol class="detail-list">${events.map(event =>
        `<li><strong>${escapeHtml(event.event_type)}</strong> - ${escapeHtml(event.message || "")}</li>`
      ).join("")}</ol>`
    : '<p class="note">No lifecycle events recorded yet.</p>';

  const focusSummary = jobDetailOutput.contains(document.activeElement);
  const optionsOpen = jobDetailOutput.querySelector("details[open]") !== null;
  jobDetailOutput.className = "";
  const markup = `
    <div class="detail-grid">
      <div class="detail-block">
        <h3>Summary</h3>
        <div class="summary-list">
          ${formatSummaryRow("Status", summary.status || "", "Unknown")}
          ${formatSummaryRow("Kind", summary.job_kind || "", "Unknown")}
          ${formatSummaryRow("Source", summary.source_label || "", "Unknown")}
          ${formatSummaryRow("Items", `${summary.items_done || 0}/${summary.items_total || 0}`, "0/0")}
          ${formatSummaryRow("Failed", String(summary.items_failed || 0), "0")}
          ${formatSummaryRow("Current item", summary.current_item_label || "", "No active item right now.")}
          ${formatSummaryRow("Download dir", summary.download_dir || "")}
          ${formatSummaryRow("Playlist dir", summary.playlist_dir || "")}
          ${formatSummaryRow("Results file", summary.results_path || "")}
        </div>
      </div>
      <div class="detail-block">
        <details ${optionsOpen ? "open" : ""}><summary>Accepted options</summary>
          <pre>${escapeHtml(JSON.stringify(summary.option_snapshot || {}, null, 2))}</pre>
        </details>
        <h3>Items</h3>
        ${itemMarkup}
      </div>
      <div class="detail-block">
        <h3>Events</h3>
        ${eventMarkup}
      </div>
    </div>
  `;
  if (jobDetailOutput.innerHTML !== markup) {
    jobDetailOutput.innerHTML = markup;
    if (focusSummary) jobDetailOutput.querySelector("summary").focus({ preventScroll: true });
  }
}

const historyWarning = document.getElementById("history-warning");
function historyError(error) {
  historyWarning.hidden = false;
  historyWarning.textContent = `Could not load history. ${error.message} Retrying automatically.`;
}

async function refreshJobs() {
  const jobs = await api("/api/jobs");
  historyWarning.hidden = true;
  if (!jobs.length) {
    jobsOutput.innerHTML = '<div class="status">No jobs yet.</div>';
    jobDetailOutput.className = "status";
    jobDetailOutput.textContent = "Select a job to inspect its items and events.";
    selectedJobId = "";
    return;
  }

  if (!jobs.some(job => job.job_id === selectedJobId)) selectedJobId = jobs[0].job_id;
  const focusedId = document.activeElement?.dataset.jobId;
  jobsOutput.innerHTML = jobs.map(job => {
    const isActive = selectedJobId && selectedJobId === job.job_id ? " active" : "";
    const statusClass = escapeHtml(job.status || "queued");
    return `
      <button class="job-card${isActive}" type="button" data-job-id="${escapeHtml(job.job_id)}">
        <div class="job-card-head">
          <span class="job-card-title">${escapeHtml(job.job_kind || "download")} job</span>
          <span class="job-badge ${statusClass}">${escapeHtml(job.status || "queued")}</span>
        </div>
        <span class="job-card-subtitle">${escapeHtml(job.source_label || "")}</span>
        <div class="job-card-metrics">
          <span>${escapeHtml(job.items_done || 0)}/${escapeHtml(job.items_total || 0)} complete</span>
          <span>${escapeHtml(job.items_failed || 0)} failed</span>
          ${job.current_item_label ? `<span>Current: ${escapeHtml(job.current_item_label)}</span>` : ""}
        </div>
      </button>
    `;
  }).join("");

  for (const button of jobsOutput.querySelectorAll("[data-job-id]")) {
    if (button.dataset.jobId === focusedId) button.focus({ preventScroll: true });
    button.addEventListener("click", () => {
      selectedJobId = button.dataset.jobId;
      refreshJobs().catch(historyError);
    });
  }
  await renderJobDetail(selectedJobId);
}

themeToggleButton.addEventListener("click", () => {
  const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(nextTheme);
  saveTheme(nextTheme);
});

urlInput.addEventListener("input", () => {
  clearTimeout(validationTimer);
  const generation = ++inputGeneration;
  ++inspectionGeneration;
  currentUrlValidation = { url: "", valid: false, isPlaylist: false };
  if (lastInspection) setActionMessage("URL changed. Inspect again for a new preview.");
  lastInspection = null;
  inspectSummary.textContent = "No current preview.";
  inspectReadable.textContent = "";
  inspectOutput.textContent = "";
  const url = urlInput.value.trim();
  renderUrlValidation({ url }, !!url);
  if (!url) return;
  validationTimer = setTimeout(() => {
    validateUrlLocally(url, generation).catch(error => {
      if (generation !== inputGeneration) return;
      urlStatus.className = "pill fail";
      urlStatus.textContent = `URL validation failed. ${error.message} Edit the URL to retry.`;
      updateUrlControls();
    });
  }, 600);
});

inspectButton.addEventListener("click", async () => {
  const url = urlInput.value.trim();
  const generation = ++inspectionGeneration;
  let payload;
  try {
    payload = await api("/api/url/inspect", {
      method: "POST",
      body: JSON.stringify({ url, remote_check: true, fetch_info: true })
    });
  } catch (error) {
    if (generation !== inspectionGeneration) return;
    payload = { url, error: error.message };
  }
  if (generation !== inspectionGeneration) return;
  lastInspection = {
    url,
    title: payload.title || "",
    error: payload.error || "",
    isPlaylist: !!payload.is_playlist,
    itemCount: payload.item_count == null ? null : payload.item_count,
    checkedAtLabel: new Date().toLocaleTimeString(),
  };
  setActionMessage(
    payload.title
      ? `Inspection loaded: ${payload.title}`
      : payload.error || "Inspection completed.",
    payload.error ? "fail" : "ok"
  );
  document.getElementById("inspector").open = true;
  renderInspectionSummary(payload);
  renderReadableInspection(payload);
  inspectOutput.textContent = JSON.stringify(payload, null, 2);
  refreshInspectionGuidance();
});

refreshHistory.addEventListener("click", async () => {
  refreshHistory.disabled = true;
  updateUrlControls();
  try {
    await refreshJobs();
    refreshHistory.hidden = true;
    if (acceptedMessage) setBanner(startStatus, acceptedMessage, "ok");
  } catch (error) {
    jobsOutput.textContent = `History refresh failed. ${error.message}`;
  } finally {
    refreshHistory.disabled = false;
    updateUrlControls();
  }
});

downloadButton.addEventListener("click", async () => {
  updateUrlControls();
  if (downloadButton.disabled) return;
  const request = captureJob(urlInput.value);
  submitting = true;
  acceptedMessage = "";
  updateUrlControls();
  refreshHistory.hidden = true;
  setBanner(startStatus, "Submitting job...");
  try {
    const job = await api("/api/jobs", {
      method: "POST",
      body: JSON.stringify(request)
    });
    if (!job.job_id || !job.option_snapshot || !job.download_dir) throw new Error("Incomplete response.");
    selectedJobId = job.job_id;
    const output = outputChoice(job.option_snapshot);
    const label = Array.from(outputSelect.options).find(option => option.value === output)?.textContent;
    acceptedMessage = `Accepted job ${job.job_id} for ${request.url} · ${label} · ${job.download_dir}`;
    setBanner(startStatus, acceptedMessage, "ok");
    try {
      await refreshJobs();
    } catch {
      setBanner(startStatus, `${acceptedMessage}. History refresh failed.`, "warn");
      refreshHistory.hidden = false;
    }
  } catch (error) {
    if ([404, 405].includes(error.status)) {
      setBanner(startStatus, "This server does not support Start. Reload the page or restart the updated server.", "fail");
    } else if ([400, 422].includes(error.status)) {
      setBanner(startStatus, `Check the job settings. ${error.message}`, "fail");
    } else {
      setBanner(startStatus, `${error.message} Check history before retrying to avoid duplicate jobs.`, "fail");
      refreshHistory.hidden = false;
    }
  } finally {
    submitting = false;
    updateUrlControls();
  }
});

refreshHealth();
healthRefreshButton.addEventListener("click", refreshHealth);
applyTheme(loadStoredTheme());
updateUrlControls();
initPresets(updateUrlControls);
urlInput.disabled = false;
refreshJobs().catch(historyError);
setInterval(refreshHealth, 10000);
setInterval(() => refreshJobs().catch(historyError), 2000);
