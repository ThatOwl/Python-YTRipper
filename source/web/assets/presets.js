import { api, setBanner } from "./ui.js";
import {
  draft, baseline, fields, loadDraft, editDraft, dirty, outputChoice, chooseOutput,
  checkOptions, beginSave, acceptSave, endSave,
} from "./draft.js";

const presetSelect = document.getElementById("preset-select");
const targetSelect = document.getElementById("save-target");
const reloadPreset = document.getElementById("reload-preset");
const presetStatus = document.getElementById("preset-status");
const configSourceBanner = document.getElementById("config-source-banner");
const configSyncBanner = document.getElementById("config-sync-banner");
const presetDifferences = document.getElementById("preset-differences");
const configFormNote = document.getElementById("config-form-note");
const applySessionButton = document.getElementById("apply-session-btn");
const saveConfigButton = document.getElementById("save-config-btn");
const startStatus = document.getElementById("start-status");
const retryConfig = document.getElementById("retry-config");
const outputSelect = document.getElementById("output-select");

let source = null;
let target = null;
let presetGeneration = 0;
export let reading = "";
let writing = false;

let conflict = false;

function normalizeAbrSelectValue(value) {
  const normalized = String(value || "").trim();
  if (!normalized) {
    return "";
  }
  return normalized.endsWith("kbps")
    ? `${normalized.replace(/kbps$/, "")}k`
    : normalized;
}

function presetMessage(message, tone = "") {
  presetStatus.hidden = !message;
  setBanner(presetStatus, message, tone);
}

function syncSelections() {
  presetSelect.value = source?.id || "default";
  targetSelect.value = target?.id || "";
}

function renderPresetInfo() {
  syncSelections();
  const warnings = source.warnings || [];
  const mode = source.kind === "immutable" ? " (read-only)" : "";
  setBanner(configSourceBanner, [`Source: ${source.label}${mode}.`, ...warnings].join(" "),
    warnings.length ? "warn" : "");
  presetDifferences.hidden = true;
  if (!target) {
    setBanner(configSyncBanner, "Choose a writable target before saving.", "warn");
    return;
  }
  const differences = Object.keys(baseline).filter(key => baseline[key] !== target.options[key]);
  const message = [`Save to ${target.label} · ${target.path}`];
  if (target.id !== source.id) message.push(...target.warnings);
  if (differences.length) {
    message.push(`Loaded settings differ from disk in ${differences.join(", ")}.`);
    presetDifferences.hidden = false;
    presetDifferences.querySelector("div").textContent = differences.map(key =>
      `${key} · loaded ${JSON.stringify(baseline[key])} · on disk ${JSON.stringify(target.options[key])}`
    ).join("\n");
  }
  setBanner(configSyncBanner, message.join(" "), differences.length || target.requires_confirmation ? "warn" : "");
}

function refreshConfigFormState() {
  const locked = !draft || reading === "source";
  presetSelect.disabled = !draft || writing;
  targetSelect.disabled = !draft || writing;
  outputSelect.disabled = locked;
  for (const id of Object.keys(fields)) document.getElementById(id).disabled = locked;
  const busy = writing || !!reading || !draft;
  reloadPreset.disabled = busy;
  applySessionButton.disabled = busy || !outputSelect.value;
  saveConfigButton.disabled = busy || !target || conflict || !outputSelect.value;
  if (draft) {
    configFormNote.className = dirty() ? "field-note warn" : "field-note ok";
    configFormNote.textContent = dirty()
      ? "Unsaved edits in this tab. Start uses them immediately."
      : "Choose a different target to save a copy.";
    const save = document.getElementById("save-results");
    save.checked = draft.autotag || draft.save_results;
    save.disabled = locked || draft.autotag;
    document.getElementById("draft-effects").textContent = [
      outputChoice(draft) ? outputSelect.selectedOptions[0].textContent : "Choose an output to resolve conflicting settings",
      draft.default_download_directory.trim() || "Enter a destination",
      draft.prepare_tagging && !draft.autotag ? "Prepare tagging only" : "",
      draft.autotag ? "Autotag enables Save results" : "",
      draft.save_results || draft.autotag ? "Playlist CSV only. Single videos omit the CSV." : "",
    ].filter(Boolean).join(" · ");
  }
  updateUrlControls();
}

function showDraft() {
  outputSelect.value = outputChoice(draft);
  for (const [id, key] of Object.entries(fields)) {
    const field = document.getElementById(id);
    if (field.type === "checkbox") field.checked = draft[key];
    else field.value = key === "preferred_abr" ? normalizeAbrSelectValue(draft[key]) : draft[key];
  }
  renderPresetInfo();
  refreshConfigFormState();
}

function initializeDraft(state) {
  checkOptions(state.options);
  const details = state.preset_details || {};
  source = {
    id: details.loaded_id || "default", label: details.loaded_label || "Default profile",
    kind: details.loaded_kind || "default", options: state.options,
  };
  target = source.kind === "immutable" ? null : state.save_target;
  if (target) source.warnings = target.warnings;
  loadDraft(source.options);
  showDraft();
}

