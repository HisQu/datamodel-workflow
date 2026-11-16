"""Spec: WD-4, the live run graph (Johannes, 30 Oct 11:35: "showing the inputs/outputs of each
step … changing the states of the set variables"). Module C says what each step's latest
attempt made and how each sub-workflow stands, so the graph renders them and derives
nothing; an attempt shows its own outputs, never an earlier one's (W-22). The detail stays
bounded on every state update (Sol design review, finding 2). Pure, over synthetic logs;
fictional IDs and texts."""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import OutputPartName, ValueKind
from dmw.kernel.ids import TurnId
from dmw.kernel.json_forms import jcs_digest
from dmw.threads.domain import status_projection
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import NO_PERSON_INPUTS, PartOutput, WorkflowOutline
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.projected_values import projected_value
from dmw.threads.domain.status_projection import (
    ProjectedStep,
    projected_groups,
    step_details,
)
from dmw.threads.domain.thread_status import (
    StepDisplayState,
    folded_status,
    folded_steps,
    group_display_state,
)
from dmw.threads.domain.turn_entries import ToolValueOutput
from tests.threads.log_builder import OUTLINE, LogBuilder
from tests.threads.tool_turn_log import built_in_tool_request, tool_turn_finished

if TYPE_CHECKING:
    import pytest
    from pydantic import JsonValue


def test_a_rerun_shows_only_what_its_own_attempt_made() -> None:
    log = LogBuilder().started(workflow=True)
    first = TurnId.generate()
    first_finish = log.finished(first, log.requested(first, step_key="annotate"))
    done = fold_path(log.entries, OUTLINE, first_own_number=1)
    assert done.attempts_outputs() == {
        "annotate": {OutputPartName.ANSWER: done.outputs[("annotate", OutputPartName.ANSWER)]}
    }
    assert done.outputs[("annotate", OutputPartName.ANSWER)].entry == first_finish

    again = TurnId.generate()
    request = log.requested(again, step_key="annotate")
    running = fold_path(log.entries, OUTLINE, first_own_number=1)
    assert running.attempts_outputs() == {}
    assert running.attempt_output("annotate", OutputPartName.ANSWER) is None

    second_finish = log.finished(again, request)
    rerun = fold_path(log.entries, OUTLINE, first_own_number=1)
    made = rerun.attempt_output("annotate", OutputPartName.ANSWER)
    assert made is not None
    assert made.entry == second_finish


def test_an_attempt_lists_its_own_agents_tool_runs_and_a_rerun_only_its_own() -> None:
    """WD-4 L-2a, L2-C2 (Sol design review r0, F2): a call belongs to the attempt whose
    request started its agent turn; finished, it keeps its outcome; open, C's one turn rule
    names it; a rerun's attempt shows none of the first attempt's."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    agent, done, open_run = TurnId.generate(), TurnId.generate(), TurnId.generate()
    request = log.requested(agent, step_key="annotate")
    done_request = log.appended(
        built_in_tool_request(done, step_key=None, based_on_entry=request, called_in=agent)
    )
    finish = log.appended(tool_turn_finished(done, done_request))
    log.appended(
        built_in_tool_request(open_run, step_key=None, based_on_entry=request, called_in=agent)
    )

    def runs(builder: LogBuilder) -> list[tuple[str, StepDisplayState | None, int | None]]:
        view = fold_path(builder.entries, OUTLINE, first_own_number=1)
        steps = folded_steps(view, OUTLINE, NO_PERSON_INPUTS)
        folded = folded_status(view, steps, OUTLINE)
        details = step_details(
            steps, folded, view, turn_states={}, waits=(), open_turn_on_server=False
        )
        attempt = next(step.attempt for step in details if step.step_key == "annotate")
        assert attempt is not None
        return [(run.turn_id, run.display_state, run.finished_entry) for run in attempt.tool_runs]

    assert runs(log) == [
        (str(open_run), StepDisplayState.QUEUED, None),
        (str(done), StepDisplayState.DONE, finish),
    ], "open ones first, then in the order asked"

    # A branch keeps the attempt: its finished call as it ended, the call still open on the
    # parent's path with no state, never queued or running here, both history in the order
    # asked (Sol code review c1, C1-02).
    log.finished(agent, request)
    log.forked(f"{log.thread_id}#{log.entries[-1].number}")
    assert runs(log) == [(str(done), StepDisplayState.DONE, finish), (str(open_run), None, None)]

    again = TurnId.generate()
    log.requested(again, step_key="annotate")
    assert runs(log) == []


def test_a_value_says_how_a_text_begins_or_how_many_a_set_holds() -> None:
    text = projected_value(
        "answer", PartOutput(entry=5, kind=ValueKind.TEXT, text="x" * 500, structured=None)
    )
    # The accepted bound (the product lead, 31 Oct): a card's line of 160 characters.
    assert (text.text, text.count) == ("x" * 160, None)
    units: list[JsonValue] = [
        {"unit": f"u{number}", "text": "A fictional unit."} for number in range(3)
    ]
    listed = ToolValueOutput(
        output_kind="value", value_kind=ValueKind.TEXT_UNITS, value=units, digest=jcs_digest(units)
    )
    made = projected_value(
        "units", PartOutput(entry=6, kind=ValueKind.TEXT_UNITS, text=None, structured=listed)
    )
    assert (made.text, made.count, made.entry) == (None, 3, 6)


def test_an_identifier_never_shows_as_a_values_text() -> None:
    """Sol design review r1-F3: a kept memory's result is its ID; the card names its kind."""
    memory = ToolValueOutput(
        output_kind="value",
        value_kind=ValueKind.MEMORY,
        value="mem-0001",
        digest=jcs_digest("mem-0001"),
    )
    made = projected_value(
        "result", PartOutput(entry=7, kind=ValueKind.MEMORY, text="mem-0001", structured=memory)
    )
    assert (made.text, made.count, made.kind) == (None, None, ValueKind.MEMORY)


