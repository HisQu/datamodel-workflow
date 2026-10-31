"""Spec: ADR-0031 D2, ADR-0037 D7 (Sol R3-5): what an "Edit an item" Thread edits has one
grammar. schema/edited-items/golden.json holds its cases; the server reads each as the file
says, and the web app's tests (frontend/src/features/threads/prepare/author/editedItem.test.ts)
read the same cases, so neither side can change the grammar alone."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.threads.domain.edited_items import parse_edited_item

if TYPE_CHECKING:
    from pydantic import JsonValue

GOLDEN: Final = Path(__file__).resolve().parents[4] / "schema" / "edited-items" / "golden.json"
CASES: Final[list[dict[str, JsonValue]]] = json.loads(GOLDEN.read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=[str(case["text"])[-24:] for case in CASES])
def test_the_server_reads_each_golden_edited_item_as_the_file_says(
    case: dict[str, JsonValue],
) -> None:
    text = case["text"]
    assert isinstance(text, str)
    edited = parse_edited_item(text)
    read = (
        None
        if edited is None
        else {
            "item": str(edited.item),
            "within": None if edited.within is None else str(edited.within),
            "term": edited.term,
        }
    )
    assert read == case["parsed"]
