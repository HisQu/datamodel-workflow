"""Spec: a run's outcome is what its Workflow declares it promises, read from the current
attempt's recorded evidence, apart from its completion (W-22, BW-B-03). Module D's report
status and module B's change-set outcome are shown as they wrote them; no other attempt's
evidence counts."""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.public.process import (
    ChangeSetMerged,
    CheckPasses,
    ChoiceMade,
    OutcomeCondition,
    OutputPartName,
    ResolvedOutcome,
    ValueKind,
)
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetEvent
from dmw.kernel.ids import ChangeSetId, TurnId
from dmw.kernel.json_forms import jcs_digest
from dmw.threads.domain.entries import HumanInputPayload, OutcomeNoticePayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import NO_PERSON_INPUTS, PathView, WorkflowOutline
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.thread_status import (
    SETTLED_SHOWN,
    StepDisplayState,
    folded_status,
    folded_steps,
    group_display_state,
    step_display_state,
)
from dmw.threads.domain.turn_entries import ChangeSetResult, StepOutputPayload, ToolValueOutput
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.domain.workflow_outcome import (
    ConditionState,
    OutcomeState,
    WorkflowOutcome,
    workflow_outcome,
)
from tests.threads.log_builder import OTHER, OUTLINE, WORKFLOW, LogBuilder
from tests.threads.tool_turn_log import built_in_tool_request, tool_turn_finished

if TYPE_CHECKING:
    from pydantic import JsonValue

CHECK = CheckPasses(kind="check_passes", step="check", part="report")
MERGED = ChangeSetMerged(kind="change_set_merged", step="review", part="result")
DRAFT, CHECKER, REVIEWER = (
    replace(OUTLINE.steps[0], key="draft"),
    replace(OUTLINE.steps[0], key="check", kind="tool", requirements=None, runs_on_server=True),
    replace(OUTLINE.steps[1], key="review", input_bindings=MappingProxyType({})),
)


def _outline(*conditions: OutcomeCondition) -> WorkflowOutline:
    """Conditions on top-level steps, each read at its own step (module B's flattening)."""
    return WorkflowOutline(
        workflow=WORKFLOW,
        steps=(DRAFT, CHECKER, REVIEWER),
        outcomes=tuple(
            ResolvedOutcome(
                condition=condition,
                step=condition.step,
                part=condition.part or OutputPartName.CHOICE.value,
            )
            for condition in conditions
        )
        or None,
    )


def _change_set(head: str = "a" * 40) -> ChangeSetResult:
    return ChangeSetResult(output_kind="change_set", change_set_id=str(CHANGE_SET), head=head)


CHANGE_SET = ChangeSetId.generate()


def _drafted(log: LogBuilder, *, result: bool = True) -> None:
    turn = TurnId.generate()
    request = log.requested(turn, step_key="draft")
    output = log.step_output(turn, _change_set()) if result else None
    log.finished(turn, request, output_entry=output)


def _checked(log: LogBuilder, status: str, step_key: str = "check") -> int:
    """The check step's run; the entry of its report."""
    turn = TurnId.generate()
    request = log.appended(
        built_in_tool_request(turn, step_key=step_key, based_on_entry=len(log.entries)),
        by_system=True,
    )
    report: JsonValue = {"status": status}
    output = log.appended(
        StepOutputPayload(
            kind="step_output",
            turn_id=str(turn),
            part="report",
            output=ToolValueOutput(
                output_kind="value",
                value_kind=ValueKind.CHECK_REPORT,
                value=report,
                digest=jcs_digest(report),
            ),
        ),
        by_system=True,
    )
    finished = tool_turn_finished(turn, request).model_copy(update={"output_entries": (output,)})
    log.appended(finished, by_system=True)
    return output


def _reviewed(log: LogBuilder, decision: ReviewDecisionKind) -> int:
    request = log.change_set_review("review", _change_set())
    return log.curator_answered(request, decision, _change_set())


def _noticed(log: LogBuilder, event: ChangeSetEvent) -> int:
    return log.appended(
        OutcomeNoticePayload(
            kind="outcome_notice",
            change_set_id=str(CHANGE_SET),
            outcome=event,
            by=str(OTHER),
            reason="A fictional reason.",
            merged_head="a" * 40 if event is ChangeSetEvent.MERGE else None,
        ),
        by_system=True,
    )


def _view(log: LogBuilder, outline: WorkflowOutline) -> PathView:
    return fold_path(log.entries, outline, first_own_number=1)


def _outcome(log: LogBuilder, outline: WorkflowOutline) -> WorkflowOutcome:
    return workflow_outcome(outline.outcomes, _view(log, outline))


