"""Alert configuration: built-in defaults, merged with per-station overrides.

Overrides are nested dicts with the same shape as DEFAULTS. Dicts merge key by
key; lists and plain values replace the default.
"""

from __future__ import annotations

import copy
from typing import Optional

DEFAULTS = {
    "thresholds": {
        "water_level": {"warn": 3.5, "alarm": 4.2},
        "wind": {"warn": 75.0, "alarm": 90.0},
        "temp": {"warn": 35.0, "alarm": 40.0},
    },
    "quiet_hours": [],  # UTC hours with no "warn" alerts, e.g. [0, 1, 2]
    "repeat_minutes": 60,  # minimum gap between two alerts of one level for one station+metric
    "enabled": True,
}


class ConfigError(ValueError):
    pass


def _merge(dst: dict, src: dict, path: str = "") -> None:
    for key, value in src.items():
        where = f"{path}.{key}" if path else key
        if key not in dst:
            raise ConfigError(f"unknown setting {where}")
        if isinstance(dst[key], dict):
            if not isinstance(value, dict):
                raise ConfigError(f"{where} must be a mapping")
            _merge(dst[key], value, where)
        else:
            dst[key] = value


def load(overrides: Optional[dict] = None) -> dict:
    """Defaults merged with `overrides`. The result is the caller's to change."""
    cfg = copy.deepcopy(DEFAULTS)
    _merge(cfg, overrides or {})
    _check(cfg)
    return cfg


def _check(cfg: dict) -> None:
    for metric, levels in cfg["thresholds"].items():
        if levels["warn"] > levels["alarm"]:
            raise ConfigError(f"thresholds.{metric}: warn is above alarm")
    for hour in cfg["quiet_hours"]:
        if not 0 <= int(hour) <= 23:
            raise ConfigError("quiet_hours must be UTC hours 0-23")


def for_station(station_key: str, overrides_by_station: dict) -> dict:
    return load(overrides_by_station.get(station_key))
