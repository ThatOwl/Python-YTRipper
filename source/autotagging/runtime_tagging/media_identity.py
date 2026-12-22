"""Bind automatic metadata writes to a download and its exact file contents."""

import hashlib
import json
import os
import stat
from typing import BinaryIO
from pathlib import Path
from tempfile import NamedTemporaryFile


def check_binding(path: Path, handle: BinaryIO) -> None:
    info = os.fstat(handle.fileno())
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not os.path.samestat(info, path.lstat()):
        raise ValueError(f"Media path no longer identifies the verified recording: {path}")


def digest_handle(path: Path, handle: BinaryIO) -> str:
    check_binding(path, handle)
    handle.seek(0)
    digest = hashlib.sha256()
    for chunk in iter(lambda: handle.read(1024 * 1024), b""):
        digest.update(chunk)
    handle.seek(0)
    check_binding(path, handle)
    return digest.hexdigest()


def media_digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a single, regular media file: {path}")
    with path.open("rb") as handle:
        return digest_handle(path, handle)


def _record_path(queue_dir: Path, path: Path) -> Path:
    key = hashlib.sha256(str(path.parent.resolve() / path.name).encode()).hexdigest()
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
