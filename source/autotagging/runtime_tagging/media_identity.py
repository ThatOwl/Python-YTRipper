"""Bind automatic metadata writes to a download and its exact file contents."""

import hashlib
import json
import os
import stat
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO, Iterator

from utility.atomic_json import write_json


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


def _read_record(queue_dir: Path, path: Path) -> dict:
    try:
        record = json.loads(_record_path(queue_dir, path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def remember_download(queue_dir: Path, path: Path, url: str, digest: str, *, receipt: dict | None = None) -> None:
    record = _record_path(queue_dir, path)
    record.parent.mkdir(parents=True, exist_ok=True)
    data = {"url": url, "sha256": digest}
    if receipt is not None:
        data["write_receipt"] = receipt
    write_json(record, data)


def verified_digest(queue_dir: Path, path: Path, url: str) -> str:
    record = _read_record(queue_dir, path)
    digest = media_digest(path)
    if not url or record.get("url") != url or record.get("sha256") != digest:
        raise ValueError(f"Cannot verify source for automatic tagging. Preserved existing file: {path}")
    return digest


def write_identity(payload: dict, handle: BinaryIO) -> dict:
    """Identify one requested edit and the file it produced within this session."""
    info = os.fstat(handle.fileno())
    return {
        "session_id": payload["session_id"],
        "file": [info.st_dev, info.st_ino, info.st_mtime_ns],
        "tags": {key: payload["resolved_tags"].get(key, "") for key in ("artist", "title", "album", "track")},
    }


def matching_write(queue_dir: Path, path: Path, handle: BinaryIO, digest: str, payload: dict) -> dict | None:
    record = _read_record(queue_dir, path)
    receipt = record.get("write_receipt")
    url = payload["source"]["url"]
    if (not url or not payload.get("session_id") or not isinstance(receipt, dict)
            or record.get("url") != url or record.get("sha256") != digest
            # Duplicates may be queued either before or after the first write.
            or payload["media_sha256"] not in (receipt.get("input_sha256"), digest)
            or receipt.get("identity") != write_identity(payload, handle)):
        return None
    result = receipt.get("result")
    if isinstance(result, dict) and result.get("success") is True and isinstance(result.get("wrote_fields"), list):
        return result
    return None


def _install_if_absent(source: Path, destination: Path) -> None:
    # Windows rename refuses an occupied destination. POSIX rename overwrites it.
    if os.name == "nt":
        source.rename(destination)
    else:
        os.link(source, destination, follow_symlinks=False)
        source.unlink()


@contextmanager
def publish_edit(path: Path, staged: Path, original: os.stat_result, expected: str) -> Iterator[Path]:
    """Yield the recovery path and retain the original inode even after success."""
    backup = staged.parent / path.name
    if os.name != "nt":
        # Fail before moving the original on volumes without hard links.
        probe = staged.with_suffix(".link-test")
        os.link(staged, probe)
        probe.unlink()
    path.rename(backup)
    try:
        # A non-participating writer may have won the race with rename.
        if not os.path.samestat(original, backup.lstat()) or media_digest(backup) != expected:
            raise ValueError(f"Media changed during publication: {path}")
        _install_if_absent(staged, path)
    except BaseException:
        try:
            _install_if_absent(backup, path)
        except OSError as exc:
            raise OSError(f"Cannot restore {path}. Recover displaced media from {backup}") from exc
        raise
    # Installation alone does not establish that the edited file is intact.
    # Never restore over a potentially unrelated file at the public path.
    recovery = staged.parent / "media.original"
    try:
        if media_digest(backup) != expected:
            raise OSError("Original edited through an open handle")
        yield recovery
        # Compare again across verification of the public output. An open
        # writer can save without changing the file ID or even the size.
        with backup.open("rb") as displaced:
            if (not os.path.samestat(original, os.fstat(displaced.fileno()))
                    or digest_handle(backup, displaced) != expected):
                raise OSError("Original changed during output verification")
        # Never discard the inode. Even a save after worker exit must be
        # recoverable. Use a non-media suffix to avoid recursive audio scans.
        _install_if_absent(backup, recovery)
    except (OSError, ValueError) as exc:
        raise OSError(f"{exc}. Recover displaced media from {backup}") from exc
