"""Named preset snapshots, independent of the legacy in-memory session."""
from pathlib import Path

from application.session_config_service import SessionConfigService
from utility import preferences
from utility.path_lock import publication_lock
from utility.utils import DownloadOptions, normalize_output_format


class PresetService:
    def __init__(self, config: SessionConfigService):
        self.config = config

    def _target(self, preset_id: str) -> Path:
        if preset_id == "default":
            return preferences.PATH_TO_DEFAULT_PREFERENCES
        for entry in self.config.list_available_presets():
            if entry["id"] == preset_id:
                return Path(entry["path"])
        raise KeyError(preset_id)

    def _snapshot(self, path: Path, document: preferences.PreferenceFile) -> dict:
        info = self.config.describe_preset_path(path)
        options, invalid = self.config.options_from_preferences(document.values)
        # A missing or damaged slot identity belongs to the destination, even
        # when the source draft or the generic preference fallback says default.
        if info["kind"] == "custom" and (
            "current_preset" not in document.values or "current_preset" in invalid
        ):
            options.current_preset = info["id"]
        warnings = []
        if document.status == "invalid":
            warnings.append("Unreadable JSON. Showing defaults. Replacing this file requires confirmation.")
        elif document.status in ("missing", "empty"):
            warnings.append("Unused preset. Showing defaults.")
        if invalid:
            warnings.append("Using defaults for invalid fields — " + ", ".join(invalid))
        requires_confirmation = document.status == "invalid" or bool(invalid)
        try:
            normalize_output_format(options.preferred_format)
        except ValueError:
            # Keep the original value so the tab requires an explicit output choice.
            warnings.append("Unsupported preferred_format. Choose a supported output before saving.")
            requires_confirmation = True
        return {
            **info,
            "writable": info["kind"] in ("default", "custom"),
            "revision": document.revision,
            "status": document.status,
            "options": options.to_dict(),
            "warnings": warnings,
            "requires_confirmation": requires_confirmation,
        }

    def load(self, preset_id: str) -> dict:
        path = self._target(preset_id)
        return self._snapshot(path, preferences.read_document(path))

    def save(self, preset_id: str, options: DownloadOptions, expected_revision: str,
             confirm_replace: bool = False) -> dict:
        path = self._target(preset_id)
        if self.config.describe_preset_path(path)["kind"] not in ("default", "custom"):
            raise PermissionError("Choose the default profile or a custom preset from 0 to 9.")
        draft = self.config.clone_options(options)
        self.config.normalize_options(draft, apply_runtime=False)

        path.parent.mkdir(parents=True, exist_ok=True)
        with publication_lock(path):
            previous = preferences.read_document(path)
            if previous.revision != expected_revision:
                raise preferences.PresetConflict("Preset changed on disk. Reload it or save to a different target.")
            target = self._snapshot(path, previous)
            if target["requires_confirmation"] and not confirm_replace:
                raise ValueError("Confirm replacement of the damaged preset or choose another target.")
            # A Save As keeps the destination's identity and unrelated settings.
            draft.current_preset = target["options"]["current_preset"]
            values = {**previous.values, **draft.to_dict()}
            revision = preferences.publish_preferences(path, values, previous.revision)
            return self._snapshot(path, preferences.PreferenceFile(revision, "ready", values))
