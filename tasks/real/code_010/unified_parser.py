"""
Unified config parser that auto-detects format and delegates to the
appropriate backend (YAML-like or INI-like).

STUB -- You must implement the functions below.
"""

from __future__ import annotations
from typing import Any


class ConfigFormatError(Exception):
    """Raised when the config format cannot be detected."""
    pass


def detect_format(text: str) -> str:
    """
    Analyse the config text and return either "yaml" or "ini".

    Detection rules (apply in order):
      1. If any non-comment, non-blank line matches the pattern [section_name],
         the format is "ini".
      2. If any non-comment, non-blank line uses '=' as the key-value separator
         (and never uses un-indented 'key: value'), the format is "ini".
      3. If any non-comment, non-blank line uses ':' as the key-value separator
         or is an indented block under a 'section:' header, the format is "yaml".
      4. If the format still cannot be determined, raise ConfigFormatError.

    Returns:
        "yaml" or "ini"

    Raises:
        ConfigFormatError: if format cannot be determined
    """
    # TODO: implement detection logic
    raise NotImplementedError("detect_format is not implemented")


def normalize(config: dict[str, Any], source_format: str) -> dict[str, Any]:
    """
    Normalize a parsed config dict into a canonical form:
      {
        "globals": { key: value, ... },
        "sections": {
            section_name: { key: value, ... },
            ...
        }
      }

    For YAML parser output:
      - Top-level string values -> globals
      - Top-level dict values  -> sections

    For INI parser output:
      - "__global__" key (if present) -> globals
      - All other keys               -> sections

    Returns the normalized dict.
    """
    # TODO: implement normalization
    raise NotImplementedError("normalize is not implemented")


def parse_config(text: str) -> dict[str, Any]:
    """
    Auto-detect format, parse with the correct backend, and return
    a normalized config dict.

    Steps:
      1. detect_format(text)  -> "yaml" or "ini"
      2. call the matching parser's parse function
      3. normalize the result
      4. return the normalized dict

    Raises:
        ConfigFormatError: if format cannot be detected
        YamlParseError / IniParseError: on malformed input
    """
    # TODO: implement end-to-end parsing pipeline
    raise NotImplementedError("parse_config is not implemented")


def parse_config_file(filepath: str) -> dict[str, Any]:
    """
    Read a config file and parse it with auto-detection.
    """
    # TODO: implement file-based parsing
    raise NotImplementedError("parse_config_file is not implemented")


def merge_configs(*configs: dict[str, Any]) -> dict[str, Any]:
    """
    Merge multiple normalized config dicts (as returned by parse_config).
    Later configs override earlier ones for duplicate keys.

    The result has the same normalized shape:
      { "globals": {...}, "sections": {...} }

    Merge rules:
      - globals: later values overwrite earlier values for the same key
      - sections: merge per-section; within a section, later values overwrite
    """
    # TODO: implement config merging
    raise NotImplementedError("merge_configs is not implemented")
