"""Spec: decisions-frontend.md F100, "run the workflow to this step", as a notebook's "run to
here". While the host runs the Workflow to a step, every step up to it starts by itself, also
one that starts on request; the run ends once that step is done or skipped and stops there:
the next step waits to be run, even one that starts by itself. On the way, a step that starts
on request runs only if a step the run runs reads its output; otherwise the runner skips it
(PC-4, Johannes, 28 Oct: "We want to not do unecessary work"). Pure, over synthetic logs;
fictional IDs."""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import NOTHING_NEEDED, OutputPartName, StepStart
from dmw.kernel.ids import TurnId
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import NO_PERSON_INPUTS, WorkflowOutline
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import (
    NoDecision,
    RecordWorkflowEvent,
    RequestAgentTurn,
    RequestHumanStep,
    decide,
    run_skips,
)
from dmw.threads.domain.workflow_event_entries import (
    RunValues,
    WorkflowEventKind,
    WorkflowEventPayload,
)
from dmw.threads.protocol.turns import TurnKind, TurnOutcome
from tests.threads.log_builder import OUTLINE, WORKFLOW, LogBuilder

if TYPE_CHECKING:
    from dmw.content.public.process import NeededSteps
    from dmw.threads.domain.path_types import PathView


def _view(log: LogBuilder) -> PathView:
    return fold_path(log.entries, OUTLINE, first_own_number=1)


def _run_to(log: LogBuilder, step_key: str | None) -> None:
    log.appended(
        WorkflowEventPayload(
            kind="workflow_event", event=WorkflowEventKind.RUN_TO, step_key=step_key, workflow=None
        )
    )


def _reviewed() -> LogBuilder:
    """Annotate done and its review answered: `propose`, which starts on request, is due."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    log.answered(log.human_step("review"))
    return log


def test_a_step_on_request_waits_until_someone_starts_it() -> None:
    assert (
        decide(_view(_reviewed()), OUTLINE, NO_PERSON_INPUTS, serves_participants=False)
        == NoDecision()
    )


def test_running_to_a_step_starts_the_steps_on_request_up_to_it() -> None:
    log = _reviewed()
    _run_to(log, "propose")

    decision = decide(_view(log), OUTLINE, NO_PERSON_INPUTS, serves_participants=False)

    assert isinstance(decision, RequestAgentTurn)
    assert (decision.turn_kind, decision.step_key) == (TurnKind.STEP, "propose")


def test_the_run_ends_at_its_step_and_starts_nothing_after_it() -> None:
    log = LogBuilder().started(workflow=True)
    log.attached()
    _run_to(log, "review")
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    assert _view(log).run_to == "review"

    log.answered(log.human_step("review"))
    view = _view(log)

    assert view.run_to is None
    assert decide(view, OUTLINE, NO_PERSON_INPUTS, serves_participants=False) == NoDecision()


def test_stopping_the_run_leaves_the_step_on_request_waiting() -> None:
    log = _reviewed()
    _run_to(log, "propose")
    _run_to(log, None)

    view = _view(log)

    assert view.run_to is None
    assert decide(view, OUTLINE, NO_PERSON_INPUTS, serves_participants=False) == NoDecision()


def _annotated(*, run_to: str | None) -> LogBuilder:
    """Annotate done; the review after it starts by itself unless a run stopped before it."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    if run_to is not None:
        _run_to(log, run_to)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    return log


def test_a_run_to_a_step_stops_before_the_step_after_it_even_one_that_starts_by_itself() -> None:
    view = _view(_annotated(run_to="annotate"))

    assert view.step_progress["review"].state is StepProgressState.DUE
    assert decide(view, OUTLINE, NO_PERSON_INPUTS, serves_participants=False) == NoDecision()


def test_without_a_run_to_a_step_the_next_step_starts_by_itself_as_declared() -> None:
    assert decide(
        _view(_annotated(run_to=None)), OUTLINE, NO_PERSON_INPUTS, serves_participants=False
    ) == (RequestHumanStep(step_key="review", candidate="step:review"))


def _agents(*steps: tuple[str, StepStart, str | None]) -> WorkflowOutline:
    """Agent steps in order: key, how it starts, and the earlier step whose result it reads."""
    base = OUTLINE.steps[0]
    return WorkflowOutline(
        workflow=WORKFLOW,
        steps=tuple(
            replace(
                base,
                key=key,
                start=start,
                input_bindings=MappingProxyType(
                    {} if reads is None else {"input": (reads, OutputPartName.RESULT)}
                ),
            )
            for key, start, reads in steps
        ),
    )


