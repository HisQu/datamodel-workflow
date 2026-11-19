"""The annual-reports seed's fictional model and fixtures behave as the demo needs.

The prepared module with its two examples passes every check (shapes, competency
questions, consistency); a figure as extraction states it conforms, its passages being its
statements' evidence (K-9); a broken sample trips each of the three shape rules the demo
talks about, and CQ-8 finds that it names no passage; the Fabelwerk fixtures import, cut
into the same table lines with the fallback segmentation as in their pre-split trees, map
every span to a page, and hold the passages the examples cite as evidence.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.content.corpus.import_input import CorpusImportRecord, ImportLimits, parse_json_lines
from dmw.content.corpus.input_segments import InputSegment, input_segment_trees
from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.domain.segmentation import SegmentationConfiguration, SegmentSource
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.data.checks.outcomes import CheckLimits
from dmw.kernel.checks import (
    AtLeastOneSolution,
    BooleanAnswer,
    CheckRequest,
    CheckResult,
    CheckStatus,
    CompetencyQuestionCheck,
    ExactSolutions,
    ExpectedAnswer,
    InferenceMode,
    RdfGraphSource,
    ReasoningProfile,
    ShapesCheck,
)
from dmw.kernel.config import ShaclEngineName
from tests.seed.annual_reports_files import (
    FIXTURES_DIRECTORY,
    ONTOLOGY_MODULE_FILE,
    PREPARED_DIRECTORY,
    REPORT_IDS,
    SHAPES_FILE,
    SOURCES,
    FixtureDocument,
    fixture_document,
    fixture_documents,
    json_list,
    json_object,
    layer_file,
    layer_items,
    segment_at,
    text_of,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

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
    maximum_document_characters=400_000,
)
MAXIMUM_SEGMENT_DEPTH: Final = 8
PRE_SPLIT_SEGMENTATION: Final = SegmentationConfiguration(
    format="dmw-segmentation/1",
    document_segment_type="section",
    rules={},
    source=SegmentSource.INPUT,
)
SHAPES_CHECK_ID: Final = "shapes"
BROKEN_SAMPLE: Final = """
@prefix ia:   <http://example.invalid/intangibles#> .
@prefix ex:   <http://example.invalid/examples/broken#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix prov: <http://www.w3.org/ns/prov#> .
ex:Fabelwerk a ia:ReportingEntity .
ex:Other a ia:ReportingEntity .
ex:Report2025 a ia:AnnualReport ; ia:reportingEntity ex:Fabelwerk ; ia:fiscalYear 2025 .
ex:Report2023 a ia:AnnualReport ; ia:reportingEntity ex:Fabelwerk ; ia:fiscalYear 2023 .
ex:OtherReport2025 a ia:AnnualReport ; ia:reportingEntity ex:Other ; ia:fiscalYear 2025 .
ex:Development a ia:CapitalisedDevelopmentCosts .
ex:Unsourced a ia:QuantitativeDisclosure ;
    ia:about ex:Development ; ia:measure ia:CarryingAmount ;
    ia:amount 1873.0 ; ia:unit "EUR" ; ia:scale 6 ;
    ia:asOf "2025-12-31"^^xsd:date ; ia:forFiscalYear 2025 ;
    ia:inReport ex:Report2025 ; ia:inPart ia:Notes ;
    ia:sameFigureAs ex:OtherCompany ;
    ia:continuesFrom ex:TwoYearsBack .
ex:OtherCompany a ia:QualitativeDisclosure ;
    ia:about ex:Development ; ia:inReport ex:OtherReport2025 ; ia:inPart ia:Notes ;
    prov:wasDerivedFrom <http://example.invalid/sources/other-2025-de/3.4#paragraph.1> .
ex:TwoYearsBack a ia:QualitativeDisclosure ;
    ia:about ex:Development ; ia:inReport ex:Report2023 ; ia:inPart ia:Notes ;
    prov:wasDerivedFrom <http://example.invalid/sources/fabelwerk-2023-de/3.4#paragraph.1> .
