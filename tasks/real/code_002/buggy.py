"""JSON config merger - merges multiple JSON configs with deep merge.

BUG: Several bugs. Fix them so validate.py passes.
"""

import json
from pathlib import Path


def deep_merge(base: dict, override: dict) -> dict:
    """Deep merge override into base. Override values take precedence."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        elif key in result and isinstance(result[key], list) and isinstance(value, list):
            result[key] = result[key]  # BUG: should concatenate, not keep base
        else:
            result[key] = value
    return result


def load_configs(config_paths: list[str]) -> dict:
    """Load and merge multiple config files. Later files override earlier ones."""
    merged = {}
    for path in config_paths:
        with open(path, "r") as f:
            config = json.load(f)
            merged = deep_merge(config, merged)  # BUG: args reversed, should be (merged, config)
    return merged


def validate_config(config: dict, required_keys: list[str]) -> list[str]:
    """Return list of missing required keys (supports dot notation like 'db.host')."""
    missing = []
    for key in required_keys:
        parts = key.split(".")
        current = config
        found = True
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                found = False
        if not found:
            missing.append(key)
    return missing


def save_config(config: dict, output_path: str):
    """Save config to JSON file."""
    with open(output_path, "w") as f:
        json.dump(config, f, indent=2)
