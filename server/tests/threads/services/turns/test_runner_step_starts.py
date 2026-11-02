"""When the runner starts a step by itself (threads.md T-7): pure tables over synthetic logs,
folded by the same function the runner uses. Fictional IDs only.

- G4 (the Workflows lead, 2 Nov; proposal 0.4; 5A): a step on request that no later step
  requires doesn't hold the Run: the runner records it as skipped, and the next step starts.
  One a later step requires, or the last step, still waits for its person.
- O4 (proposal 0.8; built provisionally, awaiting Johannes's answer): while the Run stops before
  agent steps, an automatic agent step waits to be run."""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType

from dmw.content.public.process import StepStart
from dmw.threads import TurnKind
from dmw.threads.domain.path_types import NO_PERSON_INPUTS, WorkflowOutline
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import NoDecision, RecordWorkflowEvent, RequestAgentTurn, decide
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind
from tests.threads.log_builder import OUTLINE, WORKFLOW, LogBuilder, settings

_AGENT = OUTLINE.steps[0]
"""An automatic agent step of the fictional Workflow."""


def _plan_then_propose(*, propose_requires_plan: bool) -> WorkflowOutline:
    plan = replace(_AGENT, key="plan", start=StepStart.ON_REQUEST)
    propose = replace(
        _AGENT,
        key="propose",
        input_bindings=MappingProxyType({"plan": ("plan", "answer")}),
        requires=frozenset({"plan"}) if propose_requires_plan else frozenset(),
    )
    return WorkflowOutline(workflow=WORKFLOW, steps=(plan, propose))


def _decided(log: LogBuilder, outline: WorkflowOutline) -> object:
    view = fold_path(log.entries, outline, first_own_number=1)
    return decide(view, outline, NO_PERSON_INPUTS, serves_participants=False)


def test_an_on_request_step_no_later_step_requires_is_passed_over_and_the_next_starts() -> None:
    outline = _plan_then_propose(propose_requires_plan=False)
    log = LogBuilder().started(workflow=True).attached()

    assert _decided(log, outline) == RecordWorkflowEvent(WorkflowEventKind.SKIPPED, "plan")
    log.skipped("plan")
    started = _decided(log, outline)
    assert isinstance(started, RequestAgentTurn)
    assert (started.turn_kind, started.step_key) == (TurnKind.STEP, "propose")


def test_an_on_request_step_a_later_step_requires_still_holds_the_run() -> None:
    outline = _plan_then_propose(propose_requires_plan=True)
    log = LogBuilder().started(workflow=True).attached()

    assert isinstance(_decided(log, outline), NoDecision)


def test_an_on_request_last_step_waits_for_its_person() -> None:
    outline = WorkflowOutline(
        workflow=WORKFLOW, steps=(replace(_AGENT, start=StepStart.ON_REQUEST),)
    )
    log = LogBuilder().started(workflow=True).attached()

    assert isinstance(_decided(log, outline), NoDecision)


def test_a_run_that_stops_before_agent_steps_starts_none_by_itself() -> None:
    outline = WorkflowOutline(workflow=WORKFLOW, steps=(_AGENT,))
    stops = settings().model_copy(update={"stop_before_agent_steps": True})

    assert isinstance(
        _decided(LogBuilder().started(workflow=True).attached(), outline), RequestAgentTurn
    )
    stopped = LogBuilder().started(workflow=True, thread_settings=stops).attached()
    assert isinstance(_decided(stopped, outline), NoDecision)
