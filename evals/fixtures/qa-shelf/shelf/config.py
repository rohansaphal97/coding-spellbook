"""Settings from shelf.ini.

    [server]
    host = 127.0.0.1
    port = 8060

    [storage]
    data_dir = /srv/shelf
"""

from __future__ import annotations

import configparser
from pathlib import Path


def load_config(path: Path) -> tuple[str, int, Path]:
    """(host, port, data folder)."""
    cp = configparser.ConfigParser()
    if not cp.read(path, encoding="utf-8"):
        raise FileNotFoundError(path)
    host = cp.get("server", "host", fallback="127.0.0.1")
    port = cp.getint("server", "port", fallback=8060)
    data_dir = Path(cp.get("storage", "data_dir"))
    return host, port, data_dir
