"""Load and save the inventory as one JSON file."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from .models import Item

VERSION = 1


def load(path: Path) -> list[Item]:
    p = Path(path)
    if not p.exists():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    if data.get("version") != VERSION:
        raise ValueError(f"{p}: unknown inventory version {data.get('version')!r}")
    return [Item.from_dict(d) for d in data["items"]]


def save(path: Path, items: list[Item]) -> None:
    """Write to a temporary file in the same folder, then rename it into place."""
    p = Path(path)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=p.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"version": VERSION, "items": [i.to_dict() for i in items]}, fh, indent=2)
        os.replace(tmp, p)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
