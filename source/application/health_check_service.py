from __future__ import annotations

import importlib.util
import os
import shutil
from pathlib import Path
from typing import Callable
from uuid import uuid4

import utility.preferences as preferences
from application.state_models import HealthCheckItem, HealthCheckReport
from infrastructure.os_interactions import OSInteractions


class HealthCheckService:
    """Read-only Web UI diagnostics and user-requested write checks."""

    OPTIONAL_DEPENDENCIES = (
        "pytubefix",
        "requests",
        "ffmpeg",
    )

    def __init__(
        self,
        *,
        os_handler: OSInteractions | None = None,
        which_fn: Callable[[str], str | None] | None = None,
        import_spec_fn: Callable[[str], object | None] | None = None,
    ):
        self.os = os_handler or OSInteractions()
        self.which_fn = which_fn or shutil.which
        self.import_spec_fn = import_spec_fn or importlib.util.find_spec

    def run_startup_checks(self) -> HealthCheckReport:
        """Safe to poll. Even the saved preferences read must not create defaults."""
        items = [
            self.check_ffmpeg_binary(),
            self.check_ffprobe_binary(),
            self.check_config_directory(probe=False),
            self.check_web_runtime_directory(probe=False),
            self.check_default_download_directory(probe=False),
            self.check_python_dependencies(),
        ]
        return HealthCheckReport(ok=all(item.ok for item in items), items=items)

    def run_readiness_checks(self, destination: str) -> HealthCheckReport:
        """Check only the current job's requirements, independent of saved settings."""
        items = [
            self.check_ffmpeg_binary(),
            self.check_ffprobe_binary(),
            self.check_python_dependencies(),
            self.check_web_runtime_directory(),
            self._check_download_directory("download_directory", destination, probe=True),
        ]
        return HealthCheckReport(ok=all(item.ok for item in items), items=items)

    def check_ffmpeg_binary(self) -> HealthCheckItem:
        return self._check_binary("ffmpeg")

    def check_ffprobe_binary(self) -> HealthCheckItem:
        return self._check_binary("ffprobe")

    def _check_binary(self, name: str) -> HealthCheckItem:
        path = self.which_fn(name)
        message = f"{name} is available on PATH"
        if not path:
            message = (
                f"{name} is missing from PATH. Install FFmpeg with FFprobe, "
                "add the folder containing both executables to PATH and restart the server."
            )
        return HealthCheckItem(
            name=f"{name}_binary",
            ok=bool(path),
            message=message,
            details={"path": path} if path else {},
        )

    def check_config_directory(self, *, probe: bool = True) -> HealthCheckItem:
        return self._check_directory(
            name="config_directory", target_path=preferences.CONFIG_DIR, probe=probe,
        )

    def check_web_runtime_directory(self, *, probe: bool = True) -> HealthCheckItem:
        return self._check_directory(
            name="web_runtime_directory",
            target_path=preferences.WEB_GUI_RUNTIME_DIR,
            subdirectories=("jobs",),
            probe=probe,
        )

    def check_default_download_directory(self, *, probe: bool = True) -> HealthCheckItem:
        prefs = self.os.read_preferences(prefs_path=preferences.PATH_TO_DEFAULT_PREFERENCES)
        raw_dir = str(
            prefs.get("default_download_directory")
            or preferences.DEFAULT_PREFS["default_download_directory"]
        )
        return self._check_download_directory("default_download_directory", raw_dir, probe=probe)

    def _check_download_directory(self, name: str, raw_dir: str, *, probe: bool) -> HealthCheckItem:
        try:
            expanded = self.os.expand_path(raw_dir)
        except (OSError, ValueError, RuntimeError) as exc:
            return HealthCheckItem(
                name=name,
                ok=False,
                message="Cannot expand this path. Choose another folder.",
                details={"path": raw_dir, "error": str(exc)},
            )
        return self._check_directory(name=name, target_path=expanded, probe=probe)

    def check_python_dependencies(self) -> HealthCheckItem:
        missing = [
            name
            for name in self.OPTIONAL_DEPENDENCIES
            if self.import_spec_fn(name) is None
        ]
        if not missing:
            return HealthCheckItem(
                name="python_dependencies",
                ok=True,
                message="Required Python dependencies are importable",
                details={"checked": list(self.OPTIONAL_DEPENDENCIES)},
            )
        return HealthCheckItem(
            name="python_dependencies",
            ok=False,
            message=f"Missing Python modules: {', '.join(missing)}. Reinstall the project dependencies.",
            details={
                "checked": list(self.OPTIONAL_DEPENDENCIES),
                "missing": missing,
            },
        )

    @staticmethod
    def _check_directory(
        *,
        name: str,
        target_path: Path,
        probe: bool,
        subdirectories: tuple[str, ...] = (),
    ) -> HealthCheckItem:
        for directory in (target_path, *(target_path / sub for sub in subdirectories)):
            try:
                if not probe:
                    # Permission bits are advisory. Only an explicit check tests writes.
                    parent = directory
                    while not parent.exists() and parent != parent.parent:
                        parent = parent.parent
                    if not parent.is_dir() or not os.access(parent, os.W_OK | os.X_OK):
                        raise PermissionError(f"No writable directory at {parent}")
                    continue
                directory.mkdir(parents=True, exist_ok=True)
                # Older Windows tempfile implementations can retry denied creates
                # as name collisions. Try once and only remove a file we created.
                probe_path = directory / f".ytripper-{uuid4().hex}.tmp"
                handle = probe_path.open("xb")
                try:
                    with handle:
                        handle.write(b"ok")
                finally:
                    probe_path.unlink()
            except (OSError, ValueError) as exc:
                return HealthCheckItem(
                    name=name,
                    ok=False,
                    message="Cannot write here. Choose a writable folder or move the project to your user folder.",
                    details={"path": str(directory), "error": str(exc)},
                )
        return HealthCheckItem(
            name=name,
            ok=True,
            message="Directory is writable" if probe else "Path looks accessible. Writes were not tested.",
            details={"path": str(target_path)},
        )
