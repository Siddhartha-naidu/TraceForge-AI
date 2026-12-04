"""Test suite for demo-target-repo (12 tests: 9 pass, 3 fail initially)."""

import pytest

from app.auth import is_token_valid
from app.cart import ShoppingCart


def test_add_single_item_subtotal():
    cart = ShoppingCart()
    cart.add_item("Keyboard", 75.0, 1)
    assert cart.subtotal() == 75.0


def test_add_multiple_items_quantity_and_subtotal():
    cart = ShoppingCart()
    cart.add_item("Mouse", 25.0, 2)
    cart.add_item("USB-C Cable", 10.0, 3)
    assert cart.total_quantity() == 5
    assert cart.subtotal() == 80.0


def test_negative_price_raises():
    cart = ShoppingCart()
    with pytest.raises(ValueError):
        cart.add_item("Invalid", -5.0, 1)


def test_non_positive_quantity_raises():
    cart = ShoppingCart()
    with pytest.raises(ValueError):
        cart.add_item("Invalid", 10.0, 0)


def test_average_item_price_non_empty():
    cart = ShoppingCart()
    cart.add_item("Notebook", 10.0, 2)
    cart.add_item("Pen", 5.0, 2)
    assert cart.average_item_price() == 7.5


def test_average_item_price_empty_cart():
    """Fails initially with ZeroDivisionError."""
    cart = ShoppingCart()
    assert cart.average_item_price() == 0.0


def test_apply_coupon_save10():
    cart = ShoppingCart()
    cart.add_item("Monitor", 200.0, 1)
    assert cart.apply_coupon("save10") == 180.0


def test_apply_coupon_save20():
    """Fails initially because SAVE20 charges 20% instead of discounting 20%."""
    cart = ShoppingCart()
    cart.add_item("Monitor", 200.0, 1)
    assert cart.apply_coupon("SAVE20") == 160.0


def test_apply_invalid_coupon_raises():
    cart = ShoppingCart()
    cart.add_item("Monitor", 200.0, 1)
    with pytest.raises(ValueError):
        cart.apply_coupon("INVALID")


def test_token_valid_before_expiry():
    assert is_token_valid(issued_at=1000, ttl_seconds=60, current_time=1059) is True


def test_token_invalid_at_exact_expiry():
    """Fails initially due to <= off-by-one boundary check."""
    assert is_token_valid(issued_at=1000, ttl_seconds=60, current_time=1060) is False


def test_token_invalid_before_issue_time():
    assert is_token_valid(issued_at=1000, ttl_seconds=60, current_time=999) is False
