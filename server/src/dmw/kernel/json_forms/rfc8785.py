"""The JSON Canonicalization Scheme (RFC 8785): the input of every digest over a JSON value.

Sorted keys, no whitespace, non-ASCII characters as they are, and numbers written as
ECMAScript writes them, so the connector's `JSON.stringify`-based form gives the same
bytes: `1.0` is `1`, `1e-05` is `0.00001`, `1e+21` is `1e+21`.

A digest over a JSON value names its form in its prefix (Q-133): `sha256-jcs:` and the
hexadecimal SHA-256 of the RFC 8785 bytes. `sha256:` names the SHA-256 of bytes as they are
(a file, a text, an N-Quads package), so the two never compare equal. Another form would get
another prefix; a stored digest with a prefix its field does not name is refused
(`JcsDigest`).
"""

from __future__ import annotations

import hashlib
import json
import math
from decimal import Decimal
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import StringConstraints

if TYPE_CHECKING:
    from pydantic import JsonValue

JCS_DIGEST_PREFIX: Final = "sha256-jcs:"
JCS_DIGEST_PATTERN: Final = r"^sha256-jcs:[0-9a-f]{64}$"

JcsDigest = Annotated[str, StringConstraints(pattern=JCS_DIGEST_PATTERN)]
"""A digest over a JSON value: `sha256-jcs:` and 64 lowercase hexadecimal digits."""

_LARGEST_PLAIN_EXPONENT: Final = 21
_SMALLEST_PLAIN_EXPONENT: Final = -6


def jcs_text(value: JsonValue) -> str:
    """The RFC 8785 text of a JSON value."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, int):
        if abs(value) > 2**53:
            message = (
                "ECMAScript integer domain is limited to +/- 2^53; use a string for larger values"
            )
            raise ValueError(message)
        return str(value)
    if isinstance(value, float):
        return ecmascript_number_text(value)
    if isinstance(value, list):
        return "[" + ",".join(jcs_text(item) for item in value) + "]"
    return (
        "{"
        + ",".join(
            f"{json.dumps(key, ensure_ascii=False)}:{jcs_text(value[key])}"
            for key in sorted(value, key=lambda key: key.encode("utf-16-be"))
        )
        + "}"
    )


def jcs_digest(value: JsonValue) -> str:
    """`sha256-jcs:` and the hexadecimal SHA-256 of the UTF-8 bytes of `jcs_text(value)`."""
    return JCS_DIGEST_PREFIX + hashlib.sha256(jcs_text(value).encode("utf-8")).hexdigest()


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
