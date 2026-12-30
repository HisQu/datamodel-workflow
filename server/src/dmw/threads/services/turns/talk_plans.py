"""The talk a turn runs (F105, E2), planned once for every caller: a person's talk
(`thread_actions/agent_talks.checked_talk`, after their own checks), a talk requested once more,
the talk a reply handed a person's correction to (`domain/path_corrections`), and a person's
retry of a step whose talk failed.

The review must wait and offer a talk step, and its reviewed input must derive from one agent
turn, directly or through tool steps (`talk_turns.reviewed_agent_turn`). A change set's edits
are the commits module B saved on it, so the talk names the change set at its current head, and
a head the person no longer sees is refused. The turn itself is prepared by
`preparation/talk_turns.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.public.process import TalkStepDefinition
from dmw.content.public.versioning import CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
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
from dmw.threads.services.thread_log.guards import require_own_route, require_writer
from dmw.threads.services.turns.rerun_rules import withdrawn_by_rerun

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.services import ProjectReads
    from dmw.threads.domain.runner import RequestAgentTurn
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.services.turns.runner_parts import LoadedThread


@dataclass(frozen=True, slots=True)
class CheckedTalk:
    step_key: str
    """The reviewed agent step: the talk is a run of it."""
    plan: TalkPlan


async def planned_talk(
    content: ContentModule,
    loaded: LoadedThread,
    review_entry: int,
    request: str,
    sent: StructuredOutput | None,
) -> CheckedTalk:
    """The talk of the waiting review `review_entry`, with `request` and the person's checked
    edit `sent`: a person's, or the one a reply handed their correction to (`path_corrections`)."""
    review = waiting_review(loaded, review_entry)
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
    await content.process_lifecycles.require_step_runnable(
        talk_step, CollectionVersionRef.parse(loaded.view.bindings.content_version), workflow=None
    )
    shown = review.reviewed_input()
    reviewed = sent
    if shown is not None and isinstance(shown.value, ChangeSetResult):
        reads = content.reads_for(loaded.thread.project_id)
        reviewed = await _saved_change_set(reads, shown.value, sent)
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
    content: ContentModule,
    loaded: LoadedThread,
    decision: RequestAgentTurn,
    *,
    serves_participants: bool,
) -> tuple[TalkPlan | None, str | None]:
    """The talk a due agent turn runs, and its step key: a talk requested once more, rebuilt,
    as its resume found no session, or the one a reply handed a person's correction to. That
    one is the person's own talk, so it needs what theirs needs on the Run as it is now: write
    access and their own route, whoever hosts it since the reply (Sol review, 25 Nov, P2)."""
    if decision.retry_talk is not None:
        return retried_talk(loaded.path, decision.retry_talk), decision.step_key
    asked = decision.correction
    if asked is None:
        return None, decision.step_key
    requester = UserId.parse(asked.requested_by)
    require_writer(loaded.view, requester)
    require_own_route(loaded.view, requester, serves_participants=serves_participants)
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
    reads: ProjectReads, shown: ChangeSetResult, sent: StructuredOutput | None
) -> ChangeSetResult | None:
    """The reviewed change set as saved now: its edits are commits module B made and checked,
    so the talk names its current head; `None` when nothing was saved since the review
    showed it. A result naming another change set or an older head is refused: the person
    talks about what they see."""
    kind = CollectionKind(shown.collection)
    head = await reads.change_set_head(ChangeSetId.parse(shown.change_set_id), kind)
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


def waiting_review(loaded: LoadedThread, review_entry: int) -> HumanStepRequestedPayload:
    """The review step's request, which must be the one waiting: a talk is offered instead
    of confirming it (F105, PRV-109)."""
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
