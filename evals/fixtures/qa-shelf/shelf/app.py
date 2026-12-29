"""Wires the stores together and starts the web server (the HTTP handlers are in a separate package)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import load_config
from .docs import DocStore
from .members import Member, list_members
from .users import UserStore


@dataclass
class App:
    host: str
    port: int
    users: UserStore
    docs: DocStore
    data_dir: Path

    def members(self) -> list[Member]:
        return list_members(self.users)


def create_app(config_path: Path) -> App:
    host, port, data_dir = load_config(config_path)
    return App(host=host, port=port, users=UserStore(data_dir), docs=DocStore(data_dir), data_dir=data_dir)
