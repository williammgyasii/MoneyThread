import datetime as dt
from decimal import Decimal


def money(value: Decimal | None) -> str | None:
    """Money leaves as a string: JSON numbers are floats, and floats can't hold cents exactly."""
    return None if value is None else f"{value:.2f}"


def percent(value: Decimal | None) -> str | None:
    """29.990 → "29.99", 6.100 → "6.1": as precise as the bank gave it, without padding."""
    return None if value is None else format(value.normalize(), "f")


def month(first_day: dt.date) -> str:
    return first_day.strftime("%Y-%m")
