"""The runner's decision: a pure function over the folded path (threads.md T-7).

`decide(view, outline, person_inputs, serves_participants=…)` says what should happen next
and nothing else. The runner service writes the decision as a conditional append on the
view's last entry number, so two tasks that decide at once cannot both write, and a step is
never requested twice.

Order: an open turn or a closed Thread means nothing. With an active Workflow, the first
due step is considered: one a person still gives an input to waits for them, as module B
plans it with what has run (F33, point 8); a human step is requested; an `automatic` agent
step is requested with the host's own uncovered messages, but only if it became due
through progress in this Thread. Otherwise the next sender's messages give a `reply` turn
for that sender (T-6, R2: one sender per turn, on a route that may run it); a waiting human
step or `on_request` step
does not hold the conversation up, and neither does a participant whose messages wait until
they hold the Thread. A candidate the log already records a problem
for (`blocked_candidates`) is not tried again until something changes. A Thread without
an attached connector requests no agent turn: it waits until the host attaches one. A step
whose `continue` or `resume` turn failed only because the connector no longer had that
agent session, before any provider was contacted, is requested once more (T-5); the
Thread's sessions on that PC are closed, so the new turn is `fresh`. A talk whose resume
found no session is requested once more, rebuilt (F105). Once more only: that turn opens a
new session, so if it fails too the step waits for a person, and messages a failure without
provider contact brought back a second time are not asked again by themselves
(`held_messages`), so no refusal repeats without bound. A correction a reply handed to the
waiting review is requested as that review's talk, before any reply
(`path_corrections`).

While the Run stops before agent steps (O4, built provisionally), an `automatic` agent step
waits like one on request, until a person runs it or a run to a step reaches it.

An agent or tool step whose required input only a passed-over review hands on waits like
one on request, so no work starts on a value nobody reviewed (#100 cut 1b, ADR-0047 D3).

A tool step (processes.md P-1) is a turn too: an `automatic` one is requested like an agent
step, with no messages handed over. A built-in tool runs on the server and needs no
connector; an item tool runs on the host's connector and waits for it.

While the host runs the Workflow to a step (`run_to`, F100), every step up to it starts by
itself, also one that starts on request or became due outside this Thread's progress; a
person's step still asks its person, and a failed step on the way ends the run (the fold);
the host tries it again and runs on. Once
the step is reached, the run stops there: the next step waits to be run, even one that starts
by itself (the fold, as a notebook's "run to here"). On the way, a step that starts on request
runs only if the run needs it (`run_needs`); otherwise the runner records it as skipped
(PC-4, Johannes, 28 Oct: "We want to not do unecessary work"). A step a later step requires
is needed too: it is never skipped (Johannes, 13 Nov 20:12, "How can we guarantee inputs that
previous steps deliver otherwise"; built provisionally, awaiting acceptance).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal

from dmw.content.public.process import NOTHING_NEEDED, StepStart
from dmw.kernel.ids import TurnId, UserId
from dmw.threads.domain.answering import own_messages, replies
from dmw.threads.domain.lifecycles import StepProgressState, ThreadState
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.protocol.turns import TurnKind

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.process import NeededSteps
    from dmw.threads.domain.answering import UncoveredMessage
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_corrections import AskedCorrection
    from dmw.threads.domain.path_types import PathView, PersonInputs, WorkflowOutline


@dataclass(frozen=True, slots=True)
class RequestAgentTurn:
    turn_kind: TurnKind
    step_key: str | None
    covers: tuple[UncoveredMessage, ...]
    candidate: str
    requested_by: UserId | None = None
    """A reply's sender, whose request it is; `None` for the runner's own step turns."""
    retry_talk: int | None = None
    """The request entry of a talk to request once more, rebuilt (F105)."""
    correction: AskedCorrection | None = None
    """The talk a reply handed a person's correction to (`path_corrections`)."""


@dataclass(frozen=True, slots=True)
class RequestToolTurn:
    step_key: str
    candidate: str


@dataclass(frozen=True, slots=True)
class RequestHumanStep:
    step_key: str
    candidate: str


