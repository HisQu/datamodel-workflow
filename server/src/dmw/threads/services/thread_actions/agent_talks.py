"""A person's talk with the agent of a reviewed step (F105, E2): what is checked of what they
send before the talk is planned (`turns/talk_plans.planned_talk`) and requested as a run of that
step (`Conversation.request_turn`).

The request is a message to the agent, screened like one. The person's edits are recorded with
the talk: an edited result is checked like a review answer; a change set's edits are the commits
module B saved on it, which the planning reads.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.services.output_checks.human import check_human_output
from dmw.threads.services.turns.talk_plans import planned_talk, waiting_review

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.turns.runner_parts import LoadedThread
    from dmw.threads.services.turns.talk_plans import CheckedTalk


@dataclass(frozen=True, slots=True)
class TalkRequest:
    """What the person sends while the review waits."""

    review_entry: int
    """The waiting review step's request."""
    request: str
    reviewed: StructuredOutput | None
    """Their edited result; `None` when they changed nothing."""


async def checked_talk(
    context: ServiceContext, loaded: LoadedThread, talk: TalkRequest, *, maximum_items: int
) -> CheckedTalk:
    request = talk.request.strip()
    policy = context.policy
    if not request or len(request) > policy.maximum_message_characters:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            f"A request has 1 to {policy.maximum_message_characters} characters.",
            details={"field": "request", "setting": "threads.maximum_message_characters"},
        )
    context.screening.reject_secrets(request, field="request")
    sent = talk.reviewed
    if sent is not None and not isinstance(sent, ChangeSetResult):
        review = waiting_review(loaded, talk.review_entry)
        sent = await check_human_output(context.content, review, sent, maximum_items=maximum_items)
    return await planned_talk(context.content, loaded, talk.review_entry, request, sent)


def talk_review_after(path: Sequence[ThreadEntry], after: int) -> int | None:
    """The review that follows entry `after` if it offers a talk: a fork there talks with the
    agent at once (a reading round's rerun). `None` when the next review offers none, or no
    review follows."""
    for entry in path:
        if entry.number > after and isinstance(entry.payload, HumanStepRequestedPayload):
            return entry.number if isinstance(entry.payload.response.get("talk"), str) else None
    return None
