"""Spec: R8 (workflow design proposal 0.8): the checks' reasoning profile is an input. Today
the engine reasons in OWL 2 RL only. A run that asks for another profile runs nothing: every
check is `cannot_run`, never a pass on a weaker closure, and the acceptance gate reads it as
`cannot_run`. The embedded engine cannot be configured to claim a profile it does not reason
in. Fictional ontologies only."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.kernel.checks import (
    CannotRunReason,
    CheckRequest,
    CheckStatus,
    InferenceMode,
    RdfGraphSource,
    ReasoningProfile,
    ShapesCheck,
    acceptance_gate,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.data.shacl_engines import ENGINE_UNDER_TEST
from tests.fictional_ontologies import CORE_TURTLE, EXAMPLES_TURTLE, PERSON_NAME_SHAPES_TURTLE

LIMITS: Final = CheckLimits(
    maximum_input_triples=1_000,
    maximum_inferred_triples=10_000,
    maximum_run_seconds=60,
    maximum_query_solutions=100,
    maximum_findings_per_check=10,
    maximum_checks_per_run=1_000,
)


def _request(profile: ReasoningProfile | None) -> CheckRequest:
    return CheckRequest(
        model=(RdfGraphSource(name="core", turtle=CORE_TURTLE.encode()),),
        data=(RdfGraphSource(name="examples", turtle=EXAMPLES_TURTLE.encode()),),
        shapes_checks=(
            ShapesCheck(
                check_id="names",
                shapes=RdfGraphSource(name="names", turtle=PERSON_NAME_SHAPES_TURTLE.encode()),
                inference=InferenceMode.OWL_2_RL,
            ),
        ),
        competency_question_checks=(),
        run_consistency_checks=True,
        reasoning_profile=profile,
    )


async def _run(profile: ReasoningProfile | None) -> list[tuple[str, CheckStatus, str | None]]:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        report = await engine.run_checks(_request(profile))
    finally:
        await engine.stop()
    assert acceptance_gate(report).status is (
        CheckStatus.CANNOT_RUN if profile is ReasoningProfile.OWL_2_DL else CheckStatus.FAILED
    ), "the examples' Gerold has no name, so OWL 2 RL fails the shapes; DL cannot run"
    return [
        (
            result.check_id,
            result.status,
            None if result.cannot_run_reason is None else result.cannot_run_reason.value,
        )
        for result in report.results
    ]


@pytest.mark.asyncio
async def test_a_profile_the_engine_does_not_reason_in_runs_no_check() -> None:
    results = await _run(ReasoningProfile.OWL_2_DL)

    assert results == [
        (check_id, CheckStatus.CANNOT_RUN, CannotRunReason.PROFILE_UNAVAILABLE.value)
        for check_id in ("consistency", "unsatisfiable_classes", "names")
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("profile", [None, ReasoningProfile.OWL_2_RL])
async def test_the_engines_own_profile_runs_every_check(profile: ReasoningProfile | None) -> None:
    results = await _run(profile)

    assert [status for _, status, _ in results] == [
        CheckStatus.PASSED,
        CheckStatus.PASSED,
        CheckStatus.FAILED,
    ]


def test_the_engine_refuses_to_be_configured_for_a_profile_it_cannot_reason_in() -> None:
    with pytest.raises(DmwError) as refused:
        EmbeddedCheckEngine(
            LIMITS,
            shacl_engine=ENGINE_UNDER_TEST.engine,
            reasoning_profile=ReasoningProfile.OWL_2_DL,
            maximum_concurrent_runs=1,
        )

    assert refused.value.code is ErrorCode.CONFIGURATION_INVALID
