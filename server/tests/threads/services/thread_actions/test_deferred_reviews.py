"""Spec: the draft record "A step can be skipped only when no later step needs what it
delivers", D3 (built provisionally, awaiting acceptance), and the bulk-acceptance gap of
15 Nov: a result whose own reviews were all skipped or deferred ("review at the end") is
reviewed at its acceptance step, so it can be decided; one whose review has not settled is
refused, and the reviewed result is accepted after that review. A review of a review counts
too. One rule for a single result and a vita's part. The acceptance step itself is never
deferred, requested or not. Pure: a fake runner over a folded fictional path."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.process import NOTHING_NEEDED, OutputPartName
from dmw.data import AgentGeneration
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.path_types import WorkflowOutline
from dmw.threads.domain.path_view import fold_path
from dmw.threads.services.thread_actions.result_acceptances import ResultAcceptances
from dmw.threads.services.thread_log.guards import require_deferrable
from tests.data.knowledge.fictional_facts import agent_facts
from tests.threads.log_builder import OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.data import ExtractionRecord
    from dmw.threads.ports import ResultDecisions
    from dmw.threads.services.dependencies import ServiceContext

REVIEWED: Final = WorkflowOutline(
    workflow=OUTLINE.workflow,
    steps=tuple(
        replace(step, reviews=("annotate", OutputPartName.RESULT.value))
        if step.key == "review"
        else step
        for step in OUTLINE.steps
    ),
)

CHAINED: Final = WorkflowOutline(
    workflow=OUTLINE.workflow,
    steps=(
        *REVIEWED.steps[:2],
        replace(REVIEWED.steps[2], kind="human", reviews=("review", OutputPartName.RESULT.value)),
    ),
)
"""`annotate`, its `review`, and `propose` made a review of that review."""

ACCEPTING: Final = WorkflowOutline(
    workflow=OUTLINE.workflow,
    steps=tuple(
        replace(step, decides_results=True) if step.key == "review" else step
        for step in OUTLINE.steps
    ),
)


class _Runner:
    """The one read `require_reviewed` makes: the result's Thread, folded."""

    def __init__(self, log: LogBuilder, outline: WorkflowOutline) -> None:
        self._log = log
        self._outline = outline

    async def load(self, thread_id: object) -> object:
        del thread_id
        view = fold_path(self._log.entries, self._outline, first_own_number=self._log.first)
        return SimpleNamespace(outline=self._outline, view=view)


def _acceptances(log: LogBuilder, outline: WorkflowOutline = REVIEWED) -> ResultAcceptances:
    context = cast("ServiceContext", SimpleNamespace(runner=_Runner(log, outline)))
    return ResultAcceptances(context, cast("ResultDecisions", None), None)


def _result_of(step_key: str) -> ExtractionRecord:
    """An agent output of `step_key`; only its facts are read."""
    facts = agent_facts()
    generation = facts.generation
    assert isinstance(generation, AgentGeneration)
    facts = facts.model_copy(
        update={"generation": generation.model_copy(update={"step_key": step_key})}
    )
    return cast("ExtractionRecord", SimpleNamespace(facts=facts))


@pytest.mark.asyncio
async def test_a_result_whose_review_was_deferred_is_reviewed_where_it_is_accepted() -> None:
    log = LogBuilder().started(workflow=True)
    log.skipped("annotate")  # a fictional path to the review; its own outputs don't matter
    log.skipped("review")
    await _acceptances(log).require_reviewed(_result_of("annotate"))


@pytest.mark.asyncio
async def test_a_result_whose_review_has_not_settled_waits_for_it() -> None:
    log = LogBuilder().started(workflow=True)
    with pytest.raises(DmwError) as refused:
        await _acceptances(log).require_reviewed(_result_of("annotate"))
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


@pytest.mark.asyncio
async def test_a_result_whose_review_of_its_review_has_not_settled_waits_for_it() -> None:
    """The first review deferred, the second still due: the result is not accepted raw."""
    log = LogBuilder().started(workflow=True)
    log.skipped("annotate")
    log.skipped("review")
    with pytest.raises(DmwError) as refused:
        await _acceptances(log, CHAINED).require_reviewed(_result_of("annotate"))
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION

    log.skipped("propose")
    await _acceptances(log, CHAINED).require_reviewed(_result_of("annotate"))


@pytest.mark.asyncio
async def test_a_result_no_review_step_reviews_is_accepted_as_it_is() -> None:
    log = LogBuilder().started(workflow=True)
    await _acceptances(log).require_reviewed(_result_of("propose"))


def test_an_acceptance_step_is_never_deferred_even_before_it_is_requested() -> None:
    """A batch's review at the end defers the other human steps; the step that accepts the
    knowledge data waits for its curators, though nothing has asked them yet."""
    log = LogBuilder().started(workflow=True)
    log.skipped("annotate")
    view = fold_path(log.entries, ACCEPTING, first_own_number=log.first)
    assert view.open_human_step is None

    with pytest.raises(DmwError) as refused:
        require_deferrable(view, ACCEPTING, "review", NOTHING_NEEDED)
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    require_deferrable(view, OUTLINE, "review", NOTHING_NEEDED)
