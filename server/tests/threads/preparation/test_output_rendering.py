"""Tool output passed to an agent keeps the source anchors needed for annotation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import ValueKind
from dmw.threads.domain.turn_entries import ToolValueOutput
from dmw.threads.preparation.rendering import structured_output_text

if TYPE_CHECKING:
    from pydantic import JsonValue


@pytest.mark.parametrize(
    ("units", "text"),
    [
        (
            [
                {"unit": "doc@original#paragraph.2", "text": "Fictional goodwill."},
                {"unit": "doc@original#table.1/row.3", "text": "| Goodwill | 12 |"},
            ],
            "[doc@original#paragraph.2] Fictional goodwill.\n\n"
            "[doc@original#table.1/row.3] | Goodwill | 12 |",
        ),
        ([{"text": "An unanchored tool result."}], "An unanchored tool result."),
    ],
    ids=["with references", "without references"],
)
def test_text_units_keep_their_exact_references_and_reading_order(
    units: list[JsonValue], text: str
) -> None:
    output = ToolValueOutput(
        output_kind="value",
        value_kind=ValueKind.TEXT_UNITS,
        value=units,
        digest="sha256-jcs:" + "0" * 64,
    )
    assert structured_output_text(output) == text
