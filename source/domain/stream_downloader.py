"""Transfer one selected stream. The orchestrator owns the per-item retry budget."""

from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytubefix.exceptions as ptf_ex
from pytubefix import Stream as ptfStream

from utility.utils import StreamDownloadError


class RetryableStreamError(StreamDownloadError):
    """Transfer failed in a way that may recover with a fresh stream URL."""


def _is_transient_transfer_error(error: Exception) -> bool:
    if isinstance(error, HTTPError):
        return error.code in {403, 408, 500, 502, 503, 504}
    if isinstance(error, URLError):
        return isinstance(error.reason, OSError)
    return isinstance(error, (TimeoutError, ConnectionError, IncompleteRead)) or isinstance(
        error, getattr(ptf_ex, "MaxRetriesExceeded", ())
    )


class StreamDownloadService:
    @staticmethod
    def download_stream(stream: ptfStream, download_dir: Path) -> Path:
        if stream is None:
            raise StreamDownloadError("Cannot download: stream is None")
        kind = "video" if stream.includes_video_track else "audio"
        try:
            downloaded = stream.download(
                output_path=str(download_dir),
                skip_existing=False,
                timeout=5,
                max_retries=0,
            )
        except Exception as exc:
            error_type = RetryableStreamError if _is_transient_transfer_error(exc) else StreamDownloadError
            raise error_type(f"Error downloading {kind} stream: {exc}") from exc

        if not downloaded:
            raise RetryableStreamError(f"No {kind} stream downloaded")
        path = Path(downloaded)
        if not path.is_file() or path.stat().st_size == 0:
            raise RetryableStreamError(f"Missing or empty {kind} stream")
        return path
