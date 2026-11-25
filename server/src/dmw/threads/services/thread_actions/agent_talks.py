"""A person's talk with the agent of a reviewed step (F105, E2): what is checked before the
talk is requested as a run of that step (`Conversation.request_turn`).

The review must wait and offer a talk step, and its reviewed input must derive from one agent
turn, directly or through tool steps (`talk_turns.reviewed_agent_turn`). The request is a
message to the agent, screened like one. The person's edits are recorded with the talk: an
edited result is checked like a review answer; a change set's edits are the commits module B
saved on it, so the talk names the change set at its current head, and a head the person no
longer sees is refused. The turn itself is prepared by `preparation/talk_turns.py`. A reply that
hands a person's correction to the talk is planned the same way (`planned_talk`), by the runner.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.public.process import TalkStepDefinition
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import ChangeSetResult, TurnRequestedPayload
from dmw.threads.preparation.talk_turns import (
    TalkPlan,
    earlier_turn,
    retried_talk,
    reviewed_agent_turn,
)
from dmw.threads.protocol.turns import AgentSetupKind, TurnKind
from dmw.threads.services.output_checks.human import check_human_output
from dmw.threads.services.thread_actions.rerun_rules import withdrawn_by_rerun

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.threads.domain.runner import RequestAgentTurn
    from dmw.threads.domain.turn_entries import StructuredOutput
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
    sent = talk.reviewed
    if sent is not None and not isinstance(sent, ChangeSetResult):
        sent = await check_human_output(context.content, sent, maximum_items=maximum_items)
    return await planned_talk(context.content, loaded, talk.review_entry, request, sent)


async def planned_talk(
    content: ContentModule,
    loaded: LoadedThread,
    review_entry: int,
    request: str,
    sent: StructuredOutput | None,
) -> CheckedTalk:
    """The talk of the waiting review `review_entry`, with `request` and the person's checked
    edit `sent`: a person's, or the one a reply handed their correction to (`path_corrections`)."""
    review = _waiting_review(loaded, review_entry)
    offered = review.response.get("talk")
    earlier = reviewed_agent_turn(loaded.path, review)
    if not isinstance(offered, str) or earlier is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "This review offers no talk with the agent that made what it reviews.",
            details={"field": "review_entry", "entry_number": review_entry},
        )
    step_key = earlier_turn(loaded.path, earlier).request.step_key
    if step_key is None:
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A reviewed agent turn ran no step.")
    if withdrawn_by_rerun(loaded, TurnKind.STEP, step_key) != review_entry:
        # The talk reruns that step; only a rerun that withdraws this review makes the steps
        # after it, the checks among them, run again before it asks again (E2).
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The agent that made what this review shows is not an earlier step of this Workflow.",
            details={"field": "review_entry", "entry_number": review_entry},
        )
    talk_step = VersionRef.parse(offered)
    definition = (await content.process_items.open_step(talk_step)).definition
    if not isinstance(definition, TalkStepDefinition):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The review's talk names no talk step.",
            details={"field": "talk", "step": offered},
        )
    await content.process_lifecycles.require_step_runnable(talk_step, definition, workflow=None)
    shown = review.reviewed_input()
    reviewed = sent
    if shown is not None and isinstance(shown.value, ChangeSetResult):
        reviewed = await _saved_change_set(content, shown.value, sent)
    elif isinstance(sent, ChangeSetResult):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "This review shows no change set.",
            details={"field": "reviewed"},
        )
    return CheckedTalk(
        step_key=step_key,
        plan=TalkPlan(
            talk_step=talk_step,
            review_entry=review_entry,
            earlier_request=earlier,
            reviewed=reviewed,
            request=request,
        ),
    )


async def due_talk(
    content: ContentModule, loaded: LoadedThread, decision: RequestAgentTurn
) -> tuple[TalkPlan | None, str | None]:
    """The talk a due agent turn runs, and its step key: a talk requested once more, rebuilt,
    as its resume found no session, or the one a reply handed a person's correction to."""
    if decision.retry_talk is not None:
        return retried_talk(loaded.path, decision.retry_talk), decision.step_key
    asked = decision.correction
    if asked is None:
        return None, decision.step_key
    checked = await planned_talk(content, loaded, asked.review_entry, asked.request, None)
    return checked.plan, checked.step_key


def failed_talk(
    loaded: LoadedThread, step_key: str | None, agent_setup: AgentSetupKind
) -> TalkPlan | None:
    """The talk a person's retry of the failed step `step_key` runs again: where its latest
    attempt was a talk, its request and the person's edit go once more, never the step's own
    prompt (the orchestrator's web audit, 25 Nov, item B). DMW only rebuilds it in a new
    session; otherwise it continues the agent's as any talk does."""
    view = loaded.view
    progress = view.step_progress.get(step_key) if step_key is not None else None
    latest = view.step_requests.get(step_key) if step_key is not None else None
    if progress is None or progress.state is not StepProgressState.FAILED or latest is None:
        return None
    request = next((entry.payload for entry in loaded.path if entry.number == latest), None)
    if not isinstance(request, TurnRequestedPayload) or request.talk is None:
        return None
    return TalkPlan.retry_of(request.talk, rebuild=agent_setup is AgentSetupKind.DMW_ONLY)


async def _saved_change_set(
    content: ContentModule, shown: ChangeSetResult, sent: StructuredOutput | None
) -> ChangeSetResult | None:
    """The reviewed change set as saved now: its edits are commits module B made and checked,
    so the talk names its current head; `None` when nothing was saved since the review
    showed it. A result naming another change set or an older head is refused: the person
    talks about what they see."""
    head = await content.change_sets.change_set_head(ChangeSetId.parse(shown.change_set_id))
    if head is None:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The reviewed change set takes no more changes.",
            details={"change_set_id": shown.change_set_id},
        )
    saved = shown.model_copy(update={"head": str(head)})
    if sent is not None and sent != saved:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "The change set has a newer head than the one sent; read it again.",
            details={"change_set_id": shown.change_set_id, "current_head": str(head)},
        )
    return None if saved == shown else saved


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
