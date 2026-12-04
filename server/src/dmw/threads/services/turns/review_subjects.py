"""The change set a step proposes or decides, and its review subject (ADR-0026-D3, D7;
ADR-0031 D2)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.versioning import STATES_THAT_TAKE_COMMITS
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId
from dmw.threads.domain.answering import REVIEW_CHANGE_SET_RESPONSE
from dmw.threads.domain.turn_entries import ChangeSetResult

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.threads.domain.entries import HumanStepRequestedPayload
    from dmw.threads.domain.turn_entries import StructuredOutput

PROPOSE_CHANGE_RESPONSE: Final = "propose_change"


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


async def proposed_change_set(
    content: ContentModule,
    thread_id: ThreadId,
    project_id: ProjectId,
    actor: UserId,
    value: StructuredOutput | None,
) -> ChangeSetResult:
    """The change set a person answers a `propose_change` step with (ADR-0031 D2, built
    provisionally, awaiting acceptance): of the Thread's project, still open, at its current
    head, written by them, and reviewed in no other Thread."""
    change_set_id = await reviewed_change_set(content, project_id, value)
    changes = content.project_change_sets
    record, collection = await changes.project_change_set(change_set_id)
    head = str(await changes.displayed_head(record, collection))
    problem = (
        "The change set is closed; save the edit again."
        if record.state not in STATES_THAT_TAKE_COMMITS
        else "The change set has moved on; save the edit again."
        if not isinstance(value, ChangeSetResult) or value.head != head
        else None
    )
    if problem is not None:
        raise DmwError(ErrorCode.OUTPUT_INVALID, problem, details={"current_head": head})
    if actor not in await changes.authors(change_set_id):
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "Answer with a change set you wrote.",
            details={"change_set_id": str(change_set_id)},
        )
    subject = await content.review_subjects.find(change_set_id)
    if subject is not None and subject.thread_id != thread_id:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "This change set is reviewed in another Thread.",
            details={"review_thread_id": str(subject.thread_id)},
        )
    return ChangeSetResult(output_kind="change_set", change_set_id=str(change_set_id), head=head)
