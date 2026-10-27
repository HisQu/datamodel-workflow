"""The change set a review step decides, and its review subject (ADR-0026-D3, D7)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.threads.domain.turn_entries import ChangeSetResult

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.ids import ProjectId, ThreadId
    from dmw.threads.domain.entries import HumanStepRequestedPayload
    from dmw.threads.domain.turn_entries import StructuredOutput

REVIEW_CHANGE_SET_RESPONSE: Final = "review_change_set"


async def reviewed_change_set(
    content: ContentModule, project_id: ProjectId, value: StructuredOutput | None
) -> ChangeSetId:
    """The change set of the Thread's project content that `value` names. Anything else is
    refused: an earlier answer could name another project's change set, and a curator's
    coverage counts only in the project they curate."""
    if not isinstance(value, ChangeSetResult) or value.collection != "project_content":
        raise DmwError(ErrorCode.OUTPUT_INVALID, "The review step has no project change set.")
    change_set_id = ChangeSetId.parse(value.change_set_id)
    _, collection = await content.project_change_sets.project_change_set(change_set_id)
    if collection.project_id != project_id:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "The change set belongs to another project than the Thread.",
            details={"change_set_id": str(change_set_id)},
        )
    return change_set_id


async def claim_review_subject(
    content: ContentModule,
    thread_id: ThreadId,
    project_id: ProjectId,
    request: HumanStepRequestedPayload,
) -> None:
    """A `review_change_set` request claims its change set's review subject, unless another
    Thread's step did first; that step is then read-only here."""
    if request.response.get("kind") != REVIEW_CHANGE_SET_RESPONSE:
        return
    reviewed = request.reviewed_input()
    change_set_id = await reviewed_change_set(
        content, project_id, reviewed.value if reviewed is not None else None
    )
    await content.review_subjects.claim(
        change_set_id, thread_id=thread_id, step_key=request.step_key
    )
