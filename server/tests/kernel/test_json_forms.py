"""The JSON forms (Q-133): the readable layout against the golden file the TypeScript twins
share, and the frozen stored forms byte for byte."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text, readable_json_bytes, readable_json_text
from dmw.kernel.json_forms.stored_forms import (
    legacy_sorted_compact_ascii_json_bytes,
    legacy_sorted_compact_json_bytes,
    legacy_sorted_indent_json_bytes,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

GOLDEN: Final = Path(__file__).parents[3] / "schema" / "readable-json" / "golden.json"
CASES: Final = json.loads(GOLDEN.read_bytes())["cases"]


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_the_readable_layout_writes_each_golden_case(case: dict[str, str | bool]) -> None:
    value = json.loads(str(case["input"]))
    text = readable_json_text(value, sort_keys=bool(case["sort_keys"]))
    assert text == case["expected"]
    assert json.loads(text) == value


def test_the_golden_file_is_itself_in_the_readable_layout() -> None:
    assert readable_json_bytes(json.loads(GOLDEN.read_bytes())) == GOLDEN.read_bytes()


def test_equal_values_give_equal_bytes_whatever_their_key_order() -> None:
    first: JsonValue = {"b": [1, {"y": 2, "x": 1}], "a": "Grüße"}
    second: JsonValue = {"a": "Grüße", "b": [1, {"x": 1, "y": 2}]}
    assert readable_json_bytes(first) == readable_json_bytes(second)
    assert readable_json_bytes(first).endswith(b"}\n")
    assert not readable_json_bytes(first).endswith(b"\n\n")


def test_no_form_writes_nan_or_infinity() -> None:
    with pytest.raises(ValueError, match="JSON compliant"):
        readable_json_text([math.nan])
    with pytest.raises(ValueError, match="JSON compliant"):
        compact_json_text({"limit": math.inf})


def test_the_wire_form_is_compact_and_keeps_text_as_it_is() -> None:
    assert compact_json_text({"b": "Grüße", "a": [1, 2]}) == '{"b":"Grüße","a":[1,2]}'
    assert compact_json_text({"b": 1, "a": 2}, sort_keys=True) == '{"a":2,"b":1}'


# Stored digests and item versions were computed over these bytes: they never change
# until their versioned migration (stored_forms.py).
_STORED_SAMPLE: Final[JsonValue] = {"name": "Grüße", "ratio": 1.0, "small": 1e-05, "list": [1, "a"]}


def test_the_d4_item_file_form_is_frozen() -> None:
    assert legacy_sorted_indent_json_bytes(_STORED_SAMPLE) == (
        b'{\n  "list": [\n    1,\n    "a"\n  ],\n  "name": "Gr\xc3\xbc\xc3\x9fe",\n'
        b'  "ratio": 1.0,\n  "small": 1e-05\n}\n'
    )


def test_the_batch_plan_form_is_frozen() -> None:
    assert legacy_sorted_compact_ascii_json_bytes(_STORED_SAMPLE) == (
        b'{"list":[1,"a"],"name":"Gr\\u00fc\\u00dfe","ratio":1.0,"small":1e-05}'
    )


def test_the_thread_entry_form_is_frozen() -> None:
    assert legacy_sorted_compact_json_bytes(_STORED_SAMPLE) == (
        b'{"list":[1,"a"],"name":"Gr\xc3\xbc\xc3\x9fe","ratio":1.0,"small":1e-05}'
    )
