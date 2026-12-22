"""Publish completed JSON documents without exposing partial queue or job state."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile


def write_json(path: Path, payload: dict) -> None:
    temp = NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False)
    staged = Path(temp.name)
    try:
        with temp:
            json.dump(payload, temp, indent=2, ensure_ascii=False)
            temp.write("\n")
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)
