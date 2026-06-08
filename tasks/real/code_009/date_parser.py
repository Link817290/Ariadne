"""Date parsing module with a buggy regex."""

import re
from typing import Optional, Dict, List


# BUG: This pattern accepts invalid dates:
# - Month 00 or month > 12 (e.g., month 13, 99)
# - Day 00 or day > 31 (e.g., day 32, 99)
# - It uses \d{2} which matches any two digits without range checking
# The regex itself cannot fully validate date ranges, but it should at least
# reject obviously invalid months (00, 13-99) and days (00, 32-99).
DATE_PATTERN = re.compile(
    r'^(\d{4})-(\d{2})-(\d{2})$'
)


def parse_date(date_str: str) -> Optional[Dict[str, int]]:
    """Parse a date string in YYYY-MM-DD format.

    Returns a dict with 'year', 'month', 'day' keys, or None if invalid.

    Validation rules:
    - Year: any 4-digit year (0000-9999 accepted for simplicity)
    - Month: 01-12 only
    - Day: 01-31 only (we don't validate per-month maximums)
    - Format must be exactly YYYY-MM-DD
    """
    if not isinstance(date_str, str):
        return None

    match = DATE_PATTERN.match(date_str)
    if not match:
        return None

    year = int(match.group(1))
    month = int(match.group(2))
    day = int(match.group(3))

    return {"year": year, "month": month, "day": day}


def is_valid_date(date_str: str) -> bool:
    """Check if a date string is valid."""
    return parse_date(date_str) is not None


def parse_dates(date_strings: List[str]) -> List[Optional[Dict[str, int]]]:
    """Parse multiple date strings."""
    return [parse_date(d) for d in date_strings]


def find_dates_in_text(text: str) -> List[str]:
    """Extract all valid YYYY-MM-DD dates from a text string."""
    candidates = re.findall(r'\d{4}-\d{2}-\d{2}', text)
    return [c for c in candidates if is_valid_date(c)]
