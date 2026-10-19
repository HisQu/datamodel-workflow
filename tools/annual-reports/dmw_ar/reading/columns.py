"""Find the gutters between text columns on a page. Pure.

A **gutter** is a vertical strip at least `MINIMUM_GUTTER_WIDTH` wide that at most
`MAXIMUM_CROSSING_WORDS` words cross (a page-wide heading may). Gaps between table columns
look the same, so a strip counts as a gutter only if prose lies beside it: on its left
(back to the previous gutter) or on its right (up to the next candidate), at least
`MINIMUM_PROSE_LINES` lines of at least `PROSE_WORDS` words with few figures, making up
at least `MINIMUM_PROSE_SHARE` of that side's lines; and if the words just right of it
are mostly not figures (a table's number columns are); and if most rows left of it run
up to it (`FILLED_ROWS_SHARE` of rows end within `FILL_FRACTION` of that side's width), as
a column of text does and a table's label column does not. A column narrower than
`ASIDE_WIDTH_FRACTION` of the page is an aside column (margin notes).
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw_ar.layout.figures import is_figure

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw_ar.reading.lines import PositionedWord

MINIMUM_GUTTER_WIDTH: Final = 8.0
MAXIMUM_CROSSING_WORDS: Final = 2
MINIMUM_PROSE_LINES: Final = 8
MINIMUM_PROSE_SHARE: Final = 0.4
PROSE_WORDS: Final = 5
MAXIMUM_PROSE_FIGURE_SHARE: Final = 0.25
MINIMUM_TEXT_START_SHARE: Final = 0.6
FILL_FRACTION: Final = 0.2
FILLED_ROWS_SHARE: Final = 0.5
ASIDE_WIDTH_FRACTION: Final = 0.25
_ADJACENT_DISTANCE: Final = 20.0
_ROW_ROUNDING: Final = 2.0


@dataclass(frozen=True, slots=True)
class Gutter:
    x0: float
    x1: float


def find_gutters(words: Sequence[PositionedWord]) -> tuple[Gutter, ...]:
    if len(words) < MINIMUM_PROSE_LINES * PROSE_WORDS:
        return ()
    candidates = _empty_strips(words)
    gutters: list[Gutter] = []
    for index, candidate in enumerate(candidates):
        left_bound = gutters[-1].x1 if gutters else -math.inf
        right_bound = candidates[index + 1].x0 if index + 1 < len(candidates) else math.inf
        # By their centres, so the few words a strip lets cross it still count on a side.
        left = [word for word in words if left_bound <= _centre(word) < candidate.x0]
        right = [word for word in words if candidate.x1 < _centre(word) <= right_bound]
        if (
            (_is_prose(left) or _is_prose(right))
            and _starts_text(right, candidate)
            and _fills_to(left, candidate)
        ):
            gutters.append(candidate)
    return tuple(gutters)


def _centre(word: PositionedWord) -> float:
    return (word.x0 + word.x1) / 2


def _empty_strips(words: Sequence[PositionedWord]) -> list[Gutter]:
    start = math.floor(min(word.x0 for word in words))
    end = math.ceil(max(word.x1 for word in words))
    coverage = [0] * (end - start + 1)
    for word in words:
        first, last = math.floor(word.x0) - start, math.ceil(word.x1) - start
        for position in range(first, last):
            coverage[position] += 1
    strips: list[Gutter] = []
    run_start: int | None = None
    for position, count in enumerate(coverage):
        if count <= MAXIMUM_CROSSING_WORDS and position < len(coverage) - 1:
            run_start = position if run_start is None else run_start
            continue
        if run_start is not None and position - run_start >= MINIMUM_GUTTER_WIDTH and run_start > 0:
            strips.append(Gutter(start + run_start, start + position))
        run_start = None
    return strips


def _is_prose(words: Sequence[PositionedWord]) -> bool:
    rows: defaultdict[int, list[str]] = defaultdict(list)
    for word in words:
        rows[round(word.top / _ROW_ROUNDING)].append(word.text)
    if not rows:
        return False
    prose = sum(
        1
        for texts in rows.values()
        if len(texts) >= PROSE_WORDS
        and sum(1 for text in texts if is_figure(text)) <= MAXIMUM_PROSE_FIGURE_SHARE * len(texts)
    )
    return prose >= MINIMUM_PROSE_LINES and prose >= MINIMUM_PROSE_SHARE * len(rows)


def _fills_to(words: Sequence[PositionedWord], gutter: Gutter) -> bool:
    rows: defaultdict[int, float] = defaultdict(float)
    for word in words:
        key = round(word.top / _ROW_ROUNDING)
        rows[key] = max(rows[key], word.x1)
    if not rows:
        return False
    width = gutter.x0 - min(word.x0 for word in words)
    filled = sum(1 for right in rows.values() if gutter.x0 - right <= FILL_FRACTION * width)
    return filled >= FILLED_ROWS_SHARE * len(rows)


def _starts_text(words: Sequence[PositionedWord], gutter: Gutter) -> bool:
    adjacent = [word for word in words if word.x0 - gutter.x1 <= _ADJACENT_DISTANCE]
    if not adjacent:
        return False
    texts = sum(1 for word in adjacent if not is_figure(word.text))
    return texts >= MINIMUM_TEXT_START_SHARE * len(adjacent)
