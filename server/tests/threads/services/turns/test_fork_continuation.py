"""Spec: threads.md, As built: fork continuation and reruns (D6, engine audit E-02). A fork
onto another Workflow version keeps the progress of the unchanged steps before the first
changed one and reruns from there; an explicit step is checked; the kept steps let the
fork's own run complete. Pure, over synthetic logs and outlines; fictional IDs."""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import FORK_POINT_STEP, OutputPartName
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ItemId, ThreadId, TurnId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.domain.entries import RetainedStep
from dmw.threads.domain.fork_continuation import ForkContinuation, plan_continuation
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import NO_PERSON_INPUTS, StepProgress, WorkflowOutline
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import COMPLETE_WORKFLOW, NoDecision, decide
from tests.threads.log_builder import BINDINGS, OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.settings import ThreadBindings

_BLOB: Final = "4c29f623ecb80f5d9411ee19bfc48f9f839c9e9c"
DONE: Final = StepProgressState.DONE
DUE: Final = StepProgressState.DUE
NOT_DUE: Final = StepProgressState.NOT_DUE
SKIPPED: Final = StepProgressState.SKIPPED


def _version() -> VersionRef:
    return VersionRef(item_id=ItemId.generate(), version=GitObjectId(_BLOB))


def _content_version() -> CollectionVersionRef:
    return CollectionVersionRef(collection_id=CollectionId.generate(), commit=GitObjectId(_BLOB))


def _new_version(base: WorkflowOutline = OUTLINE, *changed: str) -> WorkflowOutline:
    """Another version of `base`'s Workflow whose steps `changed` have new step versions."""
    return WorkflowOutline(
        workflow=_version(),
        steps=tuple(
            replace(step, step=_version()) if step.key in changed else step for step in base.steps
        ),
    )


