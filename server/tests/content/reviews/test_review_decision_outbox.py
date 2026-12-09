"""Spec: ADR-0026, option A. A curator's decision from a Thread answer carries the answer's
key: module B writes it in the same write as the change set's transition, keeps the answer
and the outcome in the record's outbox until module C confirms them, and records a repeated
answer once, also after a stop between the transition and the copy to the decision log.
Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest

from dmw.content.public.reviews import ReviewDecisionKind, ThreadAnswer
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import ThreadEntryRef
from tests.content.reviews.test_reviews import MODEL_CURATOR, _renaming_change_set
from tests.support import in_a_team_by_default

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from tests.content.in_memory_records import InMemoryContentRecords

pytestmark = pytest.mark.asyncio

_ANSWER_KEY = "human-input:fictional-send-back"
_ANSWER = ThreadAnswer(
    key=_ANSWER_KEY, request=ThreadEntryRef(thread_id=ThreadId.generate(), entry_number=3)
)


async def test_a_send_back_answer_is_recorded_once_and_waits_in_the_outbox(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view, module, _ = await _renaming_change_set(content_module)
    change_set = view.record.change_set_id

    async def send_back() -> object:
        return await content_module.reviews.decide(
            change_set,
            kind=ReviewDecisionKind.REQUEST_CHANGES,
            reviewed_head=view.diff.head,
            covered_items=frozenset({module}),
            comment="Rename the fictional example too.",
            actor=MODEL_CURATOR,
            thread_answer=_ANSWER,
            second_reviewer_required=in_a_team_by_default,
        )

    with monkeypatch.context() as patch:
        # The process stops after the record's write, before the copy to the decision log.
        patch.setattr(
            content_records.review_decisions, "insert", AsyncMock(side_effect=RuntimeError("stop"))
        )
        with pytest.raises(RuntimeError, match="stop"):
            await send_back()

    record = await content_module.change_sets.change_set(change_set)
    assert record.state is ChangeSetState.SENT_BACK
    (pending,) = record.pending_decisions
    assert pending.thread_answer == _ANSWER
    assert record.undelivered_outcomes == (0,)
    assert record.undelivered_answers == (_ANSWER_KEY,)
    found = await content_module.change_sets.decision_for_answer(change_set, _ANSWER_KEY)
    assert found == pending

    await send_back()  # the repeated answer: no second decision, no second transition

    (settled,) = [
        found
        for found in await content_module.change_sets.settle_outbox()
        if found.change_set_id == change_set
    ]
    assert [d.decision_id for d in await content_records.review_decisions.list_for(change_set)] == [
        pending.decision_id
    ]
    await content_module.change_sets.confirm_delivered(
        change_set, outcomes=settled.undelivered_outcomes, answers=settled.undelivered_answers
    )
    assert change_set not in {
        found.change_set_id for found in await content_module.change_sets.settle_outbox()
    }
    record = await content_module.change_sets.change_set(change_set)
    assert record.pending_decisions == ()
    assert [entry.event.value for entry in record.history] == ["send_back"]
