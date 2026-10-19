"""Headings from the layout, where the outline does not reach deep enough. Pure; a guess.

Used only when the outline has fewer than `OUTLINE_DEPTH_WITHOUT_LAYOUT_HEADINGS` levels:
a deeper outline already marks the report's headings, and font guesses would only add
noise. A **heading style** differs from the body style, is not smaller, is larger or in
another font, is rare (at most `MAXIMUM_SHARE_OF_BODY` of the body's characters), and
comes in short runs of lines (on average at most `MAXIMUM_AVERAGE_RUN_LINES`), as headings
do and emphasised paragraphs do not. A heading is a run of up to three lines in a heading
style, with letters, starting with a capital or a digit, not ending in a comma, and not
the first line of a paragraph: a run whose last line spans the page's text width and runs
straight on into more text is left as text.

Levels go by font size. A style the bookmarks' own headings use keeps the bookmarks' most
common level (if below the parts). The sizes of the other styles that head at least
`MINIMUM_HEADINGS_FOR_A_LEVEL` headings take the levels below the outline's deepest,
largest first; without any outline, the largest starts the parts. A rarer style (a cover
title, a one-off display size) takes the level of the nearest such size.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw_ar.layout.headings import (
    MAXIMUM_HEADING_LEVEL,
    PART_LEVEL,
    Heading,
    HeadingSource,
)
from dmw_ar.layout.text import join_lines, normalise

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from dmw_ar.layout.styles import LineId, StyleStatistics
    from dmw_ar.reading.model import PageContent, PageLine, TextStyle

OUTLINE_DEPTH_WITHOUT_LAYOUT_HEADINGS: Final = 3
MAXIMUM_SHARE_OF_BODY: Final = 0.2
MAXIMUM_AVERAGE_RUN_LINES: Final = 2.5
MAXIMUM_HEADING_LINES: Final = 3
MAXIMUM_HEADING_CHARACTERS: Final = 200
MINIMUM_HEADINGS_FOR_A_LEVEL: Final = 3
FULL_WIDTH_FRACTION: Final = 0.85
_LARGER_BY_TENTHS: Final = 5


@dataclass(frozen=True, slots=True)
class LayoutHeadings:
    headings: tuple[Heading, ...]
    level_by_style: Mapping[TextStyle, int]
    """Every style that heads a heading, and the level its headings got."""


@dataclass(frozen=True, slots=True)
class _Run:
    page: PageContent
    line_indexes: tuple[int, ...]

    @property
    def style(self) -> TextStyle:
        return self.page.lines[self.line_indexes[0]].style


def detect_layout_headings(
    pages: Sequence[PageContent],
    statistics: StyleStatistics,
    excluded_lines: Collection[LineId],
    bookmark_headings: Sequence[Heading],
    outline_depth: int,
) -> LayoutHeadings:
    body = statistics.body_style
    if body is None or outline_depth >= OUTLINE_DEPTH_WITHOUT_LAYOUT_HEADINGS:
        return LayoutHeadings(headings=(), level_by_style={})
    run_lengths = _style_run_lengths(pages, statistics, excluded_lines)
    heading_styles = {
        style
        for style, characters in statistics.characters_by_style.items()
        if _is_heading_style(style, body, characters, statistics, run_lengths[style])
    }
    runs = [
        run
        for page in pages
        for run in _heading_runs(page, heading_styles, excluded_lines, statistics)
    ]
    level_by_style = _levels(Counter(run.style for run in runs), bookmark_headings, outline_depth)
    headings = tuple(_heading(run, level_by_style[run.style]) for run in runs)
    return LayoutHeadings(headings=headings, level_by_style=level_by_style)


def _is_heading_style(
    style: TextStyle,
    body: TextStyle,
    characters: int,
    statistics: StyleStatistics,
    run_lengths: Sequence[int],
) -> bool:
    if style == body or style.size_tenths < body.size_tenths:
        return False
    if style.size_tenths < body.size_tenths + _LARGER_BY_TENTHS and style.font == body.font:
        return False
    if characters > MAXIMUM_SHARE_OF_BODY * statistics.characters_by_style[body]:
        return False
    return bool(run_lengths) and sum(run_lengths) / len(run_lengths) <= MAXIMUM_AVERAGE_RUN_LINES


def _style_run_lengths(
    pages: Sequence[PageContent], statistics: StyleStatistics, excluded_lines: Collection[LineId]
) -> defaultdict[TextStyle, list[int]]:
    """For each style, the lengths in lines of its runs: consecutive lines of that style
    with no paragraph gap between them."""
    runs: defaultdict[TextStyle, list[int]] = defaultdict(list)
    for page in pages:
        previous: PageLine | None = None
        for index, line in enumerate(page.lines):
            if (page.page_number, index) in excluded_lines:
                previous = None
                continue
            if previous is not None and _continues_run(previous, line, statistics):
                runs[line.style][-1] += 1
            else:
                runs[line.style].append(1)
            previous = line
    return runs


def _continues_run(previous: PageLine, line: PageLine, statistics: StyleStatistics) -> bool:
    return previous.style == line.style and _close(previous, line, statistics)


def _close(previous: PageLine, line: PageLine, statistics: StyleStatistics) -> bool:
    return line.top - previous.bottom < statistics.paragraph_break_gap(line.style)


def _heading_runs(
    page: PageContent,
    heading_styles: Collection[TextStyle],
    excluded_lines: Collection[LineId],
    statistics: StyleStatistics,
) -> list[_Run]:
    free = [(page.page_number, index) not in excluded_lines for index in range(len(page.lines))]
    text_width = max((line.x1 for line in page.lines), default=0.0) - min(
        (line.x0 for line in page.lines), default=0.0
    )
    runs: list[_Run] = []
    current: list[int] = []

    def close_run() -> None:
        if current and not _is_paragraph_start(page, current[-1], free, text_width, statistics):
            runs.append(_Run(page, tuple(current)))
        current.clear()

    for index, line in enumerate(page.lines):
        if not (free[index] and _is_heading_line(line, heading_styles)):
            close_run()
            continue
        if current and not (
            len(current) < MAXIMUM_HEADING_LINES
            and index == current[-1] + 1
            and _continues_run(page.lines[current[-1]], line, statistics)
        ):
            close_run()
        current.append(index)
    close_run()
    return runs


def _is_paragraph_start(
    page: PageContent,
    last_index: int,
    free: Sequence[bool],
    text_width: float,
    statistics: StyleStatistics,
) -> bool:
    """Whether the run's last line spans the text width and runs on into the next line."""
    last = page.lines[last_index]
    following = last_index + 1
    return (
        last.x1 - last.x0 >= FULL_WIDTH_FRACTION * text_width
        and following < len(page.lines)
        and free[following]
        and _close(last, page.lines[following], statistics)
    )


