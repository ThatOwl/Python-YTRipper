"""Bind automatic metadata writes to a download and its exact file contents."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


def media_digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(f"Expected a single, regular media file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _record_path(queue_dir: Path, path: Path) -> Path:
    key = hashlib.sha256(str(path.resolve()).encode()).hexdigest()
    return queue_dir / "media-identity" / f"{key}.json"


def remember_download(queue_dir: Path, path: Path, url: str, digest: str) -> None:
    record = _record_path(queue_dir, path)
    record.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=record.parent, delete=False, encoding="utf-8") as handle:
        json.dump({"url": url, "sha256": digest}, handle)
    Path(handle.name).replace(record)


def verified_digest(queue_dir: Path, path: Path, url: str) -> str:
    record = _record_path(queue_dir, path)
    digest = media_digest(path)
    if not url or not record.is_file() or json.loads(record.read_text(encoding="utf-8")) != {
        "url": url, "sha256": digest,
    }:
        raise ValueError(f"Cannot verify source for automatic tagging. Preserved existing file: {path}")
    return digest
