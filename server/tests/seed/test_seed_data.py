"""The seed's fictional model and corpus behave as the demo needs.

The ontology with its few-shot examples passes every check (shapes, competency questions,
consistency); a faithful model of the demo entry V12/0003 fails exactly the benefice
shape, which the acceptance script expects the check step to show; the corpus imports and
segments into heads and petitions.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.corpus.import_input import ImportLimits, parse_json_lines
from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.domain.segmentation import SegmentationConfiguration
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.data.checks.outcomes import CheckLimits
from dmw.kernel.checks import (
    AtLeastOneSolution,
    BooleanAnswer,
    CheckRequest,
    CheckStatus,
    CompetencyQuestionCheck,
    InferenceMode,
    RdfGraphSource,
    ReasoningProfile,
    ShapesCheck,
)
from dmw.kernel.config import ShaclEngineName
from tests.seed.seed_files import CORPUS_DIRECTORY, ONTOLOGY_MODULE_FILE, items_of, seed_file

if TYPE_CHECKING:
    from dmw.content.domain.documents import Segment

CHECK_LIMITS: Final = CheckLimits(
    maximum_input_triples=10_000,
    maximum_inferred_triples=100_000,
    maximum_run_seconds=60,
    maximum_query_solutions=100,
    maximum_findings_per_check=20,
    maximum_checks_per_run=1_000,
)
IMPORT_LIMITS: Final = ImportLimits(
    maximum_import_bytes=1_000_000,
    maximum_documents_per_import=100,
    maximum_document_characters=10_000,
)
SHAPES_CHECK_ID: Final = "shapes"
DEMO_ENTRY_ABOX: Final = """
@prefix pd: <http://example.invalid/petitions/data/> .
@prefix pet: <http://example.invalid/petitions#> .
pd:v12-0003-1 a pet:Petition ;
    pet:petitioner pd:konrad-beispiel ;
    pet:requests pd:v12-0003-1-provision .
pd:konrad-beispiel a pet:Person ; pet:hasName "Konrad Beispiel" .
pd:v12-0003-1-provision a pet:Provision ; pet:concernsBenefice pd:st-nicholas-irgendwo-benefice .
pd:st-nicholas-irgendwo-benefice a pet:Benefice ; pet:attachedTo pd:st-nicholas-irgendwo .
pd:st-nicholas-irgendwo a pet:Church ; pet:hasName "capel. s. Nikolai" .
"""
"""What a faithful model of the demo entry V12/0003 states: the text names no diocese for
the chapel's benefice."""


def _graph(relative: str) -> RdfGraphSource:
    return RdfGraphSource(name=relative, turtle=seed_file(relative))


def _few_shot_outputs() -> tuple[RdfGraphSource, ...]:
    return tuple(
        RdfGraphSource(
            name=item.path.name,
            turtle=json.loads(item.path.read_bytes())["output_turtle"].encode(),
        )
        for item in items_of(ProjectItemKind.FEW_SHOT_EXAMPLE)
    )


def _question_checks() -> tuple[CompetencyQuestionCheck, ...]:
    checks: list[CompetencyQuestionCheck] = []
    for item in items_of(ProjectItemKind.COMPETENCY_QUESTION):
        question = json.loads(item.path.read_bytes())
        expected = question["expected_result"]
        checks.append(
            CompetencyQuestionCheck(
                check_id=item.path.stem,
                title=item.path.stem,
                query=question["sparql"],
                expected=(
                    BooleanAnswer(expected["value"])
                    if expected["kind"] == "boolean"
                    else AtLeastOneSolution()
                ),
                inference=InferenceMode(question["inference"]),
            )
        )
    return tuple(checks)


async def _checks(data: tuple[RdfGraphSource, ...], *, questions: bool) -> dict[str, CheckStatus]:
    engine = EmbeddedCheckEngine(
        CHECK_LIMITS,
        shacl_engine=ShaclEngineName.PYSHACL_OXIGRAPH,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(_graph(ONTOLOGY_MODULE_FILE),),
                data=data,
                shapes_checks=(
                    ShapesCheck(
                        SHAPES_CHECK_ID, _graph("shapes/petitions-shapes.ttl"), InferenceMode.NONE
                    ),
                ),
                competency_question_checks=_question_checks() if questions else (),
                run_consistency_checks=True,
            )
        )
    finally:
        await engine.stop()
    return {result.check_id: result.status for result in report.results}


@pytest.mark.asyncio
async def test_the_ontology_and_its_examples_pass_every_check() -> None:
    statuses = await _checks(_few_shot_outputs(), questions=True)

    assert set(statuses.values()) == {CheckStatus.PASSED}, statuses


@pytest.mark.asyncio
async def test_a_faithful_model_of_the_demo_entry_trips_the_benefice_shape() -> None:
    statuses = await _checks(
        (RdfGraphSource(name="demo", turtle=DEMO_ENTRY_ABOX.encode()),), questions=False
    )

    assert statuses.pop(SHAPES_CHECK_ID) is CheckStatus.FAILED
    assert set(statuses.values()) == {CheckStatus.PASSED}


def test_the_corpus_imports_and_segments_into_heads_and_petitions() -> None:
    records = parse_json_lines((CORPUS_DIRECTORY / "documents.jsonl").read_bytes(), IMPORT_LIMITS)
    segmentation = prepare_segmentation(
        SegmentationConfiguration.model_validate_json(
            (CORPUS_DIRECTORY / "segmentation.json").read_bytes()
        )
    )

    shapes = [_child_types(segment_text(record.text, segmentation)) for record in records]

    assert [record.key for record in records] == ["V12/0001", "V12/0002", "V12/0003", "V12/0004"]
    assert shapes == [
        ["head", "petition", "petition"],
        ["head", "petition"],
        ["head", "petition", "petition"],
        ["head", "petition"],
    ]


def _child_types(segment: Segment) -> list[str]:
    return [child.segment_type for child in segment.children]
