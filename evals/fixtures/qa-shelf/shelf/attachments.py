"""Files attached to documents: <data>/files/<doc id>/<name>."""

from __future__ import annotations

from pathlib import Path

from .storage import write_atomic


def safe_name(name: str) -> str:
    """The last part of an uploaded file name; refuses names that are empty or only dots."""
    name = name.replace("\\", "/").split("/")[-1].strip()
    if not name or set(name) == {"."}:
        raise ValueError(f"bad attachment name {name!r}")
    return name


def attachment_path(data_dir: Path, doc_id: str, name: str) -> Path:
    if not doc_id.isalnum():
        raise ValueError(f"bad document id {doc_id!r}")
    return Path(data_dir) / "files" / doc_id / safe_name(name)


def save_attachment(data_dir: Path, doc_id: str, name: str, data: bytes) -> Path:
    target = attachment_path(data_dir, doc_id, name)
    if target.exists():
        raise FileExistsError(target.name)
    write_atomic(target, data)
    return target


def list_attachments(data_dir: Path, doc_id: str) -> list[str]:
    folder = Path(data_dir) / "files" / doc_id
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []
