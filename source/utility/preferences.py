import getpass
import hashlib
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from .atomic_json import stage_json
from .path_lock import publication_lock

# ---------- CONSTANTS FOR SETUP & RESTORE -------------------
CURRENT_DIR: Path = Path(__file__).resolve().parent   # → Python-YTRipper/source/core
SOURCE_DIR: Path = CURRENT_DIR.parent                 # → Python-YTRipper/source
PROJECT_ROOT: Path = SOURCE_DIR.parent                # → Python-YTRipper
CONFIG_DIR: Path = PROJECT_ROOT / "config"
LOGS_DIR: Path = PROJECT_ROOT / "logs"
RUNTIME_DIR: Path = PROJECT_ROOT / "runtime"

PATH_TO_LOGS: Path = LOGS_DIR
PRESETS_DIR: Path = CONFIG_DIR / "presets"
IMMUTABLE_PRESETS_DIR: Path = PRESETS_DIR / "immutable"
CUSTOM_PRESETS_DIR: Path = PRESETS_DIR / "custom" # IMPORTANT: 9__custom_preset.json is full of garbage and should be ignored (used for testing edge cases in read/write prefs)
WEB_GUI_RUNTIME_DIR: Path = RUNTIME_DIR / "web-gui"
WEB_GUI_JOBS_DIR: Path = WEB_GUI_RUNTIME_DIR / "jobs"
WEB_GUI_EVENTS_PATH: Path = WEB_GUI_RUNTIME_DIR / "events.jsonl"

DEFAULT_PREFS: Dict = {
    "current_preset": "default",
    "default_download_directory": "~/Downloads/RipperDownloads",
    "audio_only": False,
    "audio_mp3": False,
    "show_preset": False,
    "preferred_audio_quality": "",
    "preferred_video_quality": "",
    "preferred_resolution": "",
    "preferred_abr": "",
    "preferred_format": "",
    "preferred_fps": 0,
    "visible_loglevel": "INFO",
    "donotconvert": False,
    "no_dir_date": False,
    "autotag": False,
    "prepare_tagging": False,
    "save_results": False
}

def current_username() -> str:
    """Return the current executing user's username; fallback to HOME parsing."""
    try:
        return getpass.getuser()
    except Exception:
        home = os.environ.get("HOME", "")
        return Path(home).name if home else ""

PATH_TO_DEFAULT_PREFERENCES: Path = CONFIG_DIR / f"default_settings_{current_username()}.json"
PATHS_TO_CUSTOM_PRESETS: tuple[Path, ...] = tuple(
    CUSTOM_PRESETS_DIR / f"{preset_id}__custom_preset.json"
    for preset_id in range(10)
)
PATHS_TO_IMMUTABLE_PRESETS: Dict[str, Path] = {
    "vh": IMMUTABLE_PRESETS_DIR / "vh__video_high.json",
    "vl": IMMUTABLE_PRESETS_DIR / "vl__video_low.json",
    "ah": IMMUTABLE_PRESETS_DIR / "ah__audio_high.json",
    "test": IMMUTABLE_PRESETS_DIR / "t__test_mode.json",
    "ds": IMMUTABLE_PRESETS_DIR / "ds__datasaver.json",
}


def _read_json_dict(path: Path) -> Dict:
    """Read a JSON file and merge dict content onto DEFAULT_PREFS."""
    # Existing CLI configurations may be symlinked. Only read through them.
    return {**DEFAULT_PREFS, **read_document(path.resolve()).values}


def _create_default_preferences_file() -> Dict:
    """Create the default preferences file if possible, then return defaults."""
    path = PATH_TO_DEFAULT_PREFERENCES
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with publication_lock(path):
            if path.exists():
                return _read_json_dict(path)
            publish_preferences(path, dict(DEFAULT_PREFS), "missing")
    except (OSError, ValueError):
        pass
    return dict(DEFAULT_PREFS)


def read_preferences(path: Path | None = None) -> Dict:
    """
    Read preferences from the default config or an explicit path.

    Startup/default behavior:
    - read PATH_TO_DEFAULT_PREFERENCES
    - create it with DEFAULT_PREFS if missing

    Explicit-path behavior:
    - do not create missing files
    - fall back to DEFAULT_PREFS on missing/invalid content

    Returns a dict (never None).
    """
    if path is None:
        if not PATH_TO_DEFAULT_PREFERENCES.exists():
            return _create_default_preferences_file()

        try:
            return _read_json_dict(PATH_TO_DEFAULT_PREFERENCES)
        except Exception:
            return dict(DEFAULT_PREFS)

    try:
        return _read_json_dict(path)
    except Exception:
        return dict(DEFAULT_PREFS)


class PresetConflict(ValueError):
    """The target changed since the caller took its snapshot."""


@dataclass(frozen=True)
class PreferenceFile:
    revision: str
    status: str
    values: dict


def _unique_keys(pairs):
    values = {}
    for key, value in pairs:
        if key in values:
            raise ValueError("Duplicate JSON key")
        values[key] = value
    return values


def read_document(path: Path) -> PreferenceFile:
    """Derive both the revision and the document from one read."""
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise OSError("A preset must be a regular file")
        raw = path.read_bytes()
    except FileNotFoundError:
        return PreferenceFile("missing", "missing", {})
    revision = hashlib.sha256(raw).hexdigest()
    if not raw:
        return PreferenceFile(revision, "empty", {})
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys)
        if isinstance(data, dict):
            # Reject non-finite numbers and strings that cannot round-trip to UTF-8.
            json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
            return PreferenceFile(revision, "ready", data)
    except (ValueError, RecursionError):
        pass
    return PreferenceFile(revision, "invalid", {})


def publish_preferences(path: Path, values: dict, revision: str) -> str:
    """Caller holds publication_lock. Check again for edits during serialization."""
    mode = None
    if revision != "missing":
        try:
            mode = path.stat().st_mode
        except FileNotFoundError as exc:
            raise PresetConflict("Preset removed. Reload it or choose another target.") from exc
        if not os.access(path, os.W_OK):
            raise PermissionError(f"Preset is not writable: {path}")
    with stage_json(path, values) as staged:
        if mode is not None and os.name == "posix":
            staged.chmod(mode & 0o777)
        saved_revision = hashlib.sha256(staged.read_bytes()).hexdigest()
        if read_document(path).revision != revision:
            raise PresetConflict("Preset changed on disk. Reload it or save to a different target.")
    return saved_revision


def write_preferences(prefs: Dict, path: Path | None = None, *, raise_on_error: bool = False) -> bool:
    """CLI and legacy web writes coordinate with named, revision-checked saves."""
    target = PATH_TO_DEFAULT_PREFERENCES if path is None else path
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with publication_lock(target):
            previous = read_document(target)
            if previous.status == "invalid":
                raise ValueError("The existing preset is not a valid JSON settings file.")
            if not isinstance(prefs, dict):
                raise ValueError("Expected a settings dictionary.")
            values = {**previous.values, **prefs}
            if "current_preset" in previous.values:
                values["current_preset"] = previous.values["current_preset"]
            publish_preferences(target, values, previous.revision)
        return True
    except Exception:
        if raise_on_error:
            raise
        return False
