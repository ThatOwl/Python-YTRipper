from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from application.download_job_service import DownloadJobService
from application.health_check_service import HealthCheckService
from application.preset_service import PresetService
from application.session_config_service import SessionConfigService
from application.session_runtime_service import SessionRuntimeService
from application.url_inspection_service import UrlInspectionService
from utility.logger import get_logger
from utility.preferences import PresetConflict
from utility.utils import DownloadOptions
from web.html_shell import ASSET_DIR, ASSET_TYPES, render_index_html
from web.job_request import JobOptions, JobRequest, supported_url

logger = get_logger(__name__, "web_api_app_debug.log")


class SavePresetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    options: JobOptions
    expected_revision: str = Field(min_length=1)
    confirm_replace: bool = False


def create_app(
    *,
    health_service: HealthCheckService | None = None,
    session_runtime_service: SessionRuntimeService | None = None,
    url_inspection_service: UrlInspectionService | None = None,
    download_job_service: DownloadJobService | None = None,
) -> FastAPI:
    config_service = SessionConfigService()
    runtime_service = session_runtime_service or SessionRuntimeService(config_service=config_service)
    presets = PresetService(runtime_service.config_service)
    inspection_service = url_inspection_service or UrlInspectionService()
    job_service = download_job_service or DownloadJobService(config_service=config_service)
    health = health_service or HealthCheckService()

    app = FastAPI(title="Python-YTRipper Web API", version="0.1.0")

    @app.get("/", response_class=HTMLResponse)
    def get_index() -> str:
        return render_index_html()

    @app.get("/assets/{name}", include_in_schema=False)
    def get_asset(name: str) -> FileResponse:
        if name not in ASSET_TYPES or not (ASSET_DIR / name).is_file():
            raise HTTPException(404, "Asset not found")
        return FileResponse(ASSET_DIR / name, media_type=ASSET_TYPES[name],
                            headers={"Cache-Control": "no-cache"})

    @app.get("/api/health")
    def get_health() -> dict[str, Any]:
        return health.run_startup_checks().to_dict()

    @app.post("/api/readiness")
    def check_readiness(options: JobOptions) -> dict[str, Any]:
        return health.run_readiness_checks(options.default_download_directory).to_dict()

    @app.get("/api/session-config")
    def get_session_config() -> dict[str, Any]:
        state = runtime_service.get_state().to_dict()
        target_id = state["preset_details"]["save_target_id"]
        try:
            state["save_target"] = presets.load(target_id)
        except OSError:
            # An inaccessible preset should not prevent Start with session options.
            state["save_target"] = None
        return state

    @app.post("/api/session-config")
    def update_session_config(payload: dict[str, Any]) -> dict[str, Any]:
        updates = dict(payload.get("updates", {}) or {})
        return runtime_service.update_options(updates).to_dict()

    @app.get("/api/presets")
    def list_presets() -> list[dict[str, str]]:
        return config_service.list_available_presets()

    @app.post("/api/presets/load")
    def load_preset(payload: dict[str, Any]) -> dict[str, Any]:
        preset_identifier = str(payload.get("preset_id", "") or "").strip()
        if not preset_identifier:
            raise HTTPException(status_code=400, detail="preset_id is required")
        try:
            return runtime_service.load_preset(preset_identifier).to_dict()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/presets/save")
    def save_preset(payload: dict[str, Any]) -> dict[str, Any]:
        save_value = str(payload.get("save_config", "") or "").strip()
        if not save_value:
            raise HTTPException(status_code=400, detail="save_config is required")
        try:
            save_path = runtime_service.save_config(save_value)
            return {
                "saved": bool(save_path),
                "path": str(save_path or ""),
                "state": runtime_service.get_state().to_dict(),
            }
        except (ValueError, IOError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/presets/{preset_id}")
    def read_named_preset(preset_id: str) -> dict[str, Any]:
        try:
            return presets.load(preset_id)
        except KeyError as exc:
            raise HTTPException(404, "Unknown preset ID.") from exc
        except OSError as exc:
            raise HTTPException(503, "Cannot read preset. Check the file and permissions.") from exc

    @app.put("/api/presets/{preset_id}")
    def save_named_preset(preset_id: str, payload: SavePresetRequest) -> dict[str, Any]:
        try:
            return presets.save(
                preset_id, DownloadOptions(**payload.options.model_dump()),
                payload.expected_revision, payload.confirm_replace,
            )
        except KeyError as exc:
            raise HTTPException(404, "Unknown preset ID.") from exc
        except PresetConflict as exc:
            raise HTTPException(409, str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except (OSError, TypeError) as exc:
            logger.warning("Cannot publish preset %s: %s", preset_id, exc)
            raise HTTPException(503, "Could not save preset. Check permissions and free space, then retry.") from exc

    @app.post("/api/url/inspect")
    def inspect_url(payload: dict[str, Any]) -> dict[str, Any]:
        url = str(payload.get("url", "") or "").strip()
        if not url:
            raise HTTPException(status_code=400, detail="url is required")
        remote_check = bool(payload.get("remote_check", False))
        fetch_info = bool(payload.get("fetch_info", False))
        result = inspection_service.inspect(
            url,
            remote_check=remote_check,
            fetch_info=fetch_info,
        ).to_dict()

        result["supported"] = supported_url(url)
        return result

    @app.post("/api/jobs")
    def submit_job(payload: JobRequest) -> dict[str, Any]:
        # start_url_job clones and normalizes before persisting or dispatching.
        return start_job(payload.url, DownloadOptions(**payload.options.model_dump()))

    @app.post("/api/jobs/download")
    def start_download_job(payload: dict[str, Any]) -> dict[str, Any]:
        url = str(payload.get("url", "") or "").strip()
        if not url:
            raise HTTPException(status_code=400, detail="url is required")

        return start_job(url, runtime_service.get_state().options)

    def start_job(url: str, options: DownloadOptions) -> dict[str, Any]:
        try:
            summary = job_service.start_url_job(url=url, options=options)
        except OSError as exc:
            logger.warning("Cannot start download job: %s", exc)
            raise HTTPException(
                status_code=503,
                detail="Could not save the job. Check write access and free space in runtime/web-gui/jobs.",
            ) from exc
        return summary.to_dict()

    @app.get("/api/jobs")
    def list_jobs() -> list[dict[str, Any]]:
        return [summary.to_dict() for summary in job_service.list_jobs()]

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        detail = job_service.get_job_detail(job_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="job not found")
        return detail.to_dict()

    return app
