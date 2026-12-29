"""Documents: one JSON file per document in <data>/docs/<id>.json."""

from __future__ import annotations

import time
import uuid
from pathlib import Path

from .storage import read_json, write_json


class DocStore:
    def __init__(self, data_dir: Path):
        self.root = Path(data_dir) / "docs"

    def _path(self, doc_id: str) -> Path:
        if not doc_id or not all(c in "0123456789abcdef" for c in doc_id):
            raise ValueError(f"bad document id {doc_id!r}")
        return self.root / f"{doc_id}.json"

    def create(self, author: str, title: str, body: str) -> str:
        doc_id = uuid.uuid4().hex
        write_json(self._path(doc_id), {"author": author, "title": title, "body": body,
                                        "updated": time.time()})
        return doc_id

    def get(self, doc_id: str) -> dict | None:
        return read_json(self._path(doc_id), None)

    def update(self, doc_id: str, body: str) -> None:
        doc = self.get(doc_id)
        if doc is None:
            raise KeyError(doc_id)
        doc.update(body=body, updated=time.time())
        write_json(self._path(doc_id), doc)

    def search(self, words: str) -> list[str]:
        """Ids of documents whose title or body holds every word (case does not matter)."""
        wanted = words.lower().split()
        hits = []
        for path in sorted(self.root.glob("*.json")):
            doc = read_json(path, {})
            text = f"{doc.get('title', '')} {doc.get('body', '')}".lower()
            if all(w in text for w in wanted):
                hits.append(path.stem)
        return hits
