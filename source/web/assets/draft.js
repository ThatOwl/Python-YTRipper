const outputSettings = JSON.parse(document.getElementById("output-settings").textContent);
export const fields = {
  "autotag": "autotag",
  "save-results": "save_results",
  "no-dir-date": "no_dir_date",
  "download-dir": "default_download_directory",
  "quality-select": "preferred_video_quality",
  "audio-quality-select": "preferred_audio_quality",
  "resolution-select": "preferred_resolution",
  "abr-select": "preferred_abr",
  "fps-select": "preferred_fps",
};
export let draft = null;
export let draftRevision = 0;

export let baseline = null;
let editsDuringSave = null;

export function loadDraft(options) {
  draftRevision++;
  baseline = options;
  draft = { ...baseline };
}

export function captureOptions() {
  return { ...draft };
}

export function captureJob(url) {
  return { url: url.trim(), options: captureOptions() };
}

export function beginSave() {
  editsDuringSave = new Set();
  return { ...draft };
}

export function acceptSave(options) {
  draftRevision++;
  baseline = options;
  for (const key of Object.keys(options)) {
    if (!editsDuringSave.has(key)) draft[key] = options[key];
  }
}

export function endSave() {
  editsDuringSave = null;
}

export function chooseOutput(key) {
  editDraft(outputSettings[key][0]);
}

export function outputChoice(options) {
  const normalized = { ...options, preferred_format: options.preferred_format.trim().toLowerCase().replace(/^\./, "") };
  if (options.preferred_format && !normalized.preferred_format) return "";
  return Object.keys(outputSettings).find(key => outputSettings[key].some(variant =>
    Object.entries(variant).every(([field, value]) => normalized[field] === value)
  )) || "";
}

export function editDraft(changes) {
  draftRevision++;
  Object.assign(draft, changes);
  if (editsDuringSave) {
    for (const key of Object.keys(changes)) editsDuringSave.add(key);
    // Autotag implies Save results. Keep the user's latest pair together.
    if ("autotag" in changes || "save_results" in changes) {
      editsDuringSave.add("autotag");
      editsDuringSave.add("save_results");
    }
  }
}

export function dirty() {
  return draft && Object.keys(draft).some(key => draft[key] !== baseline[key]);
}

export function checkOptions(options) {
  const required = [...Object.values(fields), "current_preset", "show_preset", "visible_loglevel",
    "audio_only", "audio_mp3", "preferred_format", "donotconvert", "prepare_tagging"];
  if (!options || required.some(key => options[key] == null) ||
      typeof options.default_download_directory !== "string" || typeof options.preferred_format !== "string") {
    throw new Error("Incomplete session settings. Restart the server and retry.");
  }
}
