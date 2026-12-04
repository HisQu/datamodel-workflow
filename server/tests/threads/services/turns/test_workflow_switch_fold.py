"""Spec: F126 (ADR-0040, built provisionally, awaiting acceptance), the log half. A
`workflow_event: started` on a Thread that follows a Workflow switches it to another in the
same Thread: what the left Workflow's steps made moves aside, so the new one's steps never
read it under a key they share; the outputs the switch names fill the new one's inputs; a
waiting human request is withdrawn; the new first step is due and nothing runs by itself.
A log from before F126 folds as before. Pure, over synthetic logs; fictional IDs."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.public.process import OutputPartName, StepStart
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ThreadId, TurnId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.domain.entries import HumanInputPayload, ThreadEntry
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import Departure, WorkflowOutline
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import NOTHING, decide
from dmw.threads.domain.turn_entries import InstanceDataSet, InstanceEvidence, InstanceStatement
from dmw.threads.domain.workflow_event_entries import (
    CarriedOutput,
    WorkflowEventKind,
    WorkflowEventPayload,
)
from dmw.threads.preparation.retry_basis import NOTHING_RETRIED
from dmw.threads.preparation.wiring_facts import person_inputs
from tests.content.fictional_definitions import REVIEW_STEP
from tests.threads.log_builder import OUTLINE, WORKFLOW, LogBuilder
from tests.threads.planned_workflows import agent_step, planned

_BLOB: Final = "4c29f623ecb8af5d9411ee19bfc48f9f839c9e9e"
SWITCHED_TO: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId(_BLOB))
DOCUMENT: Final = "0192f0c1-0000-7000-8000-000000000001@" + "a" * 40


# The Workflow switched to checks what it is given first, which a person gives unless an
# output is carried in, then annotates under a key the first Workflow also uses.
SWITCHED: Final = planned(
    ("check", REVIEW_STEP.definition, StepStart.AUTOMATIC, {}),
    ("annotate", agent_step(), StepStart.ON_REQUEST, {}),
    workflow=SWITCHED_TO,
)
OTHER: Final = SWITCHED.outline


def _statements() -> InstanceDataSet:
    return InstanceDataSet(
        output_kind="instance_data",
        document=DOCUMENT,
        model="0192f0c1-0000-7000-8000-000000000002@" + "b" * 40,
        statements=(
            InstanceStatement(
                triples=('<urn:dmw:entity:ada> <http://x/name> "Ada" .',),
                evidence=(
                    InstanceEvidence(segment=f"{DOCUMENT}#head", start=0, end=3, quote="Ada"),
                ),
                note="",
            ),
        ),
    )


def _annotated(log: LogBuilder) -> int:
    """The first Workflow's agent step `annotate` answers; the entry of its answer."""
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    return log.finished(turn, request)


def _reviewed(log: LogBuilder) -> int:
    """The first Workflow's human step `review` is answered with statements."""
    request = log.human_step("review")
    return log.appended(
        HumanInputPayload(
            kind="human_input",
            answers_entry=request,
            comment=None,
            choice=None,
            result=_statements(),
        )
    )


def _switch(
    log: LogBuilder,
    *,
    to: VersionRef = SWITCHED_TO,
    left: VersionRef | None = WORKFLOW,
    after_step: str | None = None,
    carried: tuple[CarriedOutput, ...] = (),
    supersedes: int | None = None,
) -> int:
    return log.appended(
        WorkflowEventPayload(
            kind="workflow_event",
            event=WorkflowEventKind.STARTED,
            step_key=None,
            workflow=str(to),
            from_workflow=None if left is None else str(left),
            after_step=after_step,
            carried=carried,
            supersedes=supersedes,
        )
    )


def test_the_left_workflows_outputs_move_aside_so_a_shared_step_key_reads_nothing() -> None:
    log = LogBuilder().started(workflow=True)
    answer = _annotated(log)
    _switch(log)

    view = fold_path(log.entries, OTHER, first_own_number=1)

    assert view.workflow == str(SWITCHED_TO)
    assert ("annotate", OutputPartName.ANSWER) not in view.outputs
    assert [
        (made.workflow, made.step_key, made.part, made.output.entry)
        for made in view.earlier_outputs
    ] == [(str(WORKFLOW), "annotate", OutputPartName.ANSWER, answer)]
    assert view.step_progress["check"].state is StepProgressState.DUE
    assert view.step_progress["annotate"].state is StepProgressState.NOT_DUE
    # Nothing runs by itself: the person runs the new first step (T-7, F100), giving what
    # it checks, as nothing was carried in.
    assert not view.step_progress["check"].automatic_eligible
    asked = person_inputs(SWITCHED.planner, view, NOTHING_RETRIED)
    assert asked["check"] == frozenset({"annotations"})
    assert decide(view, OTHER, asked, serves_participants=False) == NOTHING


