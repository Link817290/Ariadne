"""Reporting module for order analytics."""

from typing import List, Dict, Tuple
from utils import calculate_total, calculate_total_with_tax, format_currency
from orders import Order, process_orders


def generate_daily_report(orders: List[Order]) -> str:
    """Generate a daily sales report."""
    if not orders:
        return "No orders to report."

    lines = ["=== Daily Sales Report ===", ""]

    for order in orders:
        subtotal = calculate_total(order.items)
        total = calculate_total_with_tax(order.items)
        lines.append(f"Order {order.order_id} ({order.customer_name}):")
        lines.append(f"  Items: {len(order.items)}")
        lines.append(f"  Subtotal: {format_currency(subtotal)}")
        lines.append(f"  Total (w/ tax): {format_currency(total)}")
        lines.append("")

    aggregates = process_orders(orders)
    lines.append("--- Summary ---")
    lines.append(f"Total Orders: {aggregates['order_count']}")
    lines.append(f"Grand Subtotal: {format_currency(aggregates['grand_subtotal'])}")
    lines.append(f"Grand Total: {aggregates['formatted']}")

    return "\n".join(lines)


def top_items_by_revenue(orders: List[Order], top_n: int = 5) -> List[Tuple[str, float]]:
    """Find the top N items by revenue across all orders."""
    revenue_map: Dict[str, float] = {}

    for order in orders:
        for item in order.items:
            name = item.get("name", "Unknown")
            item_revenue = calculate_total([item])
            revenue_map[name] = revenue_map.get(name, 0.0) + item_revenue

    sorted_items = sorted(revenue_map.items(), key=lambda x: x[1], reverse=True)
    return sorted_items[:top_n]


def calculate_average_order_value(orders: List[Order]) -> float:
    """Calculate the average order value (before tax)."""
    if not orders:
        return 0.0
    totals = [calculate_total(order.items) for order in orders]
    return round(sum(totals) / len(totals), 2)


def generate_revenue_breakdown(orders: List[Order]) -> Dict[str, float]:
    """Break down revenue by discount vs full-price items."""
    discounted_items = []
    full_price_items = []

    for order in orders:
        for item in order.items:
            if item.get("discount", 0.0) > 0:
                discounted_items.append(item)
            else:
                full_price_items.append(item)

    return {
        "discounted_revenue": calculate_total(discounted_items),
        "full_price_revenue": calculate_total(full_price_items),
        "total_revenue": calculate_total(discounted_items + full_price_items),
        "discounted_formatted": format_currency(calculate_total(discounted_items)),
        "full_price_formatted": format_currency(calculate_total(full_price_items)),
    }
