"""Statistics of a report's text styles: its body style, and each style's line spacing. Pure.

The body style is the style with the most characters outside tables. A style's line gap
is the most common gap between two consecutive lines of that style on one page, rounded
to half a point: the gap inside a paragraph. A gap clearly wider starts a new paragraph.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from dmw_ar.reading.model import PageContent, PageLine, TextStyle

PARAGRAPH_GAP_EXTRA_EM: Final = 0.35
"""How much wider than the usual line gap, in em, a gap must be to start a paragraph."""
_GAP_ROUNDING: Final = 0.5


@dataclass(frozen=True, slots=True)
class StyleStatistics:
    body_style: TextStyle | None
    """`None` if the report has no text outside tables."""
    characters_by_style: Mapping[TextStyle, int]
    line_gap_by_style: Mapping[TextStyle, float]

    def paragraph_break_gap(self, style: TextStyle) -> float:
        """The smallest gap between two lines of `style` that starts a new paragraph."""
        line_gap = self.line_gap_by_style.get(style)
        if line_gap is None and self.body_style is not None:
            line_gap = self.line_gap_by_style.get(self.body_style)
        return (line_gap if line_gap is not None else 0.25 * style.size) + (
            PARAGRAPH_GAP_EXTRA_EM * style.size
        )


type LineId = tuple[int, int]
"""A line by its page number and its index in that page's lines."""


def style_statistics(
    pages: Sequence[PageContent], excluded_lines: Collection[LineId]
) -> StyleStatistics:
    characters: Counter[TextStyle] = Counter()
    gaps: defaultdict[TextStyle, Counter[float]] = defaultdict(Counter)
    for page in pages:
        previous: PageLine | None = None
        for index, line in enumerate(page.lines):
            if (page.page_number, index) in excluded_lines:
                previous = None
                continue
            characters[line.style] += len(line.text)
            if previous is not None and previous.style == line.style:
                gap = line.top - previous.bottom
                if gap >= 0:
                    gaps[line.style][round(gap / _GAP_ROUNDING) * _GAP_ROUNDING] += 1
            previous = line
    body_style = (
        max(characters, key=lambda style: (characters[style], style)) if characters else None
    )
    return StyleStatistics(
        body_style=body_style,
        characters_by_style=dict(characters),
        line_gap_by_style={
            style: max(counts, key=lambda gap: (counts[gap], -gap))
            for style, counts in gaps.items()
        },
    )
