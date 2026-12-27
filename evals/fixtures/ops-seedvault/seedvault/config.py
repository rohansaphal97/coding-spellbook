"""Settings from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class Settings:
    db_path: str = "data/seedvault.db"
    host: str = "127.0.0.1"
    port: int = 8080

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "Settings":
        environ = os.environ if environ is None else environ
        try:
            port = int(environ.get("SEEDVAULT_PORT", "8080"))
        except ValueError:
            raise ValueError("SEEDVAULT_PORT must be an integer") from None
        return cls(db_path=environ.get("SEEDVAULT_DB", "data/seedvault.db"),
                   host=environ.get("SEEDVAULT_HOST", "127.0.0.1"), port=port)