def _first_done_running_to(outline: WorkflowOutline, target: str) -> LogBuilder:
    """The first step done, with a run to `target` asked for before it ran."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    _run_to(log, target)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key=outline.steps[0].key))
    return log


def _decide(
    log: LogBuilder, outline: WorkflowOutline, needed: NeededSteps = NOTHING_NEEDED
) -> object:
    return decide(
        fold_path(log.entries, outline, first_own_number=1),
        outline,
        NO_PERSON_INPUTS,
        serves_participants=False,
        needed_steps=needed,
    )


AUTO, ON_REQUEST = StepStart.AUTOMATIC, StepStart.ON_REQUEST


def test_a_run_skips_a_step_on_request_that_nothing_on_the_way_reads_and_goes_on() -> None:
    outline = _agents(("first", AUTO, None), ("optional", ON_REQUEST, None), ("target", AUTO, None))
    log = _first_done_running_to(outline, "target")

    assert _decide(log, outline) == RecordWorkflowEvent(WorkflowEventKind.SKIPPED, "optional")

    log.appended(
        WorkflowEventPayload(
            kind="workflow_event",
            event=WorkflowEventKind.SKIPPED,
            step_key="optional",
            workflow=None,
        ),
        by_system=True,
    )
    decision = _decide(log, outline)
    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "target"


@pytest.mark.parametrize(
    ("steps", "needed"),
    [
        # Johannes, 13 Nov 20:12: a skip must not leave a later step without its input. A run
        # to a step before that later step runs the step it requires (ADR-0047, D1), and says
        # so in what it skips.
        (
            (
                ("first", AUTO, None),
                ("optional", ON_REQUEST, None),
                ("target", AUTO, None),
                ("later", AUTO, "optional"),
            ),
            {"optional": frozenset({"later.input"})},
        ),
        # The target reads its output.
        (
            (("first", AUTO, None), ("optional", ON_REQUEST, None), ("target", AUTO, "optional")),
            NOTHING_NEEDED,
        ),
        # An automatic step on the way reads it.
        (
            (
                ("first", AUTO, None),
                ("optional", ON_REQUEST, None),
                ("reader", AUTO, "optional"),
                ("target", ON_REQUEST, None),
            ),
            NOTHING_NEEDED,
        ),
    ],
    ids=["a later step requires it", "the target reads it", "a step on the way reads it"],
)
def test_a_run_runs_a_step_on_request_a_later_step_requires_and_never_skips_it(
    steps: tuple[tuple[str, StepStart, str | None], ...], needed: NeededSteps
) -> None:
    outline = _agents(*steps)

    decision = _decide(_first_done_running_to(outline, "target"), outline, needed)

    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "optional"
    if needed is not NOTHING_NEEDED:
        assert run_skips(outline, needed)["target"] == ()
        assert run_skips(outline, NOTHING_NEEDED)["target"] == ("optional",)


def test_a_run_keeps_the_current_steps_typed_values_until_that_step_is_requested() -> None:
    """PC-3: the values go with the run, so the runner's request of the step takes them."""
    log = _reviewed()
    log.appended(
        WorkflowEventPayload(
            kind="workflow_event",
            event=WorkflowEventKind.RUN_TO,
            step_key="propose",
            workflow=None,
            run_values=RunValues(step_key="propose", values={"note": "Fictional note"}),
        )
    )
    view = _view(log)
    assert dict(view.run_values_for("propose")) == {"note": "Fictional note"}
    assert dict(view.run_values_for("review")) == {}

    turn = TurnId.generate()
    log.requested(turn, step_key="propose")
    assert _view(log).run_values is None


def test_a_run_without_values_writes_the_entry_as_before() -> None:
    payload = WorkflowEventPayload(
        kind="workflow_event", event=WorkflowEventKind.RUN_TO, step_key="propose", workflow=None
    )
    assert "run_values" not in payload.model_dump()


def test_a_failed_step_on_the_way_ends_the_run() -> None:
    """Terra TR-B1b-05: the run no longer says it runs to its step once a step failed."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    _run_to(log, "propose")
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"), outcome=TurnOutcome.FAILED)

    view = _view(log)

    assert view.step_progress["annotate"].state is StepProgressState.FAILED
    assert view.run_to is None
