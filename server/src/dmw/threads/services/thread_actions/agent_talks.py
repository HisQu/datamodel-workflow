"""A person's talk with the agent of a reviewed step (F105): what is checked before the talk
is requested as a run of that step (`Conversation.request_turn`).

The review must wait and offer a talk step, and its reviewed input must be an agent step's
output. The request is a message to the agent, screened like one; the person's edited
result is checked like a review answer, and recorded with the talk. The turn itself is
prepared by `preparation/talk_turns.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.public.process import TalkStepDefinition
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.preparation.talk_turns import TalkPlan, earlier_turn, reviewed_agent_turn
from dmw.threads.services.output_checks.human import check_human_output

if TYPE_CHECKING:
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.protocol.turns import AgentSetupKind
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.turns.runner_parts import LoadedThread


@dataclass(frozen=True, slots=True)
class TalkRequest:
    """What the person sends while the review waits."""

    review_entry: int
    """The waiting review step's request."""
    request: str
    reviewed: StructuredOutput | None
    """Their edited result; `None` when they changed nothing."""


@dataclass(frozen=True, slots=True)
class CheckedTalk:
    step_key: str
    """The reviewed agent step: the talk is a run of it."""
    agent_setup: AgentSetupKind
    """As the reviewed turn ran: a resumed session keeps its setup."""
    plan: TalkPlan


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
    review = _waiting_review(loaded, talk.review_entry)
    offered = review.response.get("talk")
    earlier = reviewed_agent_turn(loaded.path, review)
    if not isinstance(offered, str) or earlier is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "This review offers no talk with the agent that made what it reviews.",
            details={"field": "review_entry", "entry_number": talk.review_entry},
        )
    reviewed_turn = earlier_turn(loaded.path, earlier).request
    step_key = reviewed_turn.step_key
    if step_key is None:
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A reviewed agent turn ran no step.")
    talk_step = VersionRef.parse(offered)
    definition = (await context.content.process_items.open_step(talk_step)).definition
    if not isinstance(definition, TalkStepDefinition):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The review's talk names no talk step.",
            details={"field": "talk", "step": offered},
        )
    await context.content.process_lifecycles.require_step_runnable(
        talk_step, definition, workflow=None
    )
    reviewed = (
        await check_human_output(context.content, talk.reviewed, maximum_items=maximum_items)
        if talk.reviewed is not None
        else None
    )
    return CheckedTalk(
        step_key=step_key,
        agent_setup=reviewed_turn.agent_setup,
        plan=TalkPlan(
            talk_step=talk_step,
            review_entry=talk.review_entry,
            earlier_request=earlier,
            reviewed=reviewed,
            request=request,
        ),
    )


def _waiting_review(loaded: LoadedThread, review_entry: int) -> HumanStepRequestedPayload:
    """The review step's request, which must be the one waiting: a talk is offered instead
    of confirming it (F105, built provisionally)."""
    waiting = loaded.view.open_human_step
    entry = next((entry for entry in loaded.path if entry.number == review_entry), None)
    if (
        waiting is None
        or waiting.request_entry != review_entry
        or entry is None
        or not isinstance(entry.payload, HumanStepRequestedPayload)
    ):
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "This review no longer waits; talk with the agent while a review waits.",
            details={"entry_number": review_entry},
        )
    return entry.payload