def test_the_detail_carries_at_most_its_budget_of_values_and_counts_the_rest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    log.answered(log.human_step("review"))
    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    steps = folded_steps(view, OUTLINE, NO_PERSON_INPUTS)
    made = sum(len(parts) for parts in view.attempts_outputs().values())
    monkeypatch.setattr(status_projection, "DETAIL_VALUES", 1)

    details = step_details(
        steps,
        folded_status(view, steps, OUTLINE),
        view,
        turn_states={},
        waits=(),
        open_turn_on_server=False,
    )

    attempts = [step.attempt for step in details if step.attempt is not None]
    assert [value.name for attempt in attempts for value in attempt.outputs] == [
        OutputPartName.ANSWER
    ]
    assert sum(attempt.outputs_omitted for attempt in attempts) == made - 1 > 0


def test_a_closed_sub_workflow_shows_what_its_first_unsettled_step_shows() -> None:
    """The product lead's rule (W-22 owner, 31 Oct): one rule from the steps' own states."""
    shown = StepDisplayState
    assert group_display_state([shown.DONE, shown.FAILED, shown.UPCOMING]) is shown.FAILED
    assert group_display_state([shown.DONE, shown.APPROVAL, shown.UPCOMING]) is shown.APPROVAL
    assert group_display_state([shown.DONE, shown.RUNNING, shown.UPCOMING]) is shown.RUNNING
    assert group_display_state([shown.SKIPPED, shown.READY]) is shown.READY
    assert group_display_state([shown.UPCOMING, shown.UPCOMING]) is shown.UPCOMING
    assert group_display_state([shown.DONE, shown.SKIPPED]) is shown.DONE
    assert group_display_state([shown.SKIPPED, shown.SKIPPED]) is shown.SKIPPED


def _step(key: str, state: StepDisplayState) -> ProjectedStep:
    return ProjectedStep(step_key=key, progress=StepProgressState.NOT_DUE, display_state=state)


def test_each_sub_workflow_takes_its_own_steps_nested_groups_included() -> None:
    groups = projected_groups(
        [
            _step("prepare", StepDisplayState.DONE),
            _step("model.match", StepDisplayState.DONE),
            _step("model.examples.pick", StepDisplayState.RUNNING),
            _step("model.examples.check", StepDisplayState.UPCOMING),
            _step("release", StepDisplayState.UPCOMING),
        ]
    )
    assert [
        (group.group_key, group.display_state, group.settled_steps, group.steps) for group in groups
    ] == [
        ("model", StepDisplayState.RUNNING, 1, 3),
        ("model.examples", StepDisplayState.RUNNING, 0, 2),
    ]


def test_a_group_that_stopped_part_way_says_so_and_never_reads_running() -> None:
    """Sol design review finding 3 (X08): a change set scrapped at review settles the review
    without advancing to merge (`test_change_set_review_progress`); nothing runs."""
    (group,) = projected_groups(
        [
            _step("change.propose", StepDisplayState.DONE),
            _step("change.review", StepDisplayState.DONE),
            _step("change.merge", StepDisplayState.UPCOMING),
        ]
    )
    assert (group.display_state, group.settled_steps, group.steps) == (
        StepDisplayState.UPCOMING,
        2,
        3,
    )


GROUPED: Final = WorkflowOutline(
    workflow=OUTLINE.workflow,
    steps=tuple(
        replace(step, key=f"model.{step.key}", input_bindings=MappingProxyType({}))
        for step in OUTLINE.steps
    ),
)


def test_a_finished_runs_part_done_group_shows_its_remainder_as_its_steps_show_it() -> None:
    """The product lead's case (31 Oct): a Run closed after the group's first step; the
    group says what its first unsettled step says, and how far it got."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="model.annotate"))
    log.closed()
    view = fold_path(log.entries, GROUPED, first_own_number=1)
    steps = folded_steps(view, GROUPED, NO_PERSON_INPUTS)
    details = step_details(
        steps,
        folded_status(view, steps, GROUPED),
        view,
        turn_states={},
        waits=(),
        open_turn_on_server=False,
    )

    (group,) = projected_groups(details)

    review = next(step for step in details if step.step_key == "model.review")
    assert (group.display_state, group.settled_steps, group.steps) == (review.display_state, 1, 3)
    assert group.display_state is not StepDisplayState.RUNNING
