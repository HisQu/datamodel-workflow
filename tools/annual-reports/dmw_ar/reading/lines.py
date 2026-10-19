"""Group a page's words into lines in reading order, and each line's words into cells. Pure.

A word joins a line when their vertical extents overlap by at least half the smaller
height, so superscripts and a label set beside a larger heading stay on their line. On a
page with columns (`columns.py`), a line is split at each gutter unless a word crosses it;
a line that crosses a gutter spans columns and starts a new band. Reading order: band by
band from the top; in each band the main columns left to right, then the aside columns,
each top to bottom.

Words closer than `TOUCHING_GAP_EM` are one word split by a change of font (`Functions`
and `,`), so they are joined without a space. Cells: a gap of at least
`ALWAYS_CELL_GAP_EM` separates cells. A gap of at least
`CELL_GAP_EM` does too, if it is also `CELL_GAP_TO_WORD_GAP_RATIO` times the line's
smallest gap: justified prose stretches every gap of a line alike (measured up to about
1 em in annual reports), a table row has narrow gaps inside cells and wide ones between.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING, Final

from dmw_ar.reading.columns import ASIDE_WIDTH_FRACTION, Gutter, find_gutters
from dmw_ar.reading.model import LineCell, PageLine, TextStyle

if TYPE_CHECKING:
    from collections.abc import Sequence

GUTTER_IGNORED_BAND: Final = 0.07
TOUCHING_GAP_EM: Final = 0.08
ALWAYS_CELL_GAP_EM: Final = 2.0
CELL_GAP_EM: Final = 1.0
CELL_GAP_TO_WORD_GAP_RATIO: Final = 2.5
LINE_OVERLAP_FRACTION: Final = 0.5
_SPANNING: Final = -1


@dataclass(frozen=True, slots=True)
class PositionedWord:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float
    style: TextStyle


@dataclass(frozen=True, slots=True)
class PageLines:
    lines: tuple[PageLine, ...]
    column_count: int


def build_lines(
    page_number: int, page_size: tuple[float, float], words: Sequence[PositionedWord]
) -> PageLines:
    """`page_size` is width and height. Gutters are looked for in the body of the page, not
    in the top and bottom `GUTTER_IGNORED_BAND`, where running headers and navigation bars
    cross every column."""
    if not words:
        return PageLines(lines=(), column_count=0)
    page_width, page_height = page_size
    body = [
        word
        for word in words
        if word.top > GUTTER_IGNORED_BAND * page_height
        and word.bottom < (1 - GUTTER_IGNORED_BAND) * page_height
    ]
    gutters = find_gutters(body)
    bounds = _column_bounds(gutters, words)
    aside_columns = {
        index
        for index, (x0, x1) in enumerate(bounds)
        if len(bounds) > 1 and x1 - x0 < ASIDE_WIDTH_FRACTION * page_width
    }
    placed: list[tuple[int, list[PositionedWord]]] = []
    for cluster in _vertical_clusters(words):
        placed.extend(_split_at_gutters(cluster, gutters))
    lines = _reading_order(page_number, placed, aside_columns)
    return PageLines(lines=lines, column_count=len(bounds))


def _vertical_clusters(words: Sequence[PositionedWord]) -> list[list[PositionedWord]]:
    clusters: list[list[PositionedWord]] = []
    for word in sorted(words, key=lambda word: (word.top, word.x0)):
        cluster = _cluster_for(word, clusters)
        if cluster is None:
            clusters.append([word])
        else:
            cluster.append(word)
    return clusters


def _cluster_for(
    word: PositionedWord, clusters: list[list[PositionedWord]]
) -> list[PositionedWord] | None:
    # Words come sorted by top, so only the most recent clusters can still overlap.
    for cluster in reversed(clusters[-3:]):
        top = min(member.top for member in cluster)
        bottom = max(member.bottom for member in cluster)
        overlap = min(bottom, word.bottom) - max(top, word.top)
        smaller_height = min(bottom - top, word.bottom - word.top)
        if smaller_height > 0 and overlap >= LINE_OVERLAP_FRACTION * smaller_height:
            return cluster
    return None


def _column_bounds(
    gutters: Sequence[Gutter], words: Sequence[PositionedWord]
) -> list[tuple[float, float]]:
    left = min(word.x0 for word in words)
    right = max(word.x1 for word in words)
    edges = [left, *(edge for gutter in gutters for edge in (gutter.x0, gutter.x1)), right]
    return [(edges[index], edges[index + 1]) for index in range(0, len(edges), 2)]


def _split_at_gutters(
    cluster: list[PositionedWord], gutters: Sequence[Gutter]
) -> list[tuple[int, list[PositionedWord]]]:
    """The cluster's words as lines, each with its column, or `_SPANNING` if a word crosses
    the middle of a gutter. A word reaching into a gutter belongs to its centre's column."""
    if not gutters:
        return [(0, cluster)]
    middles = [(gutter.x0 + gutter.x1) / 2 for gutter in gutters]
    if any(word.x0 < middle < word.x1 for word in cluster for middle in middles):
        return [(_SPANNING, cluster)]
    by_column: dict[int, list[PositionedWord]] = {}
    for word in cluster:
        centre = (word.x0 + word.x1) / 2
        column = sum(1 for middle in middles if centre >= middle)
        by_column.setdefault(column, []).append(word)
    return sorted(by_column.items())