async function loadSessionState() {
  retryConfig.hidden = true;
  refreshConfigFormState();
  setBanner(startStatus, "Loading settings...");
  try {
    initializeDraft(await api("/api/session-config"));
    setBanner(startStatus, "Start uses this tab’s settings. No Apply or Save needed.");
  } catch (error) {
    setBanner(startStatus, `Could not load settings. ${error.message}`, "fail");
    retryConfig.hidden = false;
  }
}

async function loadPresets() {
  const presets = await api("/api/presets");
  presetSelect.replaceChildren();
  targetSelect.replaceChildren(new Option("Choose a save target", ""));
  for (const preset of [{ id: "default", label: "Default profile" }, ...presets]) {
    const immutable = preset.kind === "immutable";
    presetSelect.add(new Option(preset.label + (immutable ? " (read-only)" : ""), preset.id));
    if (!immutable) targetSelect.add(new Option(preset.label, preset.id));
  }
  syncSelections();
}

async function readPreset(id, mode) {
  const generation = ++presetGeneration;
  reading = "";
  if (mode === "source" && (dirty() || conflict) && !confirm("Discard this tab’s unsaved edits and load from disk?")) {
    syncSelections();
    presetMessage("");
    refreshConfigFormState();
    return;
  }
  reading = mode;
  presetMessage("Reading preset...");
  refreshConfigFormState();
  try {
    const preset = id ? await api(`/api/presets/${encodeURIComponent(id)}`) : null;
    if (generation !== presetGeneration) return;
    if (preset) {
      checkOptions(preset.options);
      if (preset.id !== id || !preset.revision) throw new Error("Invalid preset response.");
    }
    if (mode === "source") {
      source = preset;
      loadDraft(source.options);
    }
    target = preset?.writable ? preset : null;
    conflict = false;
    if (mode === "source") showDraft();
    else renderPresetInfo();
    presetMessage("");
  } catch (error) {
    if (generation !== presetGeneration) return;
    syncSelections();
    presetMessage(`Could not load preset. ${error.message}`, "fail");
  } finally {
    if (generation === presetGeneration) {
      reading = "";
      refreshConfigFormState();
    }
  }
}

presetSelect.addEventListener("change", () => readPreset(presetSelect.value, "source"));
targetSelect.addEventListener("change", () => readPreset(targetSelect.value, "target"));
reloadPreset.addEventListener("click", () => readPreset(target?.id || source.id, "source"));

saveConfigButton.addEventListener("click", async () => {
  const replacing = target.requires_confirmation || (target.status === "ready" &&
    (source.id !== target.id || Object.keys(baseline).some(key => baseline[key] !== target.options[key])));
  if (replacing) {
    const warning = target.requires_confirmation ? "This file contains invalid data. " : "";
    if (!confirm(`${warning}Replace ${target.label} at ${target.path} with this tab’s settings?`)) return;
  }
  const submitted = beginSave();
  writing = true;
  refreshConfigFormState();
  presetMessage(`Saving ${target.label}...`);
  try {
    const saved = await api(`/api/presets/${encodeURIComponent(target.id)}`, {
      method: "PUT",
      body: JSON.stringify({
        options: submitted, expected_revision: target.revision,
        confirm_replace: !!target.requires_confirmation,
      })
    });
    checkOptions(saved.options);
    if (saved.id !== target.id || !saved.revision) throw new Error("Invalid save response.");
    acceptSave(saved.options);
    source = target = saved;
    showDraft();
    presetMessage(`Saved ${saved.label} to ${saved.path}.`, "ok");
  } catch (error) {
    conflict = error.status === 409;
    presetMessage(conflict
      ? "Preset changed on disk. Reload from disk or choose a different Save to target to keep your edits."
      : `Save failed. ${error.message} Your draft is still here.`, "fail");
  } finally {
    endSave();
    writing = false;
    refreshConfigFormState();
  }
});

applySessionButton.addEventListener("click", async () => {
  writing = true;
  refreshConfigFormState();
  presetMessage("Applying shared settings...");
  try {
    await api("/api/session-config", { method: "POST", body: JSON.stringify({ updates: draft }) });
    presetMessage("Applied to shared session. No file was written.", "ok");
  } catch (error) {
    presetMessage(`Apply failed. ${error.message}`, "fail");
  } finally {
    writing = false;
    refreshConfigFormState();
  }
});

outputSelect.addEventListener("change", () => {
  chooseOutput(outputSelect.value);
  refreshConfigFormState();
});
for (const [id, key] of Object.entries(fields)) {
  const field = document.getElementById(id);
  field.addEventListener("input", () => {
    const value = field.type === "checkbox" ? field.checked
      : key === "preferred_fps" ? Number(field.value) : field.value;
    editDraft({ [key]: value });
    refreshConfigFormState();
  });
}

retryConfig.addEventListener("click", loadSessionState);

let updateUrlControls;
export function initPresets(onChange) {
  updateUrlControls = onChange;
  loadSessionState();
  loadPresets().catch(error => presetMessage("Could not load presets. " + error.message, "fail"));
}
