"""The impact rule of Q-115 (b): unchanged, moved, changed, removed. Fictional texts."""

from __future__ import annotations

import pytest

from dmw.kernel.anchor_impact import AnchorImpact, classify_anchor

OLD = "Ortwin Fabelmann, cleric. Asks for a benefice; granted."
QUOTE = "Asks for a benefice; granted."


def test_equal_segment_text_is_unchanged_even_if_the_document_around_it_changed() -> None:
    outcome = classify_anchor(
        old_segment_text=OLD, quote=QUOTE, new_segment_text=OLD, new_document_text="Other. " + OLD
    )

    assert outcome.impact is AnchorImpact.UNCHANGED
    assert outcome.impact.carries_forward


@pytest.mark.parametrize(
    ("new_segment", "new_document"),
    [
        (
            "Ortwin Fabelmann, canon. Asks for a benefice; granted.",
            "Ortwin Fabelmann, canon. Asks for a benefice; granted.",
        ),
        (None, "Preface.\n" + OLD),
    ],
    ids=["in the changed segment", "in the document after its segment went"],
)
def test_a_quote_found_once_in_the_changed_segment_moved(
    new_segment: str | None, new_document: str
) -> None:
    outcome = classify_anchor(
        old_segment_text=OLD,
        quote=QUOTE,
        new_segment_text=new_segment,
        new_document_text=new_document,
    )

    assert outcome.impact is AnchorImpact.MOVED
    start = new_document.index(QUOTE)
    assert outcome.new_span == (start, start + len(QUOTE))
    assert outcome.impact.carries_forward


@pytest.mark.parametrize(
    ("quote", "new_segment", "new_document"),
    [
        (
            QUOTE,
            "Ortwin Fabelmann, cleric. Asks for protection; refused.",
            "Ortwin Fabelmann, cleric. Asks for protection; refused.",
        ),
        (QUOTE, f"{QUOTE} {QUOTE}", f"{QUOTE} {QUOTE}"),
        (
            None,
            "Ortwin Fabelmann, cleric. Asks for protection; refused.",
            "Ortwin Fabelmann, cleric. Asks for protection; refused.",
        ),
        ("", "A new text.", "A new text."),
        (QUOTE, None, f"{QUOTE}\n{QUOTE}"),  # repeated in the document after its segment went
    ],
)
def test_other_text_a_repeated_quote_or_no_quote_is_changed(
    quote: str | None, new_segment: str | None, new_document: str
) -> None:
    outcome = classify_anchor(
        old_segment_text=OLD,
        quote=quote,
        new_segment_text=new_segment,
        new_document_text=new_document,
    )

    assert outcome.impact is AnchorImpact.CHANGED
    assert not outcome.impact.carries_forward
    assert outcome.new_span is None


def test_a_gone_document_or_a_gone_segment_without_its_quote_is_removed() -> None:
    gone_document = classify_anchor(
        old_segment_text=OLD, quote=QUOTE, new_segment_text=None, new_document_text=None
    )
    gone_segment = classify_anchor(
        old_segment_text=OLD, quote=QUOTE, new_segment_text=None, new_document_text="Nothing alike."
    )
    gone_whole_segment_anchor = classify_anchor(
        old_segment_text=OLD, quote=None, new_segment_text=None, new_document_text="Other."
    )

    assert gone_document.impact is AnchorImpact.REMOVED
    assert gone_segment.impact is AnchorImpact.REMOVED
    assert gone_whole_segment_anchor.impact is AnchorImpact.REMOVED
