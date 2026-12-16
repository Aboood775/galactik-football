"""Load the YAML configuration (configs/default.yaml) with optional overrides."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "default.yaml"


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Return a new dict: `base` with `override` merged in recursively."""
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = deepcopy(value)
    return merged


def load_config(
    path: str | Path | None = None, overrides: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Load the default config, then a user config file on top, then overrides."""
    with DEFAULT_CONFIG_PATH.open(encoding="utf-8") as f:
        config: dict[str, Any] = yaml.safe_load(f) or {}
    if path is not None and Path(path).resolve() != DEFAULT_CONFIG_PATH:
        with Path(path).open(encoding="utf-8") as f:
            config = deep_merge(config, yaml.safe_load(f) or {})
    if overrides:
        config = deep_merge(config, overrides)
    return config


def pitch_dimensions(config: dict[str, Any]) -> tuple[float, float]:
    """(length_m, width_m) of the selected pitch preset."""
    pitch = config["pitch"]
    preset = pitch["presets"][pitch["preset"]]
    return float(preset["length_m"]), float(preset["width_m"])