def test_a_run_whose_workflow_declares_nothing_shows_its_completion_never_success() -> None:
    outline = _outline()
    log = LogBuilder().started(workflow=True)
    _drafted(log)
    _checked(log, "pass")
    _reviewed(log, ReviewDecisionKind.MERGE)
    _noticed(log, ChangeSetEvent.MERGE)
    completed = log.completed()

    view = _view(log, outline)
    workflow = folded_status(view, folded_steps(view, outline, NO_PERSON_INPUTS), outline).workflow

    assert workflow is not None
    assert (workflow.completed, workflow.completed_entry) == (True, completed)
    assert workflow.outcome.state is OutcomeState.NOT_DECLARED
    assert workflow.outcome.conditions == ()


def test_a_completed_run_whose_check_failed_is_unsatisfied_with_ds_status_as_written() -> None:
    """X12: every step done, the Workflow completed, the final report `fail`."""
    outline = _outline(CHECK, MERGED)
    log = LogBuilder().started(workflow=True)
    _drafted(log)
    report = _checked(log, "fail")
    _reviewed(log, ReviewDecisionKind.MERGE)
    notice = _noticed(log, ChangeSetEvent.MERGE)
    log.completed()

    outcome = _outcome(log, outline)

    assert _view(log, outline).workflow_completed
    assert outcome.state is OutcomeState.UNSATISFIED
    check, merged = outcome.conditions
    assert (check.state, check.found, check.evidence_entry) == (
        ConditionState.UNSATISFIED,
        "fail",
        report,
    )
    assert (merged.state, merged.found, merged.evidence_entry) == (
        ConditionState.SATISFIED,
        "merge",
        notice,
    )


def test_every_condition_met_is_satisfied_and_a_check_that_could_not_run_decides_nothing() -> None:
    outline = _outline(CHECK, MERGED)
    passed = LogBuilder().started(workflow=True)
    _drafted(passed)
    _checked(passed, "pass")
    _reviewed(passed, ReviewDecisionKind.MERGE)
    _noticed(passed, ChangeSetEvent.MERGE)
    cannot_run = LogBuilder().started(workflow=True)
    _drafted(cannot_run)
    _checked(cannot_run, "cannot_run")

    assert _outcome(passed, outline).state is OutcomeState.SATISFIED
    check = _outcome(cannot_run, outline).conditions[0]
    assert (check.state, check.found) == (ConditionState.UNDETERMINED, "cannot_run")


def test_an_outcome_on_a_nested_export_reads_the_inner_step_and_shows_as_declared() -> None:
    """ADR-0043 D7, acceptance 14: Modelling mode's `check_passes` on its `annotation` use's
    `report` export reads the nested check step module B resolved it to."""
    nested = replace(CHECKER, key="annotation.develop.check")
    declared = CheckPasses(kind="check_passes", step="annotation", part="report")
    outline = WorkflowOutline(
        workflow=WORKFLOW,
        steps=(DRAFT, nested, REVIEWER),
        outcomes=(
            ResolvedOutcome(condition=declared, step="annotation.develop.check", part="report"),
        ),
    )
    log = LogBuilder().started(workflow=True)
    _drafted(log)
    report = _checked(log, "pass", step_key="annotation.develop.check")

    outcome = _outcome(log, outline)

    assert outcome.state is OutcomeState.SATISFIED
    (condition,) = outcome.conditions
    assert (condition.condition, condition.found, condition.evidence_entry) == (
        declared,
        "pass",
        report,
    )


def test_a_rerun_check_lends_its_earlier_report_to_nothing() -> None:
    outline = _outline(CHECK)
    log = LogBuilder().started(workflow=True)
    _drafted(log)
    _checked(log, "pass")
    assert _outcome(log, outline).state is OutcomeState.SATISFIED

    _drafted(log)  # the draft runs again: the check is reopened and runs again
    assert _outcome(log, outline).state is OutcomeState.UNDETERMINED
    report = _checked(log, "fail")

    check = _outcome(log, outline).conditions[0]
    assert (check.state, check.evidence_entry) == (ConditionState.UNSATISFIED, report)


def test_a_step_done_again_without_the_part_attaches_no_earlier_change_set() -> None:
    """The draft's first attempt proposed the change set, which was merged; its second
    attempt proposed nothing, so the merge is not this attempt's evidence."""
    outline = _outline(ChangeSetMerged(kind="change_set_merged", step="draft", part="result"))
    log = LogBuilder().started(workflow=True)
    _drafted(log)
    _noticed(log, ChangeSetEvent.MERGE)
    assert _outcome(log, outline).state is OutcomeState.SATISFIED

    _drafted(log, result=False)

    assert _view(log, outline).outputs[("draft", OutputPartName.RESULT)] is not None
    assert _outcome(log, outline).conditions[0].state is ConditionState.UNDETERMINED


def test_a_merge_counts_whether_bs_notice_lands_before_or_after_the_review_answer() -> None:
    outline = _outline(MERGED)
    after = LogBuilder().started(workflow=True)
    _drafted(after)
    _checked(after, "pass")
    _reviewed(after, ReviewDecisionKind.MERGE)
    _noticed(after, ChangeSetEvent.MERGE)
    before = LogBuilder().started(workflow=True)
    _drafted(before)
    _checked(before, "pass")
    request = before.change_set_review("review", _change_set())
    notice = _noticed(before, ChangeSetEvent.MERGE)
    before.curator_answered(request, ReviewDecisionKind.MERGE, _change_set())

    assert _outcome(after, outline).state is OutcomeState.SATISFIED
    merged = _outcome(before, outline).conditions[0]
    assert (merged.state, merged.evidence_entry) == (ConditionState.SATISFIED, notice)


