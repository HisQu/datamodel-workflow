"""ECMAScript's Number spelling (RFC 8785 section 3.2.2.3), which both the canonical form
(`rfc8785`) and the readable layout (`readable`) write numbers in. Standard library only, so the
readable layout loads on bare Python (scripts/check_json_layout.py, one of the gate's quick
checks)."""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Final

_LARGEST_PLAIN_EXPONENT: Final = 21
_SMALLEST_PLAIN_EXPONENT: Final = -6


def ecmascript_number_text(number: float) -> str:
    """ECMAScript's Number::toString for a finite double."""
    if not math.isfinite(number):
        message = "Out of range float values are not JSON compliant: NaN or infinity"
        raise ValueError(message)
    if number == 0:
        return "0"
    sign = "-" if number < 0 else ""
    decimal = Decimal(repr(abs(number)))
    _sign, digit_tuple, exponent = decimal.as_tuple()
    assert isinstance(exponent, int)  # noqa: S101 - a finite Decimal has an integer exponent
    digits = "".join(str(digit) for digit in digit_tuple).rstrip("0")
    exponent += len("".join(str(digit) for digit in digit_tuple)) - len(digits)
    digits = digits.lstrip("0") or "0"
    count = len(digits)
    point = count + exponent
    if count <= point <= _LARGEST_PLAIN_EXPONENT:
        text = digits + "0" * (point - count)
    elif 0 < point <= _LARGEST_PLAIN_EXPONENT:
        text = f"{digits[:point]}.{digits[point:]}"
    elif _SMALLEST_PLAIN_EXPONENT < point <= 0:
        text = "0." + "0" * -point + digits
    else:
        shown = point - 1
        mantissa = digits if count == 1 else f"{digits[0]}.{digits[1:]}"
        text = f"{mantissa}e{'+' if shown >= 0 else '-'}{abs(shown)}"
    return sign + text