def test_the_named_output_fills_the_input_of_the_workflow_switched_to() -> None:
    log = LogBuilder().started(workflow=True)
    _annotated(log)
    reviewed = _reviewed(log)
    _switch(
        log,
        carried=(CarriedOutput(destination="check.annotations", entry=reviewed, part="result"),),
    )

    view = fold_path(log.entries, OTHER, first_own_number=1)

    carried = view.carried_output("check", "annotations")
    assert carried is not None
    assert (carried.step_key, carried.part, carried.output.entry) == ("review", "result", reviewed)
    assert isinstance(carried.output.structured, InstanceDataSet)
    assert view.carried_slots("check") == frozenset({"annotations"})
    assert view.carried_slots("annotate") == frozenset()

    # The carried output is the input a person would give: a run to the step asks it.
    log.appended(
        WorkflowEventPayload(
            kind="workflow_event",
            event=WorkflowEventKind.RUN_TO,
            step_key="check",
            workflow=None,
        )
    )
    running = fold_path(log.entries, OTHER, first_own_number=1)
    asked = person_inputs(SWITCHED.planner, running, NOTHING_RETRIED)
    assert asked["check"] == frozenset()
    decision = decide(running, OTHER, asked, serves_participants=False)
    assert getattr(decision, "step_key", None) == "check"


def test_a_branch_onto_another_version_drops_the_carried_outputs_as_it_drops_start_values() -> None:
    # The carry fits the version switched to; another version may wire or type that slot
    # otherwise, so its step asks for its own input (Sol S10).
    log = LogBuilder().started(workflow=True)
    reviewed = _reviewed(log)
    _switch(
        log,
        carried=(CarriedOutput(destination="check.annotations", entry=reviewed, part="result"),),
    )
    revised = VersionRef(item_id=SWITCHED_TO.item_id, version=GitObjectId("5" * 40))

    for workflow, carried in ((SWITCHED_TO, frozenset({"annotations"})), (revised, frozenset())):
        fork = LogBuilder(thread_id=ThreadId.generate(), first=log.first + len(log.entries))
        fork.forked(f"{log.thread_id}#{fork.first - 1}", workflow=workflow)
        outline = WorkflowOutline(workflow=workflow, steps=OTHER.steps)
        view = fold_path([*log.entries, *fork.entries], outline, first_own_number=fork.first)
        assert view.carried_slots("check") == carried


def test_switching_back_starts_the_first_workflow_afresh_with_everything_made_kept() -> None:
    log = LogBuilder().started(workflow=True)
    first = _annotated(log)
    _switch(log, after_step="review")
    _switch(log, to=WORKFLOW, left=SWITCHED_TO)

    view = fold_path(log.entries, OUTLINE, first_own_number=1)

    assert view.workflow == str(WORKFLOW)
    assert ("annotate", OutputPartName.ANSWER) not in view.outputs
    assert [(made.workflow, made.output.entry) for made in view.earlier_outputs] == [
        (str(WORKFLOW), first)
    ]
    assert view.step_progress["annotate"].state is StepProgressState.DUE
    assert view.step_progress["review"].state is StepProgressState.NOT_DUE
    assert dict(view.carried) == {}
    # Each departure as its entry recorded it, also one after a step that made nothing
    # (a skipped `review`) or before any step settled.
    assert view.departures == (
        Departure(str(WORKFLOW), "review"),
        Departure(str(SWITCHED_TO), None),
    )


def test_a_switch_withdraws_the_waiting_human_request_and_a_late_answer_settles_nothing() -> None:
    log = LogBuilder().started(workflow=True)
    _annotated(log)
    waiting = log.human_step("review")
    _switch(log, supersedes=waiting)
    log.appended(
        HumanInputPayload(
            kind="human_input",
            answers_entry=waiting,
            comment="Late, after the switch.",
            choice=None,
            result=None,
        )
    )

    view = fold_path(log.entries, OTHER, first_own_number=1)

    assert view.open_human_step is None
    assert waiting in view.superseded_requests
    assert view.outputs == {}
    assert view.step_progress["check"].state is StepProgressState.DUE


def test_a_log_from_before_f126_keeps_its_bytes_and_folds_as_before() -> None:
    """A Workflow attached to a free Thread: the entry names no Workflow left and carries
    nothing, so it is stored as before and nothing moves aside."""
    log = LogBuilder().started(workflow=False)
    _switch(log, to=WORKFLOW, left=None)
    stored = log.entries[-1].model_dump(mode="json")
    assert set(stored["payload"]) == {"kind", "event", "step_key", "workflow"}
    assert ThreadEntry.model_validate(stored).model_dump(mode="json") == stored

    view = fold_path(log.entries, OUTLINE, first_own_number=1)

    assert view.workflow == str(WORKFLOW)
    assert view.earlier_outputs == ()
    assert dict(view.carried) == {}
    assert view.step_progress["annotate"].state is StepProgressState.DUE


@pytest.mark.parametrize("defect", ["output_not_made", "another_workflow_left"])
def test_a_switch_the_path_cannot_have_made_is_a_log_defect(defect: str) -> None:
    log = LogBuilder().started(workflow=True)
    answer = _annotated(log)
    if defect == "output_not_made":
        _switch(
            log,
            carried=(CarriedOutput(destination="check.annotations", entry=answer, part="result"),),
        )
    else:
        _switch(log, left=SWITCHED_TO)

    with pytest.raises(DmwError) as raised:
        fold_path(log.entries, OTHER, first_own_number=1)

    assert raised.value.code is ErrorCode.THREAD_LOG_INVALID
