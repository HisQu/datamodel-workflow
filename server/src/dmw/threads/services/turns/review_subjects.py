"""A change set's review subject, claimed when its review step is requested (ADR-0026-D3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.ids import ChangeSetId
from dmw.threads.domain.turn_entries import ChangeSetResult

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.entries import HumanStepRequestedPayload

REVIEW_CHANGE_SET_RESPONSE: Final = "review_change_set"


async def claim_review_subject(
    content: ContentModule, thread_id: ThreadId, request: HumanStepRequestedPayload
) -> None:
    """A `review_change_set` request claims its change set's review subject, unless another
    Thread's step did first; that step is then read-only here."""
    if request.response.get("kind") != REVIEW_CHANGE_SET_RESPONSE:
        return
    reviewed = request.reviewed_input()
    change_set = reviewed.value if reviewed is not None else None
    if isinstance(change_set, ChangeSetResult) and change_set.collection == "project_content":
        await content.review_subjects.claim(
            ChangeSetId.parse(change_set.change_set_id),
            thread_id=thread_id,
            step_key=request.step_key,
        )
