"""A Run on one unit (a register's subentry) reads and cites it together with its context (the
head that leads its siblings, `Segment.units`), never a sibling unit (#104; content-search.md
SG-9; threads.md, segment subjects)."""

from pydantic import JsonValue

from dmw.content.public.corpus import CorpusDocument, Segment
from dmw.content.public.process import SubjectTextSelector
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, SegmentRef, VersionRef
from dmw.threads.preparation.rendering import subject_text
from dmw.threads.services.output_checks.instance_data_submission import (
    EvidenceDraft,
    StatementDraft,
    anchored_evidence,
)
from dmw.threads.services.output_checks.selection_anchoring import SelectionAnchors

HEAD = "Konrad Moll, cler. Monten."
FIRST = "1. Asks for a benefice in Sonstwo."
SECOND = "2. Asks for a dispensation."
TEXT = f"{HEAD}\n{FIRST}\n{SECOND}"
"""A fictional register entry: a head, then two subentries."""


def _entry() -> tuple[CorpusDocument, VersionRef, Segment]:
    def span(segment_type: str, ordinal: int | None, text: str) -> Segment:
        start = TEXT.index(text)
        return Segment(segment_type, ordinal, start, start + len(text), ())

    second = span("subentry", 2, SECOND)
    root = Segment(
        "entry", None, 0, len(TEXT), (span("head", None, HEAD), span("subentry", 1, FIRST), second)
    )
    item = ItemId.generate()
    document = CorpusDocument(item, "10300115", {}, TEXT, root)
    return document, VersionRef(item_id=item, version=GitObjectId("c" * 40)), second


def _evidence_problems(segment_path: str, quote: str) -> list[JsonValue]:
    """What a Run bound to `subentry.2` is told about one statement's evidence."""
    document, reference, _ = _entry()
    scope = SegmentRef.parse(f"{reference}#subentry.2")
    anchors = SelectionAnchors(reference, {reference: document}, (), scope)
    draft = StatementDraft("ex:a ex:b ex:c .", (EvidenceDraft(segment_path, quote, 1),), "")
    _, problems = anchored_evidence(document, reference, (draft,), scope=scope, sources=anchors)
    return problems


def test_a_unit_run_cites_its_head_but_no_sibling_unit() -> None:
    assert _evidence_problems("head", "Konrad Moll") == []
    assert _evidence_problems("subentry.2", "dispensation") == []
    assert _evidence_problems("subentry.1", "Sonstwo") == [
        {"index": 0, "reason": "Evidence: The path is outside the entries this step may annotate."}
    ]


def test_subject_text_2_renders_a_unit_after_its_head_and_version_1_stays_as_it_was() -> None:
    document, _, second = _entry()
    path = second.step

    def rendered(version: int, render: str) -> str:
        selector = SubjectTextSelector.model_validate(
            {"kind": "subject_text", "version": version, "scope": "selection", "render": render}
        )
        return subject_text(document, second, (path,), selector)

    assert rendered(2, "numbered_segments") == f"[head] {HEAD}\n[subentry.2] {SECOND}"
    assert rendered(2, "plain") == f"[head] {HEAD}\n\n[subentry.2] {SECOND}"
    assert rendered(1, "numbered_segments") == f"[subentry.2] {SECOND}"
