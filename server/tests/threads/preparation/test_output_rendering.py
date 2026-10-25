"""Tool output passed to an agent keeps the source anchors needed for annotation."""

from __future__ import annotations

from dmw.content.public.process import ValueKind
from dmw.threads.domain.turn_entries import ToolValueOutput
from dmw.threads.preparation.rendering import structured_output_text


def test_text_units_keep_their_exact_references_and_reading_order() -> None:
    output = ToolValueOutput(
        output_kind="value",
        value_kind=ValueKind.TEXT_UNITS,
        value=[
            {"unit": "doc@original#paragraph.2", "text": "Fictional goodwill."},
            {"unit": "doc@original#table.1/row.3", "text": "| Goodwill | 12 |"},
        ],
        digest="sha256-jcs:" + "0" * 64,
    )
    assert structured_output_text(output) == (
        "[doc@original#paragraph.2] Fictional goodwill.\n\n"
        "[doc@original#table.1/row.3] | Goodwill | 12 |"
    )


def test_text_units_without_references_still_render_their_text() -> None:
    output = ToolValueOutput(
        output_kind="value",
        value_kind=ValueKind.TEXT_UNITS,
        value=[{"text": "An unanchored tool result."}],
        digest="sha256-jcs:" + "0" * 64,
    )
    assert structured_output_text(output) == "An unanchored tool result."
