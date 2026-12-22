"""Transfer one selected stream. The orchestrator owns the per-item retry budget."""

from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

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


def _download_ranges(stream: ptfStream, directory: Path) -> Path:
    """Bound each ordinary media GET by the expected range and the item budget.

    pytubefix 11.4 can reissue a range indefinitely on premature EOF. Drive
    the ranges here so a short response exits to the orchestrator immediately.
    """
    size = stream.filesize
    if not size or size < 0:
        raise RetryableStreamError("Missing stream size")
    path = directory / Path(stream.get_file_path(output_path=str(directory))).name
    block = 9 * 1024 * 1024
    separator = "&" if "?" in stream.url else "?"
    with path.open("xb") as handle:
        for start in range(0, size, block):
            stop = min(start + block, size)
            request = Request(
                f"{stream.url}{separator}range={start}-{stop - 1}",
                headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US,en"},
            )
            with urlopen(request, timeout=5) as response:
                chunk = response.read(stop - start + 1)
            if len(chunk) != stop - start:
                raise RetryableStreamError(
                    f"Stream range at {start} returned {len(chunk)} of {stop - start} expected bytes"
                )
            stream.on_progress(chunk, handle, size - stop)
    stream.on_complete(str(path))
    return path


class StreamDownloadService:
    @staticmethod
    def download_stream(stream: ptfStream, download_dir: Path) -> Path:
        if stream is None:
            raise StreamDownloadError("Cannot download: stream is None")
        kind = "video" if stream.includes_video_track else "audio"
        try:
            if isinstance(stream, ptfStream) and not stream.is_sabr:
                downloaded = _download_ranges(stream, download_dir)
            else:
                # SABR uses a different transport managed by pytubefix.
                downloaded = stream.download(
                    output_path=str(download_dir), skip_existing=False, timeout=5, max_retries=0,
                )
        except RetryableStreamError:
            raise
        except Exception as exc:
            error_type = RetryableStreamError if _is_transient_transfer_error(exc) else StreamDownloadError
            raise error_type(f"Error downloading {kind} stream: {exc}") from exc

        if not downloaded:
            raise RetryableStreamError(f"No {kind} stream downloaded")
        path = Path(downloaded)
        if not path.is_file() or path.stat().st_size == 0:
            raise RetryableStreamError(f"Missing or empty {kind} stream")
        return path
