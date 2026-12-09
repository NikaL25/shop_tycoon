"""Decimal helper functions for exact financial and demand calculations."""

from decimal import Decimal, ROUND_HALF_UP


TWO_PLACES = Decimal("0.01")
FOUR_PLACES = Decimal("0.0001")
ZERO = Decimal("0.00")


def to_money(value: Decimal | int | str) -> Decimal:
    """Convert a numeric value to a 2-decimal-place money Decimal using ROUND_HALF_UP."""
    if isinstance(value, float):
        # Convert floats via string to avoid binary representation artifacts if ever passed
        value = str(value)
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def to_unit_cost(value: Decimal | int | str) -> Decimal:
    """Convert a unit cost to 4 decimal places to preserve weighted-average accuracy."""
    if isinstance(value, float):
        value = str(value)
    return Decimal(value).quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)


def to_demand(value: Decimal | int | str) -> Decimal:
    """Convert a demand forecast metric to 2 decimal places."""
    if isinstance(value, float):
        value = str(value)
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
