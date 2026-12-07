"""RFC 8785 peer compatibility, including the inherited key-order defect."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.json_forms.rfc8785 import jcs_text

if TYPE_CHECKING:
    from pydantic import JsonValue


# Spec: RFC 8785 section 3.2.3 sorts keys recursively by unsigned UTF-16 code units.
def test_keys_use_utf16_order_inside_arrays_and_objects() -> None:
    value: JsonValue = [{"\ue000": 1, "\U00010000": {"\ue000": 2, "\U00010000": 3}}]
    assert jcs_text(value) == '[{"\U00010000":{"\U00010000":3,"\ue000":2},"\ue000":1}]'


# Spec: owner's compatibility decision rejects integers outside inclusive +/- 2**53.
@pytest.mark.parametrize(
    ("value", "supported"),
    [
        (2**53 + 1, False),
        (-(2**53 + 1), False),
        (10**100, False),
        (2**53, True),
        (-(2**53), True),
    ],
)
def test_integers_outside_ecmascript_domain_are_rejected(value: int, *, supported: bool) -> None:
    if supported:
        assert jcs_text(value) == str(value)  # the exact boundaries remain supported
        return
    with pytest.raises(ValueError, match=r"ECMAScript.*2\^53"):
        jcs_text({"nested": [value]})
