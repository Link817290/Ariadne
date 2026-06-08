"""Utility functions for order processing."""

from typing import List, Dict, Optional


def calculate_total(items: List[Dict[str, float]]) -> float:
    """Calculate the total price for a list of items.

    Each item dict should have 'price' and 'quantity' keys.
    An optional 'discount' key (0.0–1.0) applies a percentage discount.
    """
    total = 0.0
    for item in items:
        price = item.get("price", 0.0)
        quantity = item.get("quantity", 1)
        discount = item.get("discount", 0.0)
        subtotal = price * quantity * (1 - discount)
        total += subtotal
    return round(total, 2)


def calculate_total_with_tax(items: List[Dict[str, float]], tax_rate: float = 0.08) -> float:
    """Calculate total including tax, using calculate_total internally."""
    subtotal = calculate_total(items)
    return round(subtotal * (1 + tax_rate), 2)


def format_currency(amount: float, symbol: str = "$") -> str:
    """Format a numeric amount as a currency string."""
    return f"{symbol}{amount:,.2f}"


def apply_bulk_discount(items: List[Dict[str, float]], threshold: int = 10, discount: float = 0.05) -> List[Dict[str, float]]:
    """Apply a bulk discount to items with quantity above threshold.

    Returns a new list of items with the discount applied.
    Uses calculate_total internally to verify totals.
    """
    modified = []
    for item in items:
        new_item = dict(item)
        if new_item.get("quantity", 1) >= threshold:
            existing_discount = new_item.get("discount", 0.0)
            new_item["discount"] = min(existing_discount + discount, 1.0)
        modified.append(new_item)
    # Log the difference
    original = calculate_total(items)
    discounted = calculate_total(modified)
    _log_discount_applied(original, discounted)
    return modified


def _log_discount_applied(original: float, discounted: float) -> None:
    """Internal logging for bulk discount application."""
    savings = original - discounted
    if savings > 0:
        pass  # In production, this would log to a file
