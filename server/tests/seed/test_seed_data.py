"""The seed's fictional model and corpus behave as the demo needs.

The ontology with its few-shot examples passes every check (shapes, competency questions,
consistency), as a change set checks it; its test data, a faithful model of the demo entry
V12/0003, fails exactly the benefice shape, which the acceptance script expects the check
step to show; the corpus imports and segments into heads and petitions.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.corpus.import_input import ImportLimits, parse_json_lines
from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.domain.segmentation import SegmentationConfiguration
from dmw.kernel.checks import CheckStatus
from tests.seed.seed_checks import model_report
from tests.seed.seed_files import CORPUS_DIRECTORY

if TYPE_CHECKING:
    from dmw.content.domain.documents import Segment

IMPORT_LIMITS: Final = ImportLimits(
    maximum_import_bytes=1_000_000,
    maximum_documents_per_import=100,
    maximum_document_characters=10_000,
)


def test_the_ontology_its_examples_and_its_test_data_pass_every_check() -> None:
    # Spec: X-05: the faithful model of the demo entry V12/0003 is test data that must fail
    # the benefice shape, which the acceptance script shows; every other check passes.
    report = model_report("processes")

    statuses = {result.title or result.check_id: result.status for result in report.results}
    assert set(statuses.values()) == {CheckStatus.PASSED}, statuses
    assert statuses["A benefice without its diocese (test data that must fail)"] is (
        CheckStatus.PASSED
    )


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
