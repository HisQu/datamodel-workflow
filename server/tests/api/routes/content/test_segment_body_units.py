"""A document read serves each hit unit's context, so the web app starts a Run on a regest
with its head without a rule of its own (#104, #218). Fictional text."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.api.routes.content.bodies import SegmentBody
from dmw.content.search.segment_texts import indexed_units
from tests.content.hit_units import LETTER, UNIT_CONTEXTS, VITA

if TYPE_CHECKING:
    from dmw.content.domain.documents import CorpusDocument


def _served_contexts(body: SegmentBody) -> dict[str, str | None]:
    contexts: dict[str, str | None] = {}

    def visit(segment: SegmentBody) -> None:
        if segment.context is not None or segment.ordinal is not None:
            contexts[segment.path] = segment.context
        for child in segment.children:
            visit(child)

    visit(body)
    return contexts


@pytest.mark.parametrize("document", [VITA, LETTER], ids=lambda document: document.key)
def test_the_read_serves_the_context_the_search_shows(document: CorpusDocument) -> None:
    served = _served_contexts(SegmentBody.of(document.root_segment, parent_steps=None))
    indexed = {
        str(unit.segment_path): None if unit.context_path is None else str(unit.context_path)
        for unit in indexed_units(document)
    }

    assert served == UNIT_CONTEXTS[document.key]
    assert indexed == UNIT_CONTEXTS[document.key]
