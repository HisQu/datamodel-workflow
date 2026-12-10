"""First-class review chain (council C1): `dmwp:ReviewDecision` (`Approval`, `Merge`,
`Acceptance`) and `dmwp:coversVersion` under OWL 2 RL, plus CQ-27 ("every executed version was
covered by an approval or merge before the run started"). Fictional data only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import pytest

from dmw.content.process.graph.vocabulary import DMWP
from dmw.data.module import build_check_engine
from dmw.kernel.checks import (
    BooleanAnswer,
    CheckKind,
    CheckRequest,
    CheckStatus,
    CompetencyQuestionCheck,
    ExactSolutions,
    InferenceMode,
    RdfGraphSource,
)
from dmw.kernel.config import load_settings

SEED: Final = Path(__file__).resolve().parents[4] / "seed" / "dmw-process-ontology"
EXAMPLES: Final = SEED / "items" / "few-shot-examples"
CQ_27_PATH: Final = (
    SEED / "items" / "competency-questions" / "cq-27-executed-versions-covered-before-run.json"
)
HELD: Final = tuple(sorted((SEED / "items" / "ontology-modules").glob("*.ttl")))

TURN: Final = (
    "https://dmw.example.org/threads/01a257cc-b63f-7335-bd94-309b93fd8b88"
    "/turns/01a257cc-b63f-7335-bd94-309faefeb944"
)
WORKFLOW_V2: Final = (
    "https://dmw.example.org/items/01a257cc-b63f-7335-bd94-30922f5eb73c"
    "/versions/2222222222222222222222222222222222222222"
)
STEP_V4: Final = (
    "https://dmw.example.org/items/01a257cc-b63f-7335-bd94-309543497020"
    "/versions/4444444444444444444444444444444444444444"
)
PROMPT_V3: Final = (
    "https://dmw.example.org/items/01a257cc-b63f-7335-bd94-30968271dd8b"
    "/versions/3333333333333333333333333333333333333333"
)

PREFIXES: Final = """
@prefix dmwp: <https://w3id.org/hisqu/dmw/process#> .
@prefix prov: <http://www.w3.org/ns/prov#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""


def _example_sources() -> tuple[RdfGraphSource, ...]:
    return tuple(
        RdfGraphSource(
            name=path.stem,
            turtle=str(json.loads(path.read_bytes())["output_turtle"]).encode(),
        )
        for path in sorted(EXAMPLES.glob("*.json"))
    )


async def _run_cq27(
    extra_turtle: str, expected_rows: tuple[tuple[str, ...], ...]
) -> tuple[CheckStatus, str]:
    cq = json.loads(CQ_27_PATH.read_bytes())
    engine = build_check_engine(load_settings(local_configuration_file=None).data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(name="dmw-process", turtle=DMWP.turtle),),
                data=(
                    *_example_sources(),
                    RdfGraphSource(name="review", turtle=(PREFIXES + extra_turtle).encode()),
                ),
                held=tuple(
                    RdfGraphSource(name=path.stem, turtle=path.read_bytes()) for path in HELD
                ),
                shapes_checks=(),
                competency_question_checks=(
                    CompetencyQuestionCheck(
                        check_id="cq-27",
                        title=str(cq["question"]),
                        query=str(cq["sparql"]),
                        inference=InferenceMode.OWL_2_RL,
                        expected=ExactSolutions(
                            variables=("activity", "version"),
                            rows=expected_rows,
                        ),
                    ),
                ),
                run_consistency_checks=True,
            )
        )
    finally:
        await engine.stop()
    by_kind = {result.kind: result for result in report.results}
    assert by_kind[CheckKind.CONSISTENCY].status is CheckStatus.PASSED
    cq_result = by_kind[CheckKind.COMPETENCY_QUESTION]
    return cq_result.status, cq_result.summary


@pytest.mark.asyncio
async def test_cq27_passes_when_every_executed_version_was_covered_before_start() -> None:
    """Positive case: Workflow and prompt covered by a dmwp:Approval before the run's start
    (08:00), step covered by a dmwp:Merge before the run's start -> no uncovered version."""
    review = f"""
    <https://dmw.example.org/change-sets/c1/approvals/a1> a dmwp:Approval ;
        prov:endedAtTime "2026-10-28T07:50:00+00:00"^^xsd:dateTime ;
        dmwp:coversVersion <{WORKFLOW_V2}> , <{PROMPT_V3}> .
    <https://dmw.example.org/change-sets/c1/merge> a dmwp:Merge ;
        prov:endedAtTime "2026-10-28T07:55:00+00:00"^^xsd:dateTime ;
        dmwp:coversVersion <{STEP_V4}> .
    """
    status, summary = await _run_cq27(review, expected_rows=())
    assert status is CheckStatus.PASSED, summary


