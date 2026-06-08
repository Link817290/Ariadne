"""Analytics module for processing event data."""

from collections import Counter
from datetime import datetime


def count_events_by_type(events: list[dict]) -> dict[str, int]:
    """Count events grouped by their type field."""
    return dict(Counter(e["type"] for e in events))


def filter_events_after(events: list[dict], after: datetime) -> list[dict]:
    """Return events that occurred after the given datetime."""
    return [e for e in events if datetime.fromisoformat(e["timestamp"]) > after]


def compute_daily_totals(events: list[dict]) -> dict[str, float]:
    """Sum event values by date."""
    totals: dict[str, float] = {}
    for e in events:
        date = e["timestamp"][:10]
        totals[date] = totals.get(date, 0.0) + e.get("value", 0.0)
    return totals