def _is_heading_line(line: PageLine, heading_styles: Collection[TextStyle]) -> bool:
    if line.style not in heading_styles:
        return False
    text = line.text.strip()
    letters = sum(1 for character in text if character.isalpha())
    if letters < 2 or len(text) > MAXIMUM_HEADING_CHARACTERS or text.endswith(","):
        return False
    first = next((character for character in text if character.isalnum()), "")
    return first.isdigit() or first.isupper()


def _levels(
    runs_by_style: Counter[TextStyle], bookmark_headings: Sequence[Heading], outline_depth: int
) -> dict[TextStyle, int]:
    bookmark_levels: defaultdict[TextStyle, Counter[int]] = defaultdict(Counter)
    for heading in bookmark_headings:
        if heading.style is not None and heading.source is HeadingSource.BOOKMARK:
            bookmark_levels[heading.style][heading.level] += 1
    levels: dict[TextStyle, int] = {}
    for style in runs_by_style:
        counts = bookmark_levels.get(style)
        if counts:
            level = max(counts, key=lambda level: (counts[level], -level))
            if level > PART_LEVEL:
                levels[style] = level
    frequent_sizes = sorted(
        {
            style.size_tenths
            for style, count in runs_by_style.items()
            if style not in levels and count >= MINIMUM_HEADINGS_FOR_A_LEVEL
        },
        reverse=True,
    )
    next_level = max(outline_depth, max(levels.values(), default=0)) + 1
    level_by_size = {
        size: min(next_level + rank, MAXIMUM_HEADING_LEVEL)
        for rank, size in enumerate(frequent_sizes)
    }
    for style in runs_by_style:
        if style in levels:
            continue
        if not level_by_size:
            levels[style] = min(next_level, MAXIMUM_HEADING_LEVEL)
            continue
        nearest = min(level_by_size, key=lambda size: (abs(size - style.size_tenths), -size))
        levels[style] = level_by_size[nearest]
    return dict(sorted(levels.items()))


def _heading(run: _Run, level: int) -> Heading:
    lines = [run.page.lines[index] for index in run.line_indexes]
    text = lines[0].text
    for line in lines[1:]:
        text = join_lines(text, line.text).text
    return Heading(
        page_number=run.page.page_number,
        top=lines[0].top,
        level=level,
        text=normalise(text),
        source=HeadingSource.LAYOUT,
        line_indexes=run.line_indexes,
        style=lines[0].style,
    )
