"""Reusable money and percentage calculations.

Trip costs are whole PKR amounts (``int``); monthly budget amounts are
``Decimal`` values with two decimal places. Using integers and ``Decimal``
(instead of ``float``) keeps every calculation exact, so "PKR 1 below the
budget" is always detected correctly.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

TWO_PLACES = Decimal("0.01")


def ceil_div(numerator: int, denominator: int) -> int:
    """Divide and round UP to a whole number (used for rooms and per-person costs)."""
    if denominator <= 0:
        raise ValueError("denominator must be greater than zero")
    return -(-numerator // denominator)


def apply_percent(amount: int, percent: int) -> int:
    """Return ``amount * percent / 100`` rounded half up to a whole number."""
    if amount < 0 or percent < 0:
        raise ValueError("amount and percent cannot be negative")
    return (amount * percent + 50) // 100


def percent_rounded_up(amount: int, percent: int) -> int:
    """Return ``amount * percent / 100`` rounded UP (used for the emergency allowance)."""
    if amount < 0 or percent < 0:
        raise ValueError("amount and percent cannot be negative")
    return ceil_div(amount * percent, 100)


def rooms_required(travellers: int, room_capacity: int) -> int:
    """Number of rooms needed: ceiling(travellers / room capacity)."""
    if travellers < 1:
        raise ValueError("travellers must be at least 1")
    if room_capacity < 1:
        raise ValueError("room capacity must be at least 1")
    return ceil_div(travellers, room_capacity)


def to_money(value) -> Decimal:
    """Convert a number or string to a Decimal rounded to two places."""
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def percentage(part: Decimal, whole: Decimal) -> Decimal:
    """Return ``part`` as a percentage of ``whole`` (two decimals); 0 when ``whole`` is 0."""
    if whole == 0:
        return Decimal("0.00")
    return (Decimal(part) / Decimal(whole) * 100).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def format_pkr(amount) -> str:
    """Format an amount as PKR with thousands separators (e.g. ``PKR 12,500``)."""
    sign = "-" if amount < 0 else ""
    amount = abs(amount)
    if isinstance(amount, Decimal):
        return f"{sign}PKR {amount:,.2f}"
    return f"{sign}PKR {int(amount):,}"
