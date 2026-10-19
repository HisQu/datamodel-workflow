from __future__ import annotations

import pytest

from dmw_rg.json_stream import JsonObject, JsonStreamError, iterate_object_members

TEXT = '{"a": {"x": 1, "x": 2}, "b": 12345, "c": "Mor\\u00e7ini", "d": [true, null]}'


def _members(text: str, chunk_size: int) -> list[tuple[str, object]]:
    chunks = (text[index : index + chunk_size] for index in range(0, len(text), chunk_size))
    return list(iterate_object_members(chunks))


@pytest.mark.parametrize("chunk_size", [1, 2, 3, 7, 1000])
def test_members_are_the_same_for_every_chunk_size(chunk_size: int) -> None:
    assert _members(TEXT, chunk_size) == [
        ("a", JsonObject(members=(("x", 1), ("x", 2)))),
        ("b", 12345),
        ("c", "Morçini"),
        ("d", [True, None]),
    ]


def test_duplicate_names_stay_visible_and_the_first_one_counts() -> None:
    nested = _members(TEXT, 5)[0][1]
    assert isinstance(nested, JsonObject)
    assert nested.duplicate_names() == ("x",)
    assert nested.get("x") == 1


def test_an_empty_object_has_no_members() -> None:
    assert _members(" { } ", 1) == []


@pytest.mark.parametrize(
    "text",
    ['[{"a": 1}]', '{"a": 1', '{"a": 1} {}', "{1: 2}", '{"a" 1}', '{"a": tru}'],
)
def test_anything_but_one_object_is_an_error(text: str) -> None:
    with pytest.raises(JsonStreamError):
        _members(text, 2)
