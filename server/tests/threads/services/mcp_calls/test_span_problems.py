"""An annotation that can't be anchored says how to repair that one span (TB3-03): how often
its quote occurs in the named segment, or which segments hold it."""

from pydantic import JsonValue

from dmw.content.public.corpus import CorpusDocument, Segment
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, SegmentRef, VersionRef
from dmw.threads.services.output_checks.annotations import AnnotationDraft, anchor_annotations

TEXT = "Konrad dux. Monten.\nKonrad de ante diem."
"""A fictional regest: a head, then one subentry."""


def _regest() -> tuple[CorpusDocument, VersionRef]:
    head = Segment("head", None, 0, TEXT.index("\n"), ())
    subentry = Segment("subentry", 1, TEXT.index("\n") + 1, len(TEXT), ())
    root = Segment("regest", None, 0, len(TEXT), (head, subentry))
    item = ItemId.generate()
    document = CorpusDocument(item, "10300115", {}, TEXT, root)
    return document, VersionRef(item_id=item, version=GitObjectId("b" * 40))


def _reasons(*drafts: AnnotationDraft, scope: str | None = None) -> list[JsonValue]:
    document, reference = _regest()
    _, problems = anchor_annotations(
        document,
        reference,
        drafts,
        frozenset({"person", "place"}),
        scope=None if scope is None else SegmentRef.parse(f"{reference}#{scope}"),
    )
    return problems


def test_an_occurrence_past_the_last_names_how_often_the_quote_occurs_there() -> None:
    problems = _reasons(
        AnnotationDraft("head", "Monten", 1, "place", ""),
        AnnotationDraft("head", "Konrad", 2, "person", ""),
    )

    assert problems == [
        {
            "index": 1,
            "reason": "'Konrad' in segment head: occurrence 2 was given, "
            "but it occurs 1 time(s) there.",
        }
    ]


def test_a_quote_outside_the_named_segment_names_the_segment_that_holds_it() -> None:
    problems = _reasons(AnnotationDraft("head", "de ante diem", 1, "person", ""))

    assert problems == [
        {
            "index": 0,
            "reason": "'de ante diem' in segment head: the quote does not occur there; "
            "it occurs in segment subentry.1.",
        }
    ]


def test_a_quote_nowhere_in_the_subject_says_to_check_its_characters() -> None:
    problems = _reasons(AnnotationDraft("head", "Montem", 1, "place", ""), scope="head")

    assert problems == [
        {
            "index": 0,
            "reason": "'Montem' in segment head: the quote occurs nowhere this step may "
            "annotate; check its exact characters.",
        }
    ]


def test_a_repair_hint_names_only_segments_the_step_may_annotate() -> None:
    """Spec: Sol B2: the segment a hint names is one the anchoring admits; a quote only in a
    segment outside the subject reads as nowhere to annotate."""
    problems = _reasons(AnnotationDraft("head", "de ante diem", 1, "person", ""), scope="head")

    assert problems == [
        {
            "index": 0,
            "reason": "'de ante diem' in segment head: the quote occurs nowhere this step may "
            "annotate; check its exact characters.",
        }
    ]
