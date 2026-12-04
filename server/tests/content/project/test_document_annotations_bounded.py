"""Spec: a document's proposed annotation sets come from every change set that still takes
commits (F84 D-02), however much closed history is newer; the listing limit bounds the
pending change sets, and more than it is said, never a shorter list. The limit is two here.
Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.services import AnnotationSetState
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId
from tests.content.conftest import settings_for
from tests.content.project.test_document_annotations import (
    AUTHOR,
    DOCUMENT_ID,
    _annotation_set,
    _propose,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.kernel.config import DmwSettings

LIMIT: Final = 2


@pytest.fixture
def settings(tmp_path: Path) -> DmwSettings:
    found = settings_for(tmp_path)
    return found.model_copy(
        update={"content": found.content.model_copy(update={"maximum_listed_items": LIMIT})}
    )


def _of_document(quote: str) -> str:
    return f"{DOCUMENT_ID}@{quote.encode().hex().ljust(40, '0')}"


@pytest.mark.asyncio
async def test_closed_history_hides_no_open_or_sent_back_proposal(
    content_module: ContentModule,
) -> None:
    content = content_module
    project_id = ProjectId.generate()
    open_set = await _propose(content, project_id, _annotation_set(_of_document("Ada"), "Ada"))
    sent_back = await _propose(content, project_id, _annotation_set(_of_document("Bo"), "Bo"))
    await content.change_sets.send_back_change_set(
        sent_back.record.change_set_id,
        reviewed_head=sent_back.diff.head,
        actor=AUTHOR,
        reason="Fictional.",
    )
    for quote in ("Cy", "Di"):
        other = _annotation_set(f"{ItemId.generate()}@{'3' * 40}", quote)
        closed = await _propose(content, project_id, other)
        await content.change_sets.merge_change_set(
            closed.record.change_set_id,
            reviewed_head=closed.diff.head,
            actor=AUTHOR,
            reason="Fictional.",
        )
    for quote in ("Ed", "Fy"):
        other = _annotation_set(f"{ItemId.generate()}@{'4' * 40}", quote)
        closed = await _propose(content, project_id, other)
        await content.change_sets.scrap_change_set(
            closed.record.change_set_id, actor=AUTHOR, reason="Fictional."
        )

    found = await content.document_annotations.of_document(project_id, DOCUMENT_ID)

    assert [(item.name, item.state, item.change_set_id) for item in found] == [
        ("Annotations of Bo", AnnotationSetState.PROPOSED, sent_back.record.change_set_id),
        ("Annotations of Ada", AnnotationSetState.PROPOSED, open_set.record.change_set_id),
    ]


@pytest.mark.asyncio
async def test_more_pending_change_sets_than_the_limit_are_refused_not_cut_short(
    content_module: ContentModule,
) -> None:
    content = content_module
    project_id = ProjectId.generate()
    for quote in ("Ada", "Bo"):
        await _propose(content, project_id, _annotation_set(_of_document(quote), quote))
    at_the_limit = await content.document_annotations.of_document(project_id, DOCUMENT_ID)
    await _propose(content, project_id, _annotation_set(_of_document("Cy"), "Cy"))

    with pytest.raises(DmwError) as beyond:
        await content.document_annotations.of_document(project_id, DOCUMENT_ID)

    assert [item.name for item in at_the_limit] == ["Annotations of Bo", "Annotations of Ada"]
    assert beyond.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    assert beyond.value.details == {"setting": "content.maximum_listed_items", "limit": LIMIT}