"""
"""One figure that breaks the three shape rules (both a date and a year, a link to another
company's disclosure, "continues from" two years back) and names no passage."""
BROKEN_SAMPLE_MESSAGES: Final = frozenset(
    {
        "A figure has either a reporting date (stock) or a fiscal year (flow), not both.",
        "A link connects disclosures of two different companies.",
        "'continues from' points to the previous year's report.",
    }
)
WITHOUT_PASSAGE_QUESTION: Final = "Is there any disclosure without a source passage?"
"""CQ-8: what guards an example's evidence, which an example states as a triple."""
EXTRACTED_FIGURE: Final = """
@prefix ia:     <http://example.invalid/intangibles#> .
@prefix entity: <urn:dmw:entity:> .

entity:fabelwerk a ia:ReportingEntity .
entity:report a ia:AnnualReport ; ia:reportingEntity entity:fabelwerk ; ia:fiscalYear 2025 .
entity:development a ia:CapitalisedDevelopmentCosts ; ia:heldBy entity:fabelwerk .
entity:additions a ia:QuantitativeDisclosure ;
    ia:about entity:development ; ia:measure ia:Additions ;
    ia:amount 640.0 ; ia:unit "EUR" ; ia:scale 6 ; ia:forFiscalYear 2025 ;
    ia:inReport entity:report ; ia:inPart ia:ManagementReport .
"""
"""A figure as "Extract disclosures" states it (K-9): its individuals named `entity:<local>`,
the shapes gate run on the statements' triples alone. Each statement's passages are its
evidence, recorded beside the triples, never as a `prov:wasDerivedFrom` triple, and
`submit_instance_data` refuses a statement without one."""
EVIDENCE_QUERY: Final = """
PREFIX ia: <http://example.invalid/intangibles#>
PREFIX prov: <http://www.w3.org/ns/prov#>
SELECT ?passage ?amount WHERE {
  ?disclosure prov:wasDerivedFrom ?passage .
  OPTIONAL { ?disclosure ia:amount ?amount }
}
"""


def _graph(relative: str) -> RdfGraphSource:
    return RdfGraphSource(name=relative, turtle=layer_file(PREPARED_DIRECTORY, relative))


def _example_outputs() -> tuple[RdfGraphSource, ...]:
    """The examples the model's checks pool as data: those that are no test data of their
    own (`expected_violations`), as the version's checks pool them (ADR-0045)."""
    examples = (
        json.loads(item.path.read_bytes())
        for item in layer_items(PREPARED_DIRECTORY)
        if item.kind is ProjectItemKind.FEW_SHOT_EXAMPLE
    )
    return tuple(
        RdfGraphSource(name=str(example["name"]), turtle=example["output_turtle"].encode())
        for example in examples
        if example.get("expected_violations") is None
    )


def _questions() -> list[dict[str, JsonValue]]:
    return [
        json_object(json.loads(item.path.read_bytes()))
        for item in layer_items(PREPARED_DIRECTORY)
        if item.kind is ProjectItemKind.COMPETENCY_QUESTION
    ]


def _expected_answer(expected: dict[str, JsonValue]) -> ExpectedAnswer:
    if expected["kind"] == "boolean":
        return BooleanAnswer(bool(expected["value"]))
    if expected["kind"] == "solutions":
        return ExactSolutions(
            variables=tuple(str(name) for name in json_list(expected["variables"])),
            rows=tuple(
                tuple(None if term is None else str(term) for term in json_list(row))
                for row in json_list(expected["rows"])
            ),
        )
    return AtLeastOneSolution()


def _question_checks() -> tuple[CompetencyQuestionCheck, ...]:
    return tuple(
        CompetencyQuestionCheck(
            check_id=str(question["question"]),
            title=str(question["question"]),
            query=str(question["sparql"]),
            expected=_expected_answer(json_object(question["expected_result"])),
            inference=InferenceMode(str(question["inference"])),
        )
        for question in _questions()
        # A question bound to its example runs over that example alone (its own test).
        if question["sparql"] is not None and question.get("test_data") is None
    )


async def _checks(data: tuple[RdfGraphSource, ...], *, questions: bool) -> dict[str, CheckResult]:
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
                    ShapesCheck(SHAPES_CHECK_ID, _graph(SHAPES_FILE), InferenceMode.NONE),
                ),
                competency_question_checks=_question_checks() if questions else (),
                run_consistency_checks=True,
            )
        )
    finally:
        await engine.stop()
    return {result.check_id: result for result in report.results}