@dataclass(frozen=True, slots=True)
class RecordWorkflowEvent:
    """The runner records a workflow event itself: the Workflow completed, as every step is
    done or skipped, or `step_key` was skipped, as a run to a step doesn't need it (PC-4)."""

    event: Literal[WorkflowEventKind.COMPLETED, WorkflowEventKind.SKIPPED]
    step_key: str | None = None

    def payload(self, workflow: str | None) -> WorkflowEventPayload:
        """The entry the runner records: completion names the Workflow, a skip its step."""
        return WorkflowEventPayload(
            kind="workflow_event",
            event=self.event,
            step_key=self.step_key,
            workflow=workflow if self.step_key is None else None,
        )


COMPLETE_WORKFLOW: Final = RecordWorkflowEvent(WorkflowEventKind.COMPLETED)


@dataclass(frozen=True, slots=True)
class NoDecision:
    """Nothing to do now."""


type Decision = (
    RequestAgentTurn | RequestToolTurn | RequestHumanStep | RecordWorkflowEvent | NoDecision
)

NOTHING = NoDecision()


def step_candidate(step_key: str) -> str:
    return f"step:{step_key}"


def reply_candidate(last_message: int) -> str:
    return f"reply:{last_message}"


def decide(  # noqa: PLR0913 - the path, then its plan's facts by name
    view: PathView,
    outline: WorkflowOutline | None,
    person_inputs: PersonInputs,
    *,
    serves_participants: bool,
    needed_steps: NeededSteps = NOTHING_NEEDED,
    handed_on: frozenset[str] = frozenset(),
) -> Decision:
    """`person_inputs`: what a person still gives each step first, by module B's plan with
    what has run; `serves_participants`: the attached connector also runs other
    participants' turns (a server host, ADR-0023); a PC's connector runs only its host's;
    `needed_steps`: the later inputs only each step's output fills, by the same plan, which a
    run to a step runs on the way (the runner passes the path's; a decision without it, in a
    test, plans no such need); `handed_on`: the agent and tool steps only a passed-over
    review's hand-on fills, which wait to be run (`wiring_facts.planned_waits`)."""
    if view.state is ThreadState.CLOSED or view.open_turn is not None:
        return NOTHING
    if outline is not None and view.workflow_active and view.workflow == str(outline.workflow):
        host_messages = own_messages(view.uncovered_messages, view.host)
        workflow_decision = _workflow_decision(
            view,
            outline,
            person_inputs,
            host_messages,
            needed_steps=needed_steps,
            handed_on=handed_on,
        )
        if workflow_decision is not None:
            return workflow_decision
    if view.attached_connector is None:
        return NOTHING
    asked = view.asked_correction
    waiting = view.open_human_step
    if asked is not None and waiting is not None and waiting.request_entry == asked.review_entry:
        candidate = f"correction:{asked.reply_entry}"
        if candidate not in view.blocked_candidates:
            return RequestAgentTurn(
                turn_kind=TurnKind.STEP,
                step_key=None,
                covers=(),
                candidate=candidate,
                requested_by=UserId.parse(asked.requested_by),
                correction=asked,
            )
    # A sender whose reply the log records a problem for holds up no one else (Sol S2).
    for reply in replies(
        view.uncovered_messages, host=view.host, serves_participants=serves_participants
    ):
        candidate = reply_candidate(reply[-1].number)
        held = all(message.number in view.held_messages for message in reply)
        if not held and candidate not in view.blocked_candidates:
            return RequestAgentTurn(
                turn_kind=TurnKind.REPLY,
                step_key=None,
                covers=reply,
                candidate=candidate,
                requested_by=UserId.parse(reply[0].author_user_id),
            )
    return NOTHING


def asked_again(view: PathView, path: Sequence[ThreadEntry], stopped: int) -> TurnId | None:
    """The open turn that asks again what the turn requested at entry `stopped` asked (its
    step, or one of its messages), if one does: what a person's Stop of that turn, ended
    meanwhile, stops, so the Stop decides the request, not one attempt at it."""
    open_turn = view.open_turn
    request = next((entry.payload for entry in path if entry.number == stopped), None)
    if open_turn is None or open_turn.request_entry == stopped:
        return None
    if not isinstance(request, TurnRequestedPayload):
        return None
    same_step = request.step_key is not None and open_turn.step_key == request.step_key
    again = same_step or bool(set(request.covers) & set(open_turn.covers))
    return TurnId.parse(open_turn.turn_id) if again else None


