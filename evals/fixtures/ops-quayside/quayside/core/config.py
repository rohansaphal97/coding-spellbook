"""Settings for the quayside services, read from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class Settings:
    service: str
    db_path: str
    host: str = "127.0.0.1"
    port: int = 8080
    api_token: str = ""
    upstream_token: str = ""
    spool_dir: str = ""
    poll_seconds: float = 2.0
    record_delay: float = 0.0


def load_settings(service: str, environ: Mapping[str, str] | None = None) -> Settings:
    """The settings of one service ("api" or "worker")."""
    env = os.environ if environ is None else environ
    if service == "api":
        return Settings(service="api", db_path=env["QUAYSIDE_DB_PATH"],
                        host=env.get("QUAYSIDE_HOST", "127.0.0.1"),
                        port=int(env.get("QUAYSIDE_PORT", "8080")),
                        api_token=env["QUAYSIDE_API_TOKEN"])
    if service == "worker":
        return Settings(service="worker", db_path=env["QUAYSIDE_DB_PATH"],
                        spool_dir=env["QUAYSIDE_SPOOL_DIR"],
                        upstream_token=env["QUAYSIDE_UPSTREAM_TOKEN"],
                        poll_seconds=float(env.get("QUAYSIDE_POLL_SECONDS", "2")),
                        record_delay=float(env.get("QUAYSIDE_RECORD_DELAY", "0")))
    raise ValueError(f"unknown service {service!r}")
