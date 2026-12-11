import re
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import abort


def decimal_value(value, field, maximum=Decimal("99999999.99")):
    try:
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            raise ValueError
        result = Decimal(str(value))
        if not result.is_finite() or not 0 <= result <= maximum or result.as_tuple().exponent < -2:
            raise ValueError
        return result.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        abort(400, description=f"{field} must be between 0 and {maximum} with at most two decimal places.")


def date_value(value, field):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        abort(400, description=f"{field} must use YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        abort(400, description=f"{field} must be a valid calendar date.")


def record_id(value, field):
    if type(value) is not int or not 1 <= value <= 2147483647:
        abort(400, description=f"{field} must be a positive integer.")
    return value
