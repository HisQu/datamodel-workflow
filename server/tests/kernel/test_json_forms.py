"""The JSON forms (Q-133): the readable layout against the golden file the TypeScript twins
share, and the digest form every stored digest over a JSON value carries."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import TypeAdapter, ValidationError

from dmw.kernel.json_forms import (
    JcsDigest,
    compact_json_text,
    jcs_digest,
    jcs_text,
    readable_json_bytes,
    readable_json_text,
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


_SAMPLE: Final[JsonValue] = {"name": "Grüße", "ratio": 1.0, "small": 1e-05, "list": [1, "a"]}


def test_a_json_digest_names_its_form_and_hashes_rfc_8785() -> None:
    assert jcs_text(_SAMPLE) == '{"list":[1,"a"],"name":"Grüße","ratio":1,"small":0.00001}'
    assert jcs_digest(_SAMPLE) == (
        "sha256-jcs:" + hashlib.sha256(jcs_text(_SAMPLE).encode()).hexdigest()
    )


def test_a_digest_in_the_old_form_is_refused_where_a_json_digest_is_stored() -> None:
    """Before Q-133's migration, JSON digests were `sha256:` over other byte forms. A stored
    one is never compared as if it were current: the field's type refuses it."""
    hexadecimal = hashlib.sha256(jcs_text(_SAMPLE).encode()).hexdigest()
    digests = TypeAdapter(JcsDigest)
    assert digests.validate_python(f"sha256-jcs:{hexadecimal}") == jcs_digest(_SAMPLE)
    with pytest.raises(ValidationError):
        digests.validate_python(f"sha256:{hexadecimal}")
