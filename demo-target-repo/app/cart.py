"""Shopping cart pricing, discount, and analytics utilities."""

from dataclasses import dataclass
from typing import List


@dataclass
class CartItem:
    name: str
    unit_price: float
    quantity: int


class ShoppingCart:
    """Represents a customer's shopping cart."""

    def __init__(self) -> None:
        self.items: List[CartItem] = []

    def add_item(self, name: str, unit_price: float, quantity: int = 1) -> None:
        if unit_price < 0:
            raise ValueError("unit_price must be non-negative")
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        self.items.append(CartItem(name=name, unit_price=unit_price, quantity=quantity))

    def total_quantity(self) -> int:
        return sum(item.quantity for item in self.items)

    def subtotal(self) -> float:
        return round(sum(item.unit_price * item.quantity for item in self.items), 2)

    def average_item_price(self) -> float:
        """Return the average price per unit across all items in the cart.

        Returns 0.0 when the cart is empty.
        """
        # BUG 1: ZeroDivisionError when cart is empty (total_quantity() == 0)
        return round(self.subtotal() / self.total_quantity(), 2)

    def apply_coupon(self, coupon_code: str) -> float:
        """Apply a promotional coupon code and return the discounted total.

        Supported coupons:
        - SAVE10: 10% off subtotal
        - SAVE20: 20% off subtotal
        """
        total = self.subtotal()
        code = coupon_code.strip().upper()
        if code == "SAVE10":
            return round(total * 0.90, 2)
        if code == "SAVE20":
            # BUG 2: Multiplies by 0.20 (80% off!) instead of 0.80 (20% off)
            return round(total * 0.20, 2)
        raise ValueError(f"Unsupported coupon code: {coupon_code}")
