"""Spec: I-216 (ADR-0045, D3, D6). An example's evidence: its quote is found in its passage,
its output would be accepted, and one of its questions finds its expected answers over that
output, which the data model alone does not give. A failing, unasked or incomplete question
withholds it. Fictional terms only."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

import pytest

from dmw.content.services.change_sets.instance_data import CheckedInstanceData
from dmw.content.services.change_sets.readiness_cases import (
    ReadinessCase,
    ReadinessCaseKind,
    rehearsal_case,
)
from dmw.kernel.checks import (
    CheckKind,
    CheckReport,
    CheckStatus,
    CompetencyQuestionCheck,
    ExactSolutions,
)
from tests.content.services.test_data_model_readiness import (
    ADMITTED,
    AMOUNT,
    NO_UNSOURCED,
    POSITIVE,
    _question,
    _result,
    _verdict,
)

QUOTE_FOUND: Final = ReadinessCase(
    ReadinessCaseKind.EVIDENCE_REHEARSAL,
    POSITIVE.check_id,
    POSITIVE.title,
    CheckStatus.PASSED,
    "Its quote is found in its passage.",
)


def _answers(*questions: tuple[CompetencyQuestionCheck, CheckStatus]) -> CheckReport:
    """A report holding the reasoning's result and these questions' results."""
    assert ADMITTED.report is not None
    results = tuple(
        _result(question.check_id, status, CheckKind.COMPETENCY_QUESTION)
        for question, status in questions
    )
    return replace(ADMITTED.report, results=(*ADMITTED.report.results, *results))


def _admitted_with(*questions: tuple[CompetencyQuestionCheck, CheckStatus]) -> CheckedInstanceData:
    """An admission whose report also holds the example's questions, asked over its output."""
    return CheckedInstanceData(statements=(), problems=(), report=_answers(*questions))


MODEL_ALONE_MISSES: Final = _answers((AMOUNT, CheckStatus.FAILED))
"""The data model without the example's triples does not give the amount."""


def test_a_known_fact_recovered_over_the_admitted_output_is_the_rehearsal_witness() -> None:
    """D2, D3: the quote is found and a question recovers its declared rows over what was
    admitted, which the data model alone does not give; with every other case passing, it is
    ready."""
    rehearsal = rehearsal_case(
        QUOTE_FOUND, _admitted_with((AMOUNT, CheckStatus.PASSED)), MODEL_ALONE_MISSES, (AMOUNT,)
    )

    assert rehearsal.status is CheckStatus.PASSED
    assert rehearsal.witness
    assert _verdict(rehearsal=rehearsal)[0] is CheckStatus.PASSED


def test_a_question_the_data_model_alone_answers_is_no_witness() -> None:
    """Rows the data model gives without the example show nothing about what was admitted.
    The summary names no question, whose title starts with its ID (P-F); the finding names
    it, and the screen shows a finding without a leading ID (cut 2, Sol round 2)."""
    titled = replace(AMOUNT, title="CQ-8: Which fictional amount does the report state?")
    rehearsal = rehearsal_case(
        QUOTE_FOUND,
        _admitted_with((titled, CheckStatus.PASSED)),
        _answers((titled, CheckStatus.PASSED)),
        (titled,),
    )

    assert rehearsal.status is CheckStatus.PASSED
    assert not rehearsal.witness
    assert "the data model alone already answers the questions listed" in rehearsal.summary
    assert "CQ-8" not in rehearsal.summary
    assert rehearsal.findings == (titled.title,)


def test_an_expected_row_with_an_unbound_value_is_no_witness() -> None:
    """An OPTIONAL query expecting nothing bound recovers no known fact."""
    unbound = _question("unbound@1", ExactSolutions(("amount",), ((None,),)), POSITIVE.check_id)
    rehearsal = rehearsal_case(
        QUOTE_FOUND,
        _admitted_with((unbound, CheckStatus.PASSED)),
        _answers((unbound, CheckStatus.FAILED)),
        (unbound,),
    )

    assert not rehearsal.witness


def test_wrong_evidence_fails_readiness() -> None:
    refused = replace(
        QUOTE_FOUND, status=CheckStatus.FAILED, summary="Evidence: the quote is not in the passage."
    )

    rehearsal = rehearsal_case(
        refused, _admitted_with((AMOUNT, CheckStatus.PASSED)), MODEL_ALONE_MISSES, (AMOUNT,)
    )

    assert rehearsal.status is CheckStatus.FAILED
    assert not rehearsal.witness
    assert _verdict(rehearsal=rehearsal)[0] is CheckStatus.FAILED


def test_a_question_failing_over_the_admitted_output_fails_the_rehearsal() -> None:
    rehearsal = rehearsal_case(
        QUOTE_FOUND, _admitted_with((AMOUNT, CheckStatus.FAILED)), MODEL_ALONE_MISSES, (AMOUNT,)
    )

    assert rehearsal.status is CheckStatus.FAILED
    assert any(AMOUNT.title in finding for finding in rehearsal.findings)


def test_a_zero_answer_question_over_the_admitted_output_passes_but_witnesses_nothing() -> None:
    """D6: a deliberate zero-answer question still passes; it shows no known fact."""
    rehearsal = rehearsal_case(
        QUOTE_FOUND,
        _admitted_with((NO_UNSOURCED, CheckStatus.PASSED)),
        _answers((NO_UNSOURCED, CheckStatus.PASSED)),
        (NO_UNSOURCED,),
    )

    assert rehearsal.status is CheckStatus.PASSED
    assert not rehearsal.witness
    assert _verdict(rehearsal=rehearsal)[0] is CheckStatus.NOT_CHECKED


def test_a_question_the_admission_did_not_ask_cannot_run() -> None:
    rehearsal = rehearsal_case(QUOTE_FOUND, ADMITTED, MODEL_ALONE_MISSES, (AMOUNT,))

    assert rehearsal.status is CheckStatus.CANNOT_RUN


@pytest.mark.parametrize(
    "control",
    [
        pytest.param(_answers((AMOUNT, CheckStatus.CANNOT_RUN)), id="the control could not run"),
        pytest.param(_answers(), id="the control gave no result"),
    ],
)
def test_a_control_that_did_not_complete_proves_no_witness_and_is_read_again(
    control: CheckReport,
) -> None:
    """Only a completed control that gives other rows shows the answer comes from what was
    admitted; anything less cannot run, so the verdict is read again (S1, review round 2)."""
    rehearsal = rehearsal_case(
        QUOTE_FOUND, _admitted_with((AMOUNT, CheckStatus.PASSED)), control, (AMOUNT,)
    )

    assert rehearsal.status is CheckStatus.CANNOT_RUN
    assert not rehearsal.witness
