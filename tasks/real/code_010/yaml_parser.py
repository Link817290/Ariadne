"""
YAML-like config parser (simplified).

Supports:
  - Top-level key: value pairs
  - Sections denoted by "section_name:" on its own line, followed by indented key: value pairs
  - Comments starting with #
  - Blank lines ignored

Example:
    # Global settings
    app_name: MyApp
    version: 1.0

    database:
        host: localhost
        port: 5432
        name: mydb

    logging:
        level: DEBUG
        file: app.log
"""

from __future__ import annotations
from typing import Any


class YamlParseError(Exception):
    """Raised when YAML-like config cannot be parsed."""
    pass


def parse_yaml(text: str) -> dict[str, Any]:
    """
    Parse a simplified YAML-like config string into a nested dict.

    Returns a dict where top-level keys map to string values, and
    section keys map to dicts of string key-value pairs.
    """
    result: dict[str, Any] = {}
    current_section: str | None = None
    lines = text.splitlines()

    for lineno, raw_line in enumerate(lines, start=1):
        # Strip trailing whitespace but preserve leading whitespace for indent detection
        line = raw_line.rstrip()

        # Skip blank lines and comments
        if not line or line.lstrip().startswith("#"):
            continue

        indent = len(line) - len(line.lstrip())

        stripped = line.strip()

        if indent > 0:
            # Indented line -> belongs to current section
            if current_section is None:
                raise YamlParseError(
                    f"Line {lineno}: indented line without a section header"
                )
            if ":" not in stripped:
                raise YamlParseError(
                    f"Line {lineno}: expected 'key: value' inside section"
                )
            key, _, value = stripped.partition(":")
            key = key.strip()
            value = value.strip()
            if not key:
                raise YamlParseError(f"Line {lineno}: empty key")
            result[current_section][key] = value

        else:
            # Non-indented line
            if ":" not in stripped:
                raise YamlParseError(
                    f"Line {lineno}: expected 'key: value' or 'section:'"
                )
            key, _, value = stripped.partition(":")
            key = key.strip()
            value = value.strip()

            if not key:
                raise YamlParseError(f"Line {lineno}: empty key")

            if value == "":
                # Section header (e.g., "database:")
                current_section = key
                result[current_section] = {}
            else:
                # Top-level key-value pair
                current_section = None
                result[key] = value

    return result


def parse_yaml_file(filepath: str) -> dict[str, Any]:
    """Read and parse a YAML-like config file."""
    with open(filepath, "r", encoding="utf-8") as f:
        return parse_yaml(f.read())
