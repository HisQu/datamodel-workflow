"""The OWL 2 DL checks' answers (`classification.py`; ADR-0049 decision 7): what the engine did
not decide is never a pass, what it lists is reported, and each result says the ontology it
holds for. The embedded engine has no OWL 2 DL reasoner and answers nothing in its place."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.data.checks.classification import dl_results
from dmw.data.checks.dataset.embedded.engine import EmbeddedEngine, EmbeddedRun
from dmw.data.checks.dataset.ports import DlClassification
from dmw.kernel.checks import (
    CannotRunReason,
    CheckRequest,
    CheckStatus,
    ClassifiedOntology,
    RdfGraphSource,
    ReasoningProfile,
)
from dmw.kernel.config import ShaclEngineName

LIMITS: Final = CheckLimits(
    maximum_input_triples=200,
    maximum_inferred_triples=10_000,
    maximum_run_seconds=60,
    maximum_query_solutions=100,
    maximum_findings_per_check=10,
    maximum_checks_per_run=100,
)
CAT_DOG: Final = "https://fictional.example/model#CatDog"


def _answer(
    *, consistent: bool | None, unsatisfiable: tuple[str, ...] = (), complete: bool = True
) -> DlClassification:
    return DlClassification(
        consistent=consistent,
        unsatisfiable=unsatisfiable,
        complete=complete,
        incomplete=() if complete else ("dl: the time budget ran out",),
        left_out=("an irregular role hierarchy",),
        procedure="tableau",
    )


def test_a_decided_consistent_ontology_passes_for_the_ontology_as_read() -> None:
    consistency, classes = dl_results(_answer(consistent=True), ("model", "held"), LIMITS)
    assert (consistency.status, classes.status) == (CheckStatus.PASSED, CheckStatus.PASSED)
    scope = ClassifiedOntology(sources=("model", "held"), left_out=("an irregular role hierarchy",))
    assert consistency.classified == classes.classified == scope
    assert "for the ontology as read" in consistency.summary


def test_undecided_is_never_a_pass_and_carries_the_engines_reason() -> None:
    consistency, classes = dl_results(_answer(consistent=None, complete=False), ("model",), LIMITS)
    for result in (consistency, classes):
        assert (result.status, result.cannot_run_reason) == (
            CheckStatus.CANNOT_RUN,
            CannotRunReason.UNDECIDED,
        )
        assert "the time budget ran out" in result.summary


def test_an_unsatisfiable_class_listed_by_an_incomplete_answer_still_fails() -> None:
    _, classes = dl_results(
        _answer(consistent=None, unsatisfiable=(CAT_DOG,), complete=False), ("model",), LIMITS
    )
    assert classes.status is CheckStatus.FAILED
    assert [finding.focus for finding in classes.findings] == [f"<{CAT_DOG}>"]
    assert "There may be more: dl: the time budget ran out." in classes.summary


@pytest.mark.parametrize(
    ("consistent", "complete"),
    [(True, False), (None, True)],
    ids=["class list incomplete", "consistency undecided"],
)
def test_no_class_listed_is_a_pass_only_when_everything_was_decided(
    *, consistent: bool | None, complete: bool
) -> None:
    _, classes = dl_results(_answer(consistent=consistent, complete=complete), ("model",), LIMITS)
    assert (classes.status, classes.cannot_run_reason) == (
        CheckStatus.CANNOT_RUN,
        CannotRunReason.UNDECIDED,
    )


def test_an_inconsistent_ontology_fails_and_lists_no_class() -> None:
    consistency, classes = dl_results(_answer(consistent=False), ("model",), LIMITS)
    assert consistency.status is CheckStatus.FAILED
    assert (classes.status, classes.cannot_run_reason) == (
        CheckStatus.CANNOT_RUN,
        CannotRunReason.INVALID_INPUT,
    )


async def _classify(turtle: bytes) -> list[tuple[CheckStatus, CannotRunReason | None]]:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ShaclEngineName.PYSHACL_RDFLIB,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        report = await engine.classify(
            CheckRequest(
                model=(RdfGraphSource(name="model", turtle=turtle),),
                data=(),
                shapes_checks=(),
                competency_question_checks=(),
                run_consistency_checks=True,
            )
        )
    finally:
        await engine.stop()
    return [(result.status, result.cannot_run_reason) for result in report.results]


@pytest.mark.asyncio
async def test_the_embedded_engine_answers_dl_with_profile_unavailable_only() -> None:
    """Before reading the input: even a source that does not parse gets that answer."""
    assert (
        await _classify(b"not turtle")
        == [(CheckStatus.CANNOT_RUN, CannotRunReason.PROFILE_UNAVAILABLE)] * 2
    )


@pytest.mark.asyncio
async def test_an_engine_failure_in_the_dl_checks_is_engine_failed_never_an_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fails(*_: object) -> DlClassification:
        message = "an unknown library error"
        raise RuntimeError(message)

    every_profile = frozenset(ReasoningProfile)
    monkeypatch.setattr(EmbeddedEngine, "profiles", property(lambda _: every_profile))
    monkeypatch.setattr(EmbeddedRun, "classify", fails)
    assert (
        await _classify(b"<urn:a> <urn:b> <urn:c> .")
        == [(CheckStatus.CANNOT_RUN, CannotRunReason.ENGINE_FAILED)] * 2
    )