def test_a_scrapped_change_set_is_unsatisfied_and_a_send_back_waits_for_the_next_review() -> None:
    outline = _outline(MERGED)
    scrapped = LogBuilder().started(workflow=True)
    _drafted(scrapped)
    _checked(scrapped, "pass")
    _reviewed(scrapped, ReviewDecisionKind.SCRAP)
    _noticed(scrapped, ChangeSetEvent.SCRAP)
    sent_back = LogBuilder().started(workflow=True)
    _drafted(sent_back)
    _checked(sent_back, "pass")
    request = sent_back.change_set_review("review", _change_set())
    sent_back.curator_answered(
        request, ReviewDecisionKind.REQUEST_CHANGES, _change_set(), send_back_to="draft"
    )
    _noticed(sent_back, ChangeSetEvent.SEND_BACK)

    merged = _outcome(scrapped, outline).conditions[0]
    assert (merged.state, merged.found) == (ConditionState.UNSATISFIED, "scrap")
    assert _outcome(sent_back, outline).state is OutcomeState.UNDETERMINED


def test_a_choice_is_met_by_the_option_it_names_and_missed_by_another() -> None:
    outline = _outline(ChoiceMade(kind="choice_made", step="review", choice="accept"))

    def answered(choice: str) -> WorkflowOutcome:
        log = LogBuilder().started(workflow=True)
        _drafted(log)
        _checked(log, "pass")
        request = log.human_step("review")
        log.appended(
            HumanInputPayload(
                kind="human_input",
                answers_entry=request,
                comment=None,
                choice=choice,
                result=None,
            )
        )
        return _outcome(log, outline)

    accepted, rejected = answered("accept"), answered("reject")

    assert (accepted.state, accepted.conditions[0].found) == (OutcomeState.SATISFIED, "accept")
    assert (rejected.state, rejected.conditions[0].found) == (OutcomeState.UNSATISFIED, "reject")


def test_a_switch_leaves_the_left_runs_evidence_behind() -> None:
    outline = _outline(CHECK)
    log = LogBuilder().started(workflow=True)
    _drafted(log)
    _checked(log, "pass")
    log.appended(
        WorkflowEventPayload(
            kind="workflow_event",
            event=WorkflowEventKind.STARTED,
            step_key=None,
            workflow=str(WORKFLOW),
            from_workflow=str(WORKFLOW),
            after_step="check",
            carried=(),
            supersedes=None,
        )
    )

    assert _outcome(log, outline).state is OutcomeState.UNDETERMINED


def _shown(log: LogBuilder, outline: WorkflowOutline) -> dict[str, StepDisplayState]:
    view = _view(log, outline)
    steps = folded_steps(view, outline, NO_PERSON_INPUTS)
    folded = folded_status(view, steps, outline)
    return {
        step.step_key: step_display_state(step, folded, open_turn_state=None, waits=())
        for step in steps
    }


def test_a_step_that_ran_and_whose_checks_failed_says_so_and_the_run_goes_on() -> None:
    """T-10: the step list names a failed check, where "Done" hid it. Its progress stays done, so
    the review after it is due as ever; a check that passed or could not run did not fail."""
    outline = _outline()
    for status, shown in (
        ("fail", StepDisplayState.CHECKS_FAILED),
        ("pass", StepDisplayState.DONE),
        ("cannot_run", StepDisplayState.DONE),
    ):
        log = LogBuilder().started(workflow=True)
        _drafted(log)
        _checked(log, status)
        assert _shown(log, outline) == {
            "draft": StepDisplayState.DONE,
            "check": shown,
            "review": StepDisplayState.READY,
        }
        assert _view(log, outline).step_progress["check"].state is StepProgressState.DONE


def test_a_check_step_run_again_shows_its_latest_run_never_an_earlier_failure() -> None:
    """T-10 with W-22's rule that a step shows its current attempt's own evidence."""
    log = LogBuilder().started(workflow=True)
    _drafted(log)
    _checked(log, "fail")
    _checked(log, "pass")
    assert _shown(log, _outline())["check"] is StepDisplayState.DONE


def test_a_closed_group_names_a_failed_check_inside_it_once_its_steps_settled() -> None:
    """T-10 with P-14: a group folded shut hides its steps' chips, so it says it for them; what
    still runs or waits in it comes first, and the step with failed checks counts as settled."""
    failed, done = StepDisplayState.CHECKS_FAILED, StepDisplayState.DONE
    assert group_display_state([done, failed, done]) is failed
    assert group_display_state([failed, StepDisplayState.INPUT]) is StepDisplayState.INPUT
    assert failed in SETTLED_SHOWN
