"""Spec: ADR-0026-D7, a review step decides a change set of its own Thread's project only:
an earlier answer could name another project's change set. Fictional content; in memory."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.services.turns.review_subjects import proposed_change_set, reviewed_change_set
from tests.content.conftest import (  # noqa: F401 - fixtures
    content_events,
    content_module,
    content_records,
    model_cores,
    recorded_results,
    settings,
)
from tests.content.reviews.test_reviews import PROPOSER, _renaming_change_set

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


@pytest.mark.asyncio
async def test_an_edit_step_takes_its_authors_open_change_set_at_its_head(
    content_module: ContentModule,  # noqa: F811 - the imported fixture
) -> None:
    """ADR-0031 D2 (built provisionally): saving the form answers the edit step with the
    change set the person wrote, which no other Thread reviews."""
    view, _, _ = await _renaming_change_set(content_module)
    change_set_id = view.record.change_set_id
    _, collection = await content_module.project_change_sets.project_change_set(change_set_id)
    project, thread, author = collection.project_id, ThreadId.generate(), PROPOSER

    def saved(head: str) -> ChangeSetResult:
        return ChangeSetResult(
            output_kind="change_set", change_set_id=str(change_set_id), head=head
        )

    head = str(view.diff.head)
    taken = await proposed_change_set(content_module, thread, project, author, saved(head))
    assert taken == saved(head)

    async def refused(**changes: object) -> ErrorCode:
        arguments: dict[str, object] = {
            "thread_id": thread,
            "project_id": project,
            "actor": author,
            "value": saved(head),
        }
        arguments.update(changes)
        with pytest.raises(DmwError) as raised:
            await proposed_change_set(content_module, **arguments)  # type: ignore[arg-type]
        return raised.value.code

    assert await refused(value=saved(str(view.diff.base))) is ErrorCode.OUTPUT_INVALID
    assert await refused(actor=UserId.generate()) is ErrorCode.PERMISSION_DENIED
    await content_module.review_subjects.claim(
        change_set_id, thread_id=ThreadId.generate(), step_key="review"
    )
    assert await refused() is ErrorCode.ILLEGAL_STATE_TRANSITION
