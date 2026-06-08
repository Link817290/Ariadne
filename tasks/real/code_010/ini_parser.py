"""
INI-like config parser.

Supports:
  - [section] headers
  - key=value and key = value pairs within sections
  - Top-level key=value pairs (placed in a "__global__" section)
  - Comments starting with ; or #
  - Blank lines ignored

Example:
    # Global
    app_name=MyApp
    version=1.0

    [database]
    host=localhost
    port=5432
    name=mydb

    [logging]
    level=DEBUG
    file=app.log
"""

from __future__ import annotations
import re
from typing import Any


class IniParseError(Exception):
    """Raised when INI-like config cannot be parsed."""
    pass


_SECTION_RE = re.compile(r"^\[([^\]]+)\]$")


def parse_ini(text: str) -> dict[str, Any]:
    """
    Parse an INI-like config string into a nested dict.

    Top-level keys (before any section header) are stored under "__global__".
    Each [section] maps to a dict of string key-value pairs.
    """
    result: dict[str, Any] = {}
    current_section: str = "__global__"
    result[current_section] = {}

    lines = text.splitlines()

    for lineno, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()

        # Skip blank lines and comments
        if not line or line.startswith("#") or line.startswith(";"):
            continue

        # Check for section header
        m = _SECTION_RE.match(line)
        if m:
            current_section = m.group(1).strip()
            if current_section not in result:
                result[current_section] = {}
            continue

        # Key=value pair
        if "=" not in line:
            raise IniParseError(
                f"Line {lineno}: expected 'key=value' or '[section]'"
            )

        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()

        if not key:
            raise IniParseError(f"Line {lineno}: empty key")

        result[current_section][key] = value

    # Remove __global__ if empty
    if not result["__global__"]:
        del result["__global__"]

    return result


def parse_ini_file(filepath: str) -> dict[str, Any]:
    """Read and parse an INI-like config file."""
    with open(filepath, "r", encoding="utf-8") as f:
        return parse_ini(f.read())
