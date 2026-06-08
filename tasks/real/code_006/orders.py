"""Order processing module."""

from typing import List, Dict, Optional
from utils import calculate_total, calculate_total_with_tax, format_currency, apply_bulk_discount


class Order:
    """Represents a customer order."""

    def __init__(self, order_id: str, customer_name: str, items: Optional[List[Dict[str, float]]] = None):
        self.order_id = order_id
        self.customer_name = customer_name
        self.items = items or []
        self._cached_total: Optional[float] = None

    def add_item(self, name: str, price: float, quantity: int = 1, discount: float = 0.0) -> None:
        """Add an item to the order."""
        self.items.append({
            "name": name,
            "price": price,
            "quantity": quantity,
            "discount": discount,
        })
        self._cached_total = None  # Invalidate cache

    def get_subtotal(self) -> float:
        """Get order subtotal before tax."""
        if self._cached_total is None:
            self._cached_total = calculate_total(self.items)
        return self._cached_total

    def get_total_with_tax(self, tax_rate: float = 0.08) -> float:
        """Get order total including tax."""
        return calculate_total_with_tax(self.items, tax_rate)

    def get_formatted_total(self) -> str:
        """Get the total formatted as currency."""
        return format_currency(self.get_subtotal())

    def apply_bulk_discounts(self, threshold: int = 10, discount: float = 0.05) -> None:
        """Apply bulk discounts to qualifying items."""
        self.items = apply_bulk_discount(self.items, threshold, discount)
        self._cached_total = None

    def get_summary(self) -> Dict:
        """Generate an order summary dict."""
        subtotal = calculate_total(self.items)
        total = calculate_total_with_tax(self.items)
        return {
            "order_id": self.order_id,
            "customer": self.customer_name,
            "item_count": len(self.items),
            "subtotal": format_currency(subtotal),
            "total": format_currency(total),
        }


def process_orders(orders: List[Order]) -> Dict[str, float]:
    """Process multiple orders and return aggregate totals."""
    all_items = []
    for order in orders:
        all_items.extend(order.items)

    grand_total = calculate_total(all_items)
    grand_total_tax = calculate_total_with_tax(all_items)

    return {
        "grand_subtotal": grand_total,
        "grand_total": grand_total_tax,
        "order_count": len(orders),
        "formatted": format_currency(grand_total_tax),
    }