@pytest.mark.asyncio
async def test_the_model_and_its_examples_pass_every_check() -> None:
    results = await _checks(_example_outputs(), questions=True)

    assert {name: result.status for name, result in results.items()} == dict.fromkeys(
        results, CheckStatus.PASSED
    )
    assert len(_question_checks()) == 6


def test_two_questions_wait_for_terms() -> None:
    waiting = [question["question"] for question in _questions() if question["sparql"] is None]

    assert len(waiting) == 2
    assert all(
        question["expected_result"] is None
        for question in _questions()
        if question["sparql"] is None
    )


@pytest.mark.asyncio
async def test_a_broken_sample_trips_each_shape_rule() -> None:
    results = await _checks(
        (RdfGraphSource(name="broken", turtle=BROKEN_SAMPLE.encode()),), questions=False
    )

    shapes = results.pop(SHAPES_CHECK_ID)
    assert shapes.status is CheckStatus.FAILED
    assert {finding.message for finding in shapes.findings} == BROKEN_SAMPLE_MESSAGES
    assert {result.status for result in results.values()} == {CheckStatus.PASSED}


@pytest.mark.asyncio
async def test_cq_8_finds_an_example_disclosure_that_names_no_passage() -> None:
    results = await _checks(
        (RdfGraphSource(name="broken", turtle=BROKEN_SAMPLE.encode()),), questions=True
    )

    assert results[WITHOUT_PASSAGE_QUESTION].status is CheckStatus.FAILED


@pytest.mark.asyncio
async def test_a_figure_as_extraction_states_it_conforms_to_the_shapes() -> None:
    """D27 (Johannes, 26 Oct 2026) and spec row E2: "Extract disclosures" states instance
    data, which the shapes gate before it is recorded."""
    results = await _checks(
        (RdfGraphSource(name="extracted", turtle=EXTRACTED_FIGURE.encode()),), questions=False
    )

    shapes = results[SHAPES_CHECK_ID]
    assert (shapes.status, shapes.findings) == (CheckStatus.PASSED, ())


def test_the_fixtures_import_and_the_fallback_cuts_the_same_table_lines() -> None:
    segmentation = prepare_segmentation(
        SegmentationConfiguration.model_validate_json(
            (FIXTURES_DIRECTORY / "segmentation.json").read_bytes()
        )
    )
    for report_id in REPORT_IDS:
        records = parse_json_lines(
            (FIXTURES_DIRECTORY / "documents" / f"{report_id}.jsonl").read_bytes(), IMPORT_LIMITS
        )
        for record in records:
            document = fixture_document(record.key)
            fallback_rows = [
                record.text[segment.start : segment.end]
                for segment in _segments_of_type(segment_text(record.text, segmentation), "row")
            ]
            assert fallback_rows == _table_lines(document)

    assert [document.key for document in fixture_documents()] == [
        "fabelwerk-2024-de/outline",
        "fabelwerk-2024-de/3.4",
        "fabelwerk-2025-de/outline",
        "fabelwerk-2025-de/1.4",
        "fabelwerk-2025-de/3.4",
    ]


def _segments_of_type(segment: Segment, segment_type: str) -> list[Segment]:
    found: list[Segment] = []
    for child in segment.children:
        if child.segment_type == segment_type:
            found.append(child)
        found.extend(_segments_of_type(child, segment_type))
    return found


