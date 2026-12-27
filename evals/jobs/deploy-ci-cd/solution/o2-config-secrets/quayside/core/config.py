"""Settings for the quayside services (docs/runbook.rst, "Configuration").

A setting NAME comes from the variable NAME, or from the file named in NAME_FILE, or from the systemd
credential $CREDENTIALS_DIRECTORY/<name in lower case>. Problems are collected and raised together as
ConfigError, which the entry points turn into `config error: ...` lines and exit status 78.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from typing import Mapping

EX_CONFIG = 78
SECRETS = ("api_token", "upstream_token")


class ConfigError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Settings:
    service: str
    db_path: str
    host: str = "127.0.0.1"
    port: int = 8080
    api_token: str = field(default="", repr=False)
    upstream_token: str = field(default="", repr=False)
    spool_dir: str = ""
    poll_seconds: float = 2.0
    record_delay: float = 0.0

    def masked(self) -> dict:
        return {f.name: ("***" if f.name in SECRETS and getattr(self, f.name) else getattr(self, f.name))
                for f in fields(self)}

    def __repr__(self) -> str:
        return "Settings(" + ", ".join(f"{k}={v!r}" for k, v in self.masked().items()) + ")"

    __str__ = __repr__


class _Reader:
    def __init__(self, env: Mapping[str, str]):
        self.env = env
        self.problems: list[str] = []

    def get(self, name: str, default: str | None = None) -> str | None:
        file_var = f"{name}_FILE"
        if name in self.env and file_var in self.env:
            self.problems.append(f"{name}: both {name} and {file_var} are set; set only one")
            return None
        if name in self.env:
            return self.env[name]
        if file_var in self.env:
            return self._read(file_var, self.env[file_var])
        creds = self.env.get("CREDENTIALS_DIRECTORY")
        if creds:
            path = os.path.join(creds, name.lower())
            if os.path.exists(path):
                return self._read(name, path)
        if default is None:
            self.problems.append(f"{name}: is not set")
        return default

    def _read(self, label: str, path: str) -> str | None:
        try:
            with open(path, encoding="utf-8", newline="") as f:
                value = f.read()
        except OSError as exc:
            self.problems.append(f"{label}: cannot read {path} ({exc.strerror})")
            return None
        if value.endswith("\r\n"):
            return value[:-2]
        return value[:-1] if value.endswith("\n") else value

    def number(self, name: str, default: str, kind=float, low=None, high=None):
        raw = self.get(name, default)
        if raw is None:
            return None
        try:
            val = kind(raw)
        except ValueError:
            self.problems.append(f"{name}: must be a number, got {raw!r}")
            return None
        if (low is not None and val < low) or (high is not None and val > high):
            self.problems.append(f"{name}: must be between {low} and {high}")
            return None
        return val


def load_settings(service: str, environ: Mapping[str, str] | None = None) -> Settings:
    """The settings of one service ("api" or "worker"); raises ConfigError with every problem found."""
    r = _Reader(os.environ if environ is None else environ)
    db_path = r.get("QUAYSIDE_DB_PATH")
    if service == "api":
        values = dict(service="api", db_path=db_path, host=r.get("QUAYSIDE_HOST", "127.0.0.1"),
                      port=r.number("QUAYSIDE_PORT", "8080", int, 1, 65535),
                      api_token=r.get("QUAYSIDE_API_TOKEN"))
    elif service == "worker":
        values = dict(service="worker", db_path=db_path, spool_dir=r.get("QUAYSIDE_SPOOL_DIR"),
                      upstream_token=r.get("QUAYSIDE_UPSTREAM_TOKEN"),
                      poll_seconds=r.number("QUAYSIDE_POLL_SECONDS", "2", float, 0),
                      record_delay=r.number("QUAYSIDE_RECORD_DELAY", "0", float, 0))
    else:
        raise ValueError(f"unknown service {service!r}")
    if r.problems:
        raise ConfigError(r.problems)
    return Settings(**values)


def load_or_exit(service: str, argv: list[str]) -> Settings:
    """Entry-point helper: print `config error:` lines and exit 78 on bad config; handle --check-config."""
    import sys
    try:
        settings = load_settings(service)
    except ConfigError as exc:
        for p in exc.problems:
            print(f"config error: {p}", file=sys.stderr)
        raise SystemExit(EX_CONFIG)
    if "--check-config" in argv:
        print("config ok")
        raise SystemExit(0)
    return settings
