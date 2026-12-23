"""A run holds at most `maximum_checks_per_run` checks (Sol review, round 3: 64,000 passing
shapes made a 16.9 MB report). A run asking for more runs none and answers with one compact
`cannot_run` result naming what was requested and omitted: never a partial pass."""

from __future__ import annotations

import time
from dataclasses import replace
from typing import Final

import pytest

from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.data.checks.outcomes import RUN_CHECK_ID, CheckLimits
from dmw.kernel.checks import (
    CannotRunReason,
    CheckKind,
    CheckReport,
    CheckRequest,
    CheckStatus,
    InferenceMode,
    RdfGraphSource,
    ReasoningProfile,
    ShapesCheck,
)
from tests.data.shacl_engines import ENGINE_UNDER_TEST
from tests.fictional_ontologies import CORE_TURTLE, PERSON_NAME_SHAPES_TURTLE

pytestmark = pytest.mark.asyncio

LIMITS: Final = CheckLimits(
    maximum_input_triples=1_000,
    maximum_inferred_triples=10_000,
    maximum_run_seconds=60,
    maximum_query_solutions=100,
    maximum_findings_per_check=10,
    maximum_checks_per_run=1_000,
)
SHAPES: Final = RdfGraphSource(name="shapes", turtle=PERSON_NAME_SHAPES_TURTLE.encode())


async def _run(shapes: int, limits: CheckLimits = LIMITS) -> CheckReport:
    engine = EmbeddedCheckEngine(
        limits,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        return await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(name="core", turtle=CORE_TURTLE.encode()),),
                data=(),
                shapes_checks=tuple(
                    ShapesCheck(f"shapes-{index}", SHAPES, InferenceMode.NONE)
                    for index in range(shapes)
                ),
                competency_question_checks=(),
                run_consistency_checks=True,
            )
        )
    finally:
        await engine.stop()


@pytest.mark.parametrize("shapes", [10_000, 64_000])
async def test_a_run_over_the_limit_runs_nothing_and_says_so_in_one_result(shapes: int) -> None:
    started = time.perf_counter()

    report = await _run(shapes)

    (result,) = report.results
    requested = f"{shapes + 2:,}"
    assert (result.check_id, result.kind) == (RUN_CHECK_ID, CheckKind.RUN)
    assert (result.status, result.cannot_run_reason) == (
        CheckStatus.CANNOT_RUN,
        CannotRunReason.TOO_MANY_CHECKS,
    )
    assert f"{requested} checks were requested, more than the 1,000" in result.summary
    assert f"None ran: {requested} omitted." in result.summary
    assert report.status is CheckStatus.CANNOT_RUN, "never a pass"
    assert time.perf_counter() - started < 10, "refused before any check ran"


async def test_a_run_at_the_limit_runs_every_check() -> None:
    at_limit = replace(LIMITS, maximum_checks_per_run=3)

    ran = await _run(1, at_limit)
    refused = await _run(2, at_limit)

    assert [result.kind for result in ran.results] == [
        CheckKind.CONSISTENCY,
        CheckKind.UNSATISFIABLE_CLASSES,
        CheckKind.SHAPES,
    ]
    assert [result.kind for result in refused.results] == [CheckKind.RUN]