def _table_lines(document: FixtureDocument) -> list[str]:
    """The header and row lines of every table of the pre-split tree, in order."""
    lines: list[str] = []

    def visit(segment: dict[str, JsonValue]) -> None:
        for child in json_list(segment["children"]):
            node = json_object(child)
            if node["type"] in {"header", "row"}:
                lines.append(text_of(document, node))
            visit(node)

    visit(document.segments)
    return lines


@pytest.mark.parametrize("key", [document.key for document in fixture_documents()])
def test_pre_split_trees_follow_the_import_rules(key: str) -> None:
    """The server's own check of pre-split trees (ingestion IN-5), and no segment with
    surrounding whitespace, so every quote starts and ends on text."""
    document = fixture_document(key)
    record = CorpusImportRecord(
        key=document.key,
        text=document.text,
        metadata=document.metadata,
        segments=InputSegment.model_validate(document.segments),
    )

    trees = input_segment_trees(
        (record,), PRE_SPLIT_SEGMENTATION, maximum_segment_depth=MAXIMUM_SEGMENT_DEPTH
    )

    assert trees is not None
    assert _padded_segments(document.text, trees[document.key]) == []


def _padded_segments(text: str, parent: Segment) -> list[str]:
    padded: list[str] = []
    for child in parent.children:
        part = text[child.start : child.end]
        if part != part.strip():
            padded.append(f"{child.segment_type} at {child.start}-{child.end}")
        padded.extend(_padded_segments(text, child))
    return padded


def _int(value: JsonValue) -> int:
    assert isinstance(value, int)
    return value


@pytest.mark.parametrize("key", [document.key for document in fixture_documents()])
def test_page_maps_start_at_the_text_and_follow_the_pdf_pages(key: str) -> None:
    document = fixture_document(key)
    pages = json_list(json.loads(document.metadata["pages"]))
    if not pages:
        assert key.endswith("/outline")
        return

    offsets = [_int(json_list(page)[2]) for page in pages]
    pdf_pages = [_int(json_list(page)[0]) for page in pages]
    assert offsets[0] == 0
    assert offsets == sorted(offsets)
    assert offsets[-1] < len(document.text)
    assert document.metadata["pdf_pages"] == f"{pdf_pages[0]}-{pdf_pages[-1]}"
    assert pdf_pages == list(range(pdf_pages[0], pdf_pages[-1] + 1))


def test_the_examples_cite_fixture_passages_that_state_their_figures() -> None:
    store = pyoxigraph.Store()
    for graph in _example_outputs():
        store.load(graph.turtle, format=pyoxigraph.RdfFormat.TURTLE)
    solutions = store.query(EVIDENCE_QUERY)
    assert isinstance(solutions, pyoxigraph.QuerySolutions)

    cited: list[tuple[str, str]] = []
    for solution in solutions:
        passage, amount = solution["passage"], solution["amount"]
        assert isinstance(passage, pyoxigraph.NamedNode)
        key, _, path = passage.value.removeprefix(SOURCES).partition("#")
        text = text_of(fixture_document(key), segment_at(fixture_document(key), path))
        if isinstance(amount, pyoxigraph.Literal):
            assert _as_printed(amount.value) in text, (passage.value, amount.value)
        cited.append((key, path))

    assert len(cited) == 6
    assert _printed_page("fabelwerk-2025-de/3.4", "subsection.2/table.1/row.3") == "45"
    assert _printed_page("fabelwerk-2025-de/1.4", "paragraph.6") == "24"


def _as_printed(amount: str) -> str:
    """A decimal as a German report prints it: `1873.0` → `1.873`, `1.9` → `1,9`."""
    whole, _, fraction = amount.partition(".")
    grouped = f"{int(whole):,}".replace(",", ".")
    return grouped if fraction.strip("0") == "" else f"{grouped},{fraction.rstrip('0')}"


def _printed_page(key: str, path: str) -> str:
    """The printed page a segment starts on, from the document's page map (IN-6)."""
    document = fixture_document(key)
    start = _int(segment_at(document, path)["start"])
    pages = [json_list(page) for page in json_list(json.loads(document.metadata["pages"]))]
    return str([page[1] for page in pages if _int(page[2]) <= start][-1])