def _reading_order(
    page_number: int, placed: list[tuple[int, list[PositionedWord]]], aside_columns: set[int]
) -> tuple[PageLine, ...]:
    ordered: list[PageLine] = []
    band: list[tuple[int, PageLine]] = []

    def close_band() -> None:
        band.sort(key=lambda item: (item[0] in aside_columns, item[0], item[1].top, item[1].x0))
        ordered.extend(line for _, line in band)
        band.clear()

    placed_lines = [
        (column, _page_line(page_number, words, aside=column in aside_columns))
        for column, words in placed
    ]
    for column, line in sorted(placed_lines, key=lambda item: (round(item[1].top, 1), item[1].x0)):
        if column == _SPANNING:
            close_band()
            ordered.append(line)
        else:
            band.append((column, line))
    close_band()
    return tuple(ordered)


def _page_line(page_number: int, words: list[PositionedWord], *, aside: bool) -> PageLine:
    ordered = sorted(words, key=lambda word: word.x0)
    return PageLine(
        page_number=page_number,
        top=min(word.top for word in ordered),
        bottom=max(word.bottom for word in ordered),
        x0=ordered[0].x0,
        x1=max(word.x1 for word in ordered),
        cells=_cells(ordered),
        style=_dominant_style(ordered),
        aside=aside,
    )


def _cells(words: Sequence[PositionedWord]) -> tuple[LineCell, ...]:
    gaps = [current.x0 - previous.x1 for previous, current in pairwise(words)]
    smallest_gap = max(min(gaps, default=0.0), 0.0)
    cells: list[LineCell] = []
    cell_words = [words[0]]
    for word, gap in zip(words[1:], gaps, strict=True):
        em = max(cell_words[-1].style.size, 1.0)
        separates = gap >= ALWAYS_CELL_GAP_EM * em or (
            gap >= CELL_GAP_EM * em and gap >= CELL_GAP_TO_WORD_GAP_RATIO * smallest_gap
        )
        if separates:
            cells.append(_cell(cell_words))
            cell_words = []
        cell_words.append(word)
    cells.append(_cell(cell_words))
    return tuple(cells)


def _cell(words: Sequence[PositionedWord]) -> LineCell:
    text = words[0].text
    for previous, word in pairwise(words):
        touching = word.x0 - previous.x1 < TOUCHING_GAP_EM * max(previous.style.size, 1.0)
        text += word.text if touching else f" {word.text}"
    return LineCell(x0=words[0].x0, x1=max(word.x1 for word in words), text=text)


def _dominant_style(words: Sequence[PositionedWord]) -> TextStyle:
    characters: Counter[TextStyle] = Counter()
    for word in words:
        characters[word.style] += len(word.text)
    # Ties go to the larger style, so they do not depend on word order.
    return max(characters, key=lambda style: (characters[style], style))
