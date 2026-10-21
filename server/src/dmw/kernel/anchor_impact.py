"""What a source change does to an anchor: the pure rule of the impact report (Q-115 (b),
M3-3).

An anchor is where a result, an annotation or an example rests: a segment of an old
document version and, if it names a span, the quoted text. Given what the new corpus
version holds at that place, an anchor is one of four things:

- `unchanged`: the segment's text is the same (a shifted span with equal text counts).
- `moved`: the segment changed or went, but the quote is found exactly once in the new
  segment (or, if the segment is gone, in the new document). A curator can carry it
  forward as a proposed revision in one bulk decision.
- `changed`: the segment is there with other text, and the quote is not found exactly once,
  or the anchor has no quote. A person re-reviews it, re-runs it or withdraws it.
- `removed`: the document is gone, or the segment is gone and the quote is nowhere.

The function reads no repository and no clock; callers supply texts.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AnchorImpact(StrEnum):
    UNCHANGED = "unchanged"
    MOVED = "moved"
    CHANGED = "changed"
    REMOVED = "removed"

    @property
    def carries_forward(self) -> bool:
        """Whether one bulk decision may carry the anchor to the new version."""
        return self in {AnchorImpact.UNCHANGED, AnchorImpact.MOVED}


@dataclass(frozen=True, slots=True)
class AnchorOutcome:
    impact: AnchorImpact
    new_span: tuple[int, int] | None = None
    """For `moved`: where the quote sits in the text it was found in (the new segment, or
    the new document when the segment is gone)."""


def classify_anchor(
    *,
    old_segment_text: str,
    quote: str | None,
    new_segment_text: str | None,
    new_document_text: str | None,
) -> AnchorOutcome:
    """Classify one anchor.

    `new_segment_text` is `None` when the new document has no segment at the old path;
    `new_document_text` is `None` when the document is gone from the new version."""
    if new_document_text is None:
        return AnchorOutcome(AnchorImpact.REMOVED)
    if new_segment_text == old_segment_text:
        return AnchorOutcome(AnchorImpact.UNCHANGED)
    span = None
    if quote:
        searched = new_segment_text if new_segment_text is not None else new_document_text
        span = _only_occurrence(searched, quote)
    if span is not None:
        return AnchorOutcome(AnchorImpact.MOVED, span)
    nowhere = new_segment_text is None and (not quote or quote not in new_document_text)
    return AnchorOutcome(AnchorImpact.REMOVED if nowhere else AnchorImpact.CHANGED)


def _only_occurrence(text: str, quote: str) -> tuple[int, int] | None:
    first = text.find(quote)
    if first < 0 or text.find(quote, first + 1) >= 0:
        return None
    return first, first + len(quote)