@pytest.mark.asyncio
async def test_cq27_reports_versions_uncovered_late_or_only_accepted() -> None:
    """Negative cases: workflow covered on time; prompt covered AFTER run start (08:05); step
    covered only by a dmwp:Acceptance (not Approval or Merge) -> prompt and step reported."""
    review = f"""
    <https://dmw.example.org/change-sets/c1/approvals/a1> a dmwp:Approval ;
        prov:endedAtTime "2026-10-28T07:50:00+00:00"^^xsd:dateTime ;
        dmwp:coversVersion <{WORKFLOW_V2}> .
    <https://dmw.example.org/change-sets/c1/approvals/a2> a dmwp:Approval ;
        prov:endedAtTime "2026-10-28T08:05:00+00:00"^^xsd:dateTime ;
        dmwp:coversVersion <{PROMPT_V3}> .
    <https://dmw.example.org/curation-decisions/d1> a dmwp:Acceptance ;
        prov:endedAtTime "2026-10-28T07:55:00+00:00"^^xsd:dateTime ;
        dmwp:coversVersion <{STEP_V4}> .
    """
    status, summary = await _run_cq27(
        review,
        expected_rows=((f"<{TURN}>", f"<{STEP_V4}>"), (f"<{TURN}>", f"<{PROMPT_V3}>")),
    )
    assert status is CheckStatus.PASSED, summary


@pytest.mark.asyncio
async def test_review_decision_subclasses_are_pairwise_disjoint_and_entail_prov_and_pko() -> None:
    """OWL 2 RL entails prov:used, dmwp:ReviewDecision, prov:Activity and pko:ChangeOfStatus;
    typing one activity as both dmwp:Approval and dmwp:Merge is inconsistent."""
    engine = build_check_engine(load_settings(local_configuration_file=None).data.checks)
    engine.start()
    try:
        entailment_report = await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(name="dmw-process", turtle=DMWP.turtle),),
                data=(
                    RdfGraphSource(
                        name="decisions",
                        turtle=(
                            PREFIXES
                            + f"""
                            <https://dmw.example.org/c/a1> a dmwp:Approval ;
                                dmwp:coversVersion <{PROMPT_V3}> .
                            <https://dmw.example.org/c/m1> a dmwp:Merge .
                            <https://dmw.example.org/d/acc1> a dmwp:Acceptance .
                            """
                        ).encode(),
                    ),
                ),
                held=tuple(
                    RdfGraphSource(name=path.stem, turtle=path.read_bytes()) for path in HELD
                ),
                shapes_checks=(),
                competency_question_checks=(
                    CompetencyQuestionCheck(
                        check_id="entailments",
                        title="ReviewDecision entailments",
                        query=f"""
                            PREFIX dmwp: <https://w3id.org/hisqu/dmw/process#>
                            PREFIX pko: <https://w3id.org/pko#>
                            PREFIX prov: <http://www.w3.org/ns/prov#>
                            ASK {{
                                <https://dmw.example.org/c/a1> a dmwp:ReviewDecision ,
                                    prov:Activity ;
                                    prov:used <{PROMPT_V3}> .
                                <https://dmw.example.org/c/m1> a dmwp:ReviewDecision ,
                                    prov:Activity , pko:ChangeOfStatus .
                                <https://dmw.example.org/d/acc1> a dmwp:ReviewDecision ,
                                    prov:Activity , pko:ChangeOfStatus .
                            }}
                        """,
                        inference=InferenceMode.OWL_2_RL,
                        expected=BooleanAnswer(value=True),
                    ),
                ),
                run_consistency_checks=True,
            )
        )
        conflict_report = await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(name="dmw-process", turtle=DMWP.turtle),),
                data=(
                    RdfGraphSource(
                        name="clash",
                        turtle=(
                            PREFIXES
                            + "<https://dmw.example.org/c/bad> a dmwp:Approval , dmwp:Merge .\n"
                        ).encode(),
                    ),
                ),
                held=(),
                shapes_checks=(),
                competency_question_checks=(),
                run_consistency_checks=True,
            )
        )
    finally:
        await engine.stop()

    assert all(result.status is CheckStatus.PASSED for result in entailment_report.results)
    consistency = next(r for r in conflict_report.results if r.kind is CheckKind.CONSISTENCY)
    assert consistency.status is CheckStatus.FAILED
