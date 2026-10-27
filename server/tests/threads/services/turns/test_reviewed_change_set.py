"""Spec: ADR-0026-D7, a review step decides a change set of its own Thread's project only:
an earlier answer could name another project's change set. Fictional content; in memory."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.services.turns.review_subjects import reviewed_change_set
from tests.content.conftest import (  # noqa: F401 - fixtures
    content_events,
    content_module,
    content_records,
    settings,
)
from tests.content.reviews.test_reviews import _renaming_change_set

if TYPE_CHECKING:
    from dmw.content import ContentModule


@pytest.mark.asyncio
async def test_a_change_set_of_another_project_is_refused(
    content_module: ContentModule,  # noqa: F811 - the imported fixture
) -> None:
    view, _, _ = await _renaming_change_set(content_module)
    _, collection = await content_module.project_change_sets.project_change_set(
        view.record.change_set_id
    )
    value = ChangeSetResult(
        output_kind="change_set",
        change_set_id=str(view.record.change_set_id),
        head=str(view.diff.head),
    )

    own = await reviewed_change_set(content_module, collection.project_id, value)
    assert own == view.record.change_set_id
    with pytest.raises(DmwError) as refused:
        await reviewed_change_set(content_module, ProjectId.generate(), value)
    assert refused.value.code is ErrorCode.OUTPUT_INVALID