def _done_through_review() -> LogBuilder:
    """`annotate` done and `review` answered; `propose` is due."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    log.answered(log.human_step("review"))
    return log


def _point(log: LogBuilder, outline: WorkflowOutline = OUTLINE) -> PathView:
    return fold_path(log.entries, outline, first_own_number=1)


def _fork(
    parent: LogBuilder,
    outline: WorkflowOutline,
    continuation: ForkContinuation | None,
    bindings: ThreadBindings = BINDINGS,
) -> LogBuilder:
    fork = LogBuilder(thread_id=ThreadId.generate(), first=parent.first + len(parent.entries))
    fork.forked(
        f"{parent.thread_id}#{fork.first - 1}",
        workflow=outline.workflow,
        bindings=bindings,
        retained=continuation.retained if continuation is not None else None,
        continue_with=continuation.continue_with if continuation is not None else None,
    )
    return fork


def _view(parent: LogBuilder, fork: LogBuilder, outline: WorkflowOutline) -> PathView:
    return fold_path([*parent.entries, *fork.entries], outline, first_own_number=fork.first)


def _states(view: PathView) -> dict[str, StepProgressState]:
    return {key: progress.state for key, progress in view.step_progress.items()}


def test_a_new_workflow_version_keeps_the_unchanged_steps_and_reruns_the_changed_one() -> None:
    parent = _done_through_review()
    changed = _new_version(OUTLINE, "review")

    continuation = plan_continuation(_point(parent), OUTLINE, changed, BINDINGS, None)

    assert continuation == ForkContinuation(
        retained=(RetainedStep(step_key="annotate", state=DONE),), continue_with="review"
    )
    view = _view(parent, _fork(parent, changed, continuation), changed)
    assert _states(view) == {"annotate": DONE, "review": DUE, "propose": NOT_DUE}
    assert not view.step_progress["review"].automatic_eligible, "nothing runs at a fork"
    assert view.outputs[("annotate", OutputPartName.ANSWER)].entry < view.first_own_number


def test_a_fork_keeps_the_attempts_of_its_kept_steps_only() -> None:
    """WD-4 (Sol design review finding 1): the changed step reruns on the branch, so the
    parent's run of it is no attempt of the branch's; the kept step keeps its evidence."""
    parent = _done_through_review()
    changed = _new_version(OUTLINE, "review")
    continuation = plan_continuation(_point(parent), OUTLINE, changed, BINDINGS, None)

    view = _view(parent, _fork(parent, changed, continuation), changed)

    made = view.attempts_outputs()
    assert "review" not in made
    assert set(made["annotate"]) == {OutputPartName.ANSWER}


def test_steps_after_the_first_changed_one_rerun_even_if_unchanged() -> None:
    parent = _done_through_review()
    changed = _new_version(OUTLINE, "annotate")

    continuation = plan_continuation(_point(parent), OUTLINE, changed, BINDINGS, None)

    assert continuation == ForkContinuation(retained=(), continue_with="annotate")


def test_a_kept_prefix_lets_the_forks_own_run_complete() -> None:
    """E-02: the suffix run finishes and the Workflow completes, with the prefix kept."""
    parent = _done_through_review()
    changed = _new_version(OUTLINE, "review")
    fork = _fork(
        parent, changed, plan_continuation(_point(parent), OUTLINE, changed, BINDINGS, None)
    )
    fork.attached()
    fork.answered(fork.human_step("review"))
    turn = TurnId.generate()
    fork.finished(turn, fork.requested(turn, step_key="propose"))

    view = _view(parent, fork, changed)

    assert set(_states(view).values()) == {DONE}
    assert not view.workflow_completed, "the parent's run is not the fork's"
    assert decide(view, changed, NO_PERSON_INPUTS, serves_participants=False) == COMPLETE_WORKFLOW


def test_an_explicit_step_keeps_every_step_before_it_and_the_suffix_completes() -> None:
    parent = _done_through_review()
    changed = _new_version(OUTLINE, "review")

    continuation = plan_continuation(_point(parent), OUTLINE, changed, BINDINGS, "propose")

    assert continuation is not None
    assert [step.step_key for step in continuation.retained] == ["annotate", "review"]
    fork = _fork(parent, changed, continuation)
    turn = TurnId.generate()
    fork.finished(turn, fork.requested(turn, step_key="propose"))
    assert (
        decide(_view(parent, fork, changed), changed, NO_PERSON_INPUTS, serves_participants=False)
        == COMPLETE_WORKFLOW
    )


@pytest.mark.parametrize(
    ("requested", "rule"),
    [
        ("nowhere", "is not a step of the fork's Workflow"),
        ("propose", "neither done nor skipped at the fork point: review"),
    ],
)
def test_an_explicit_step_that_cannot_be_continued_with_is_refused(
    requested: str, rule: str
) -> None:
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    log.human_step("review")  # still waiting

    with pytest.raises(DmwError) as refused:
        plan_continuation(_point(log), OUTLINE, _new_version(), BINDINGS, requested)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert rule in str(refused.value.details["rule"])


def test_the_same_workflow_and_material_keep_the_progress_as_it_is() -> None:
    parent = _done_through_review()
    assert plan_continuation(_point(parent), OUTLINE, OUTLINE, BINDINGS, None) is None
    newer_model = BINDINGS.model_copy(update={"content_version": str(_content_version())})
    assert plan_continuation(_point(parent), OUTLINE, OUTLINE, newer_model, None) is None
    again = plan_continuation(_point(parent), OUTLINE, OUTLINE, BINDINGS, "review")
    assert again == ForkContinuation(
        retained=(RetainedStep(step_key="annotate", state=DONE),), continue_with="review"
    )


def test_other_material_keeps_no_step_by_default() -> None:
    """D6: a fork onto another corpus version or subject runs every step on it."""
    parent = _done_through_review()
    corpus = CollectionVersionRef(collection_id=CollectionId.generate(), commit=GitObjectId(_BLOB))
    other = BINDINGS.model_copy(update={"corpus_version": str(corpus)})

    for outline in (OUTLINE, _new_version()):
        continuation = plan_continuation(_point(parent), OUTLINE, outline, other, None)
        assert continuation == ForkContinuation(retained=(), continue_with="annotate")


def test_a_step_that_reads_the_fork_point_is_not_kept() -> None:
    at_fork_point = WorkflowOutline(
        workflow=OUTLINE.workflow,
        steps=tuple(
            replace(
                step,
                input_bindings=MappingProxyType(
                    {"annotations": (FORK_POINT_STEP, OutputPartName.RESULT)}
                ),
            )
            if step.key == "review"
            else step
            for step in OUTLINE.steps
        ),
    )
    parent = _done_through_review()
    newer = _new_version(at_fork_point)

    continuation = plan_continuation(
        _point(parent, at_fork_point), at_fork_point, newer, BINDINGS, None
    )

    assert continuation is not None
    assert continuation.continue_with == "review"


def test_done_and_skipped_agent_human_and_tool_steps_are_kept_as_they_were() -> None:
    convert = replace(OUTLINE.steps[2], key="convert", kind="tool", step=_version())
    four = WorkflowOutline(
        workflow=OUTLINE.workflow, steps=(*OUTLINE.steps[:2], convert, OUTLINE.steps[2])
    )
    progress = {"annotate": DONE, "review": SKIPPED, "convert": DONE}
    point = replace(
        _point(LogBuilder().started(workflow=True), four),
        step_progress=MappingProxyType(
            {
                key: StepProgress(
                    state=progress.get(key, StepProgressState.FAILED), automatic_eligible=False
                )
                for key in ("annotate", "review", "convert", "propose")
            }
        ),
    )
    newer = _new_version(four, "propose")

    continuation = plan_continuation(point, four, newer, BINDINGS, None)

    assert continuation == ForkContinuation(
        retained=(
            RetainedStep(step_key="annotate", state=DONE),
            RetainedStep(step_key="review", state=SKIPPED),
            RetainedStep(step_key="convert", state=DONE),
        ),
        continue_with="propose",
    )


def test_every_step_kept_completes_without_running_anything() -> None:
    parent = _done_through_review()
    turn = TurnId.generate()
    parent.finished(turn, parent.requested(turn, step_key="propose"))
    parent.completed()
    newer = _new_version()

    continuation = plan_continuation(_point(parent), OUTLINE, newer, BINDINGS, None)

    assert continuation is not None
    assert continuation.continue_with is None
    view = _view(parent, _fork(parent, newer, continuation), newer)
    assert not view.workflow_completed, "the ancestor's completed event stays the ancestor's"
    assert decide(view, newer, NO_PERSON_INPUTS, serves_participants=False) == COMPLETE_WORKFLOW


def test_a_fork_recorded_before_continuations_folds_as_before() -> None:
    parent = _done_through_review()
    newer = _new_version(OUTLINE, "review")

    view = _view(parent, _fork(parent, newer, None), newer)

    assert _states(view) == {"annotate": NOT_DUE, "review": DUE, "propose": NOT_DUE}
    assert isinstance(decide(view, newer, NO_PERSON_INPUTS, serves_participants=False), NoDecision)


def _fork_of_fork(*, renamed: bool) -> tuple[list[ThreadEntry], WorkflowOutline, int]:
    """RF-01 (review reproduction): a fork onto W1 of a Thread on W0, forked again onto W2.
    Each fork's continuation is planned as the service plans it. With `renamed`, W2 names
    its first step differently."""
    parent = _done_through_review()
    first = _new_version(OUTLINE, "review")
    fork = _fork(parent, first, plan_continuation(_point(parent), OUTLINE, first, BINDINGS, None))
    at_first_fork = _view(parent, fork, first)
    second = (
        WorkflowOutline(
            workflow=_version(),
            steps=(replace(first.steps[0], key="renamed"), *first.steps[1:]),
        )
        if renamed
        else _new_version(first, "propose")
    )
    again = _fork(
        fork,
        second,
        plan_continuation(at_first_fork, first, second, BINDINGS, None),
    )
    return [*parent.entries, *fork.entries, *again.entries], second, again.first


@pytest.mark.parametrize("renamed", [False, True], ids=["same keys", "renamed key"])
def test_a_fork_of_a_fork_onto_another_workflow_version_folds(*, renamed: bool) -> None:
    """RF-01: an ancestor's continuation belongs to its own Workflow; the fold applies only
    the one recorded for the Workflow it tracks, and reads no ancestor's outline."""
    path, outline, first_own = _fork_of_fork(renamed=renamed)

    view = fold_path(path, outline, first_own_number=first_own)

    expected = (
        {"renamed": DUE, "review": NOT_DUE, "propose": NOT_DUE}
        if renamed
        else {"annotate": DONE, "review": DUE, "propose": NOT_DUE}
    )
    assert _states(view) == expected
    assert not view.workflow_completed