def run_needs(outline: WorkflowOutline, target: str, needed_steps: NeededSteps) -> frozenset[str]:
    """The steps a run to `target` runs (PC-4): the target, every step before it that starts
    by itself or that a later step requires (`needed_steps`), and every step whose output one
    of those reads, directly or through another. Every other step before it that starts on
    request is skipped on the way."""
    keys = outline.keys
    if target not in keys:
        return frozenset()
    before = {step.key: step for step in outline.steps[: keys.index(target) + 1]}
    needed = {
        key
        for key, step in before.items()
        if key == target or step.start is StepStart.AUTOMATIC or needed_steps.get(key)
    }
    pending = list(needed)
    while pending:
        step = before[pending.pop()]
        reads = {source for source, _part in step.input_bindings.values()}
        if step.reviews is not None:
            reads.add(step.reviews[0])
        for source in reads - needed:
            if source in before:
                needed.add(source)
                pending.append(source)
    return frozenset(needed)


def run_skips(outline: WorkflowOutline, needed_steps: NeededSteps) -> dict[str, tuple[str, ...]]:
    """For each step, the steps on request before it that a run to it skips (`run_needs`)."""
    skips: dict[str, tuple[str, ...]] = {}
    for index, target in enumerate(outline.steps):
        needed = run_needs(outline, target.key, needed_steps)
        skips[target.key] = tuple(
            step.key
            for step in outline.steps[:index]
            if step.start is StepStart.ON_REQUEST and step.key not in needed
        )
    return skips


def _runs_to(outline: WorkflowOutline, target: str | None, key: str) -> bool:
    """The host runs the Workflow to `target` (F100), and `key` is at or before it."""
    keys = outline.keys
    return (
        target is not None
        and key in keys
        and target in keys
        and keys.index(key) <= keys.index(target)
    )


def _workflow_decision(  # noqa: PLR0911, PLR0913 - each rule ends the decision; the plan by name
    view: PathView,
    outline: WorkflowOutline,
    person_inputs: PersonInputs,
    host_messages: tuple[UncoveredMessage, ...],
    *,
    needed_steps: NeededSteps,
    handed_on: frozenset[str],
) -> Decision | None:
    states = [view.step_progress[step.key].state for step in outline.steps]
    if not view.workflow_completed and all(
        state in {StepProgressState.DONE, StepProgressState.SKIPPED} for state in states
    ):
        return COMPLETE_WORKFLOW
    for step in outline.steps:
        progress = view.step_progress[step.key]
        # A fresh retry starts by itself, so not on a value only a hand-on gives (Sol, cut 1b).
        retry = progress.state is StepProgressState.FAILED and progress.retry_fresh
        if retry and view.attached_connector is not None and step.key not in handed_on:
            candidate = f"{step_candidate(step.key)}:fresh"
            if candidate not in view.blocked_candidates:
                return RequestAgentTurn(
                    turn_kind=TurnKind.STEP,
                    step_key=step.key,
                    covers=host_messages,
                    candidate=candidate,
                    retry_talk=progress.retry_talk,
                )
        if progress.state is not StepProgressState.DUE:
            continue
        candidate = step_candidate(step.key)
        run_to = _runs_to(outline, view.run_to, step.key)
        if (
            run_to
            and view.run_to is not None
            and step.key not in run_needs(outline, view.run_to, needed_steps)
        ):
            return RecordWorkflowEvent(WorkflowEventKind.SKIPPED, step.key)
        if not (progress.automatic_eligible or run_to) or candidate in view.blocked_candidates:
            return None
        if person_inputs.get(step.key) or (step.key in handed_on and not run_to):
            return None
        if step.kind == "human":
            waiting = view.open_human_step is not None
            return None if waiting else RequestHumanStep(step_key=step.key, candidate=candidate)
        starts = step.start is StepStart.AUTOMATIC or run_to
        if step.kind == "tool":
            connector_ready = step.runs_on_server or view.attached_connector is not None
            if starts and connector_ready:
                return RequestToolTurn(step_key=step.key, candidate=candidate)
            return None
        # "Stop before agent steps" (O4): one that would start by itself waits to be run.
        stops = view.settings.stop_before_agent_steps and not run_to
        if starts and not stops and view.attached_connector is not None:
            return RequestAgentTurn(
                turn_kind=TurnKind.STEP,
                step_key=step.key,
                covers=host_messages,
                candidate=candidate,
            )
        return None
    return None
