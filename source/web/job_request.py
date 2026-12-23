"""Strict HTTP boundary for complete job drafts. Legacy preferences stay permissive."""
from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from pydantic import BaseModel, ConfigDict, ValidationInfo, field_validator, model_validator

from infrastructure.url_handler import URLHandler
from utility.utils import (
    COMMON_AUDIO_ABR, COMMON_VIDEO_RESOLUTIONS, LOGLEVEL_ALIAS_MAP, QUALITY_ALIAS_MAP,
)
from web.output_choices import OUTPUT_CHOICES


def supported_url(url: str) -> bool:
    """Check local syntax only. A YouTube hostname alone can also be a channel."""
    try:
        parts = urlsplit(url)
        if (parts.scheme not in ("http", "https") or parts.username is not None
                or parts.port is not None or not URLHandler.is_youtube_url(url)
                or re.search(r"[\s\x00-\x1f]", url)):
            return False
    except ValueError:
        return False

    query = parse_qs(parts.query)
    short = parts.hostname in ("youtu.be", "www.youtu.be")
    if URLHandler.is_youtube_playlist(url):
        if not short and parts.path not in ("/playlist", "/watch", "/embed/videoseries"):
            return False
        return bool(re.fullmatch(r"[A-Za-z0-9_-]+", query["list"][0]))
    if short:
        video_id = parts.path.removeprefix("/")
    elif parts.path == "/watch":
        video_id = query.get("v", [""])[0]
    elif parts.path.startswith(("/shorts/", "/embed/")):
        video_id = parts.path.split("/", 2)[2]
    else:
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9_-]+", video_id))


PREFERENCES = {
    "preferred_audio_quality": QUALITY_ALIAS_MAP,
    "preferred_video_quality": QUALITY_ALIAS_MAP,
    "preferred_resolution": COMMON_VIDEO_RESOLUTIONS,
    "preferred_abr": set(COMMON_AUDIO_ABR) | set(COMMON_AUDIO_ABR.values()),
    "visible_loglevel": LOGLEVEL_ALIAS_MAP,
}


class JobOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    current_preset: str
    default_download_directory: str
    audio_only: bool
    audio_mp3: bool
    show_preset: bool
    preferred_audio_quality: str
    preferred_video_quality: str
    preferred_resolution: str
    preferred_abr: str
    preferred_format: str
    preferred_fps: int
    visible_loglevel: str
    donotconvert: bool
    no_dir_date: bool
    autotag: bool
    prepare_tagging: bool
    save_results: bool

    @field_validator("current_preset", "default_download_directory")
    @classmethod
    def nonempty(cls, value: str) -> str:
        if not value.strip().strip('"').strip("'").strip() or "\x00" in value:
            raise ValueError("Enter a nonempty value without null characters")
        return value

    @field_validator(*PREFERENCES)
    @classmethod
    def supported_preference(cls, value: str, info: ValidationInfo) -> str:
        name = info.field_name
        if not value and name != "visible_loglevel":
            return value
        key = value.strip().upper() if name == "visible_loglevel" else value.strip().lower()
        if key not in PREFERENCES[name]:
            raise ValueError("Choose one of " + ", ".join(sorted(PREFERENCES[name])))
        return value

    @field_validator("preferred_fps")
    @classmethod
    def supported_fps(cls, value: int) -> int:
        if value not in (0, 30, 60):
            raise ValueError("Choose 0, 30 or 60 fps")
        return value

    @field_validator("preferred_format")
    @classmethod
    def supported_format(cls, value: str) -> str:
        fmt = value.strip().lower().removeprefix(".")
        if value and fmt not in ("mp4", "webm", "m4a", "mp3"):
            raise ValueError("Choose mp4, webm, m4a, mp3 or an empty format")
        return fmt

    @model_validator(mode="after")
    def consistent_output(self) -> JobOptions:
        for _, variants in OUTPUT_CHOICES.values():
            for settings in variants:
                if all(getattr(self, field) == value for field, value in settings.items()):
                    return self
        raise ValueError(
            "Choose one output. Match audio_only, audio_mp3 and preferred_format. "
            "Raw streams (donotconvert) require an empty format and audio_mp3 off."
        )


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    url: str
    options: JobOptions

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        if not supported_url(value.strip()):
            raise ValueError("Enter an HTTP or HTTPS YouTube video or playlist link")
        return value.strip()
