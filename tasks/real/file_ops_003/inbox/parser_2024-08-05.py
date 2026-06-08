"""CSV and JSON parser with validation."""

import csv
import json
from typing import Any


def parse_csv(filepath: str) -> list[dict[str, Any]]:
    """Parse a CSV file into a list of dictionaries."""
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def parse_json(filepath: str) -> dict[str, Any]:
    """Parse a JSON file into a dictionary."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_schema(data: dict, required_keys: list[str]) -> bool:
    """Check that all required keys are present."""
    return all(key in data for key in required_keys)
