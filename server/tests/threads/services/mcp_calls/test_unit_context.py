"""A Run on one unit (a register's subentry) reads and cites it together with its context (the
head that leads its siblings, `Segment.units`), never a sibling unit (#104; content-search.md
SG-9; threads.md, segment subjects)."""

from pydantic import JsonValue

from dmw.content.public.corpus import CorpusDocument, Segment
from dmw.content.public.process import SubjectTextSelector
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, SegmentPath, SegmentRef, VersionRef
from dmw.threads.preparation.rendering import subject_text
from dmw.threads.preparation.selector_reads import Subject, selection_text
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
"""A fictional register entry: a head, then two subentries. The head holds one segment of its
own, which leaves the petitioner's name outside every child."""


def _span(segment_type: str, ordinal: int | None, text: str, *children: Segment) -> Segment:
    start = TEXT.index(text)
    return Segment(segment_type, ordinal, start, start + len(text), children)


def _entry() -> tuple[CorpusDocument, VersionRef]:
    head = _span("head", None, HEAD, _span("status", 1, "cler."))
    root = Segment(
        "entry",
        None,
        0,
        len(TEXT),
        (head, _span("subentry", 1, FIRST), _span("subentry", 2, SECOND)),
    )
    item = ItemId.generate()
    document = CorpusDocument(item, "10300115", {}, TEXT, root)
    return document, VersionRef(item_id=item, version=GitObjectId("c" * 40))


def _subject_text(version: int, render: str = "numbered_segments") -> SubjectTextSelector:
    return SubjectTextSelector.model_validate(
        {"kind": "subject_text", "version": version, "scope": "selection", "render": render}
    )


def _subject(document: CorpusDocument, reference: VersionRef, path: str) -> Subject:
    steps = SegmentPath.parse(path).steps
    segment = document.root_segment.descendant(SegmentPath(steps))
    assert segment is not None
    return Subject(f"{reference}#{path}", reference, document, segment, steps)


def _evidence_problems(segment_path: str, quote: str) -> list[JsonValue]:
    """What a Run bound to `subentry.2` is told about one statement's evidence."""
    document, reference = _entry()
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


def test_subject_text_2_renders_a_unit_after_its_whole_head_and_version_1_stays_as_it_was() -> None:
    document, reference = _entry()
    second = _subject(document, reference, "subentry.2")

    def rendered(version: int, render: str) -> str:
        selector = _subject_text(version, render)
        return subject_text(document, second.segment, second.path, selector)

    assert rendered(2, "numbered_segments") == f"[head] {HEAD}\n[subentry.2] {SECOND}"
    assert rendered(2, "plain") == f"[head] {HEAD}\n\n[subentry.2] {SECOND}"
    assert rendered(1, "numbered_segments") == f"[subentry.2] {SECOND}"


def test_a_selection_shows_each_head_once_and_not_where_it_selects_the_head() -> None:
    document, reference = _entry()
    first, second, head = (
        _subject(document, reference, path) for path in ("subentry.1", "subentry.2", "head")
    )

    units = selection_text((first, second), _subject_text(2))
    assert units.levels[0].count(HEAD) == 1
    assert units.references_read == (first.reference, second.reference, head.reference)

    with_head = selection_text((head, first, second), _subject_text(2))
    assert with_head.levels[0].count("cler.") == 1
    assert with_head.references_read == (head.reference, first.reference, second.reference)
