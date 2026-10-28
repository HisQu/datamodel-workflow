"""Spec: F105, what a talk tells the agent its review changed (`review_changes.py`).
Annotations are compared mark by mark (a span with its label, as one span may carry several
labels), each naming its quote's occurrence in the segment as the agent submits it; a new
label is a removed and an added mark. Instance data is compared by statement. The text is
the same for the same review, and a review that changed nothing says so. Fictional entries
only."""

from __future__ import annotations

from dmw.threads.domain.turn_entries import (
    Annotation,
    AnnotationSet,
    InstanceDataSet,
    InstanceEvidence,
    InstanceStatement,
)
from dmw.threads.preparation.review_changes import UNCHANGED, Span, review_changes, span_of

DOCUMENT = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@" + "1" * 40
LABELS = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b@" + "2" * 40
MODEL = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9c@" + "3" * 40


def _mark(start: int, quote: str, label: str, note: str = "") -> Annotation:
    return Annotation(
        segment=f"{DOCUMENT}#head",
        start=start,
        end=start + len(quote),
        quote=quote,
        label=label,
        note=note,
    )


def _marks(*marks: Annotation) -> AnnotationSet:
    return AnnotationSet(
        output_kind="annotations", document=DOCUMENT, label_list=LABELS, annotations=marks
    )


def _first_occurrences(*marks: AnnotationSet) -> dict[Span, int]:
    return {span_of(mark): 1 for output in marks for mark in output.annotations}


def test_annotation_changes_name_what_was_added_removed_and_relabelled() -> None:
    agent = _marks(_mark(0, "Fabelmann", "place"), _mark(20, "Nirgendwo", "place"))
    reviewer = _marks(_mark(0, "Fabelmann", "person"), _mark(40, "Sonstwo", "place"))
    occurrences = _first_occurrences(agent, reviewer)

    changes = review_changes(agent, reviewer, occurrences).splitlines()

    assert changes == [
        '- removed: [head] "Fabelmann", occurrence 1 → place',
        '- removed: [head] "Nirgendwo", occurrence 1 → place',
        '- added: [head] "Fabelmann", occurrence 1 → person',
        '- added: [head] "Sonstwo", occurrence 1 → place',
    ]
    assert review_changes(agent, reviewer, occurrences) == review_changes(
        agent, reviewer, occurrences
    )


def test_one_label_removed_from_a_span_with_two_is_a_change() -> None:
    """Sol S1: a span may carry several labels; dropping one is not "unchanged"."""
    agent = _marks(_mark(0, "Fabelmann", "person"), _mark(0, "Fabelmann", "place"))
    reviewer = _marks(_mark(0, "Fabelmann", "place"))

    changes = review_changes(agent, reviewer, _first_occurrences(agent)).splitlines()

    assert changes == ['- removed: [head] "Fabelmann", occurrence 1 → person']


def test_the_same_words_twice_are_told_apart_by_their_occurrence() -> None:
    """Sol S2: relabelling the second "Fabelmann" names the second, not just the words."""
    agent = _marks(_mark(0, "Fabelmann", "place"), _mark(30, "Fabelmann", "place"))
    reviewer = _marks(_mark(0, "Fabelmann", "place"), _mark(30, "Fabelmann", "person"))
    occurrences = {span_of(agent.annotations[0]): 1, span_of(agent.annotations[1]): 2}

    changes = review_changes(agent, reviewer, occurrences).splitlines()

    assert changes == [
        '- removed: [head] "Fabelmann", occurrence 2 → place',
        '- added: [head] "Fabelmann", occurrence 2 → person',
    ]


def test_a_review_that_changed_nothing_says_so() -> None:
    agent = _marks(_mark(0, "Fabelmann", "person"))
    assert review_changes(agent, None, {}) == UNCHANGED
    assert review_changes(agent, agent, {}) == UNCHANGED


def test_instance_data_changes_are_compared_by_statement() -> None:
    def statement(triple: str, note: str = "") -> InstanceStatement:
        evidence = InstanceEvidence(segment=f"{DOCUMENT}#head", start=0, end=9, quote="Fabelmann")
        return InstanceStatement(triples=(triple,), evidence=(evidence,), note=note)

    kept = '<urn:dmw:entity:fabelmann> <https://example.invalid/name> "Fabelmann" .'
    dropped = '<urn:dmw:entity:fabelmann> <https://example.invalid/lives> "Nirgendwo" .'

    def data(*statements: InstanceStatement) -> InstanceDataSet:
        return InstanceDataSet(
            output_kind="instance_data", document=DOCUMENT, model=MODEL, statements=statements
        )

    changes = review_changes(
        data(statement(kept), statement(dropped)), data(statement(kept, "checked")), {}
    ).splitlines()

    assert changes[0].startswith(f"- removed: {dropped}")
    assert changes[1].startswith(f"- changed note: {kept}")
    assert changes[1].endswith("(checked)")
