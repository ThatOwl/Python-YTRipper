"""Publish completed JSON documents without exposing partial queue or job state."""

import json
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile


def write_json(path: Path, payload: dict) -> None:
    with stage_json(path, payload):
        pass


@contextmanager
def stage_json(path: Path, payload: dict):
    """Allow a last validation after serialization and before atomic replacement."""
    temp = NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False)
    staged = Path(temp.name)
    try:
        with temp:
            json.dump(payload, temp, indent=2, ensure_ascii=False)
            temp.write("\n")
        yield staged
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)
