"""Find each bookmark's heading on the page it points at. Pure.

Titles and lines are compared by `matching_key` (letters and digits, case-folded), so soft
hyphens, non-breaking spaces and punctuation do not matter. A line matches a bookmark if
their keys are equal; or if it is at the bookmark's target position and its key begins
the title's (a heading set over several lines, or a title that carries a footnote's text)
or the title's begins its key (a heading with a footnote marker); or, anywhere on the
page, if its key begins the title's and is at least half as long. A heading set over
several lines takes the following lines while they continue the title.

Bookmarks are taken in outline order. A bookmark whose line an earlier bookmark took shares
that heading (a part and its first chapter often point at one line). A bookmark whose line
is not found keeps its title as the heading, at its target position; one without a
resolvable page is left out. Both are reported.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from dmw_ar.layout.headings import MAXIMUM_HEADING_LEVEL, Heading, HeadingSource
from dmw_ar.layout.text import join_lines, matching_key, normalise

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from dmw_ar.layout.styles import LineId
    from dmw_ar.reading.model import OutlineEntry, PageContent, PageLine

TARGET_TOLERANCE: Final = 30.0
"""How far, in points, a line's top may be from a bookmark's target and count as there."""
MINIMUM_PARTIAL_KEY_LENGTH: Final = 4
MAXIMUM_HEADING_LINES: Final = 3
_LINES_SEARCHED_FROM_TARGET: Final = 15


@dataclass(frozen=True, slots=True)
class BookmarkMatching:
    headings: tuple[Heading, ...]
    not_found: tuple[OutlineEntry, ...]
    without_page: tuple[OutlineEntry, ...]
    taken_by_earlier_bookmark: tuple[OutlineEntry, ...]


def match_bookmarks(
    pages_by_number: Mapping[int, PageContent],
    outline: Sequence[OutlineEntry],
    excluded_lines: Collection[LineId],
) -> BookmarkMatching:
    headings: list[Heading] = []
    not_found: list[OutlineEntry] = []
    without_page: list[OutlineEntry] = []
    taken_by_earlier: list[OutlineEntry] = []
    heading_by_line: dict[LineId, int] = {}
    for entry in outline:
        page = None if entry.page_number is None else pages_by_number.get(entry.page_number)
        if page is None:
            without_page.append(entry)
            continue
        free = [
            index
            for index in range(len(page.lines))
            if (page.page_number, index) not in excluded_lines
        ]
        untaken = [index for index in free if (page.page_number, index) not in heading_by_line]
        found = _find_heading_lines(page, entry, untaken)
        shared = None if found is not None else _find_heading_lines(page, entry, free)
        if shared is not None:
            position = heading_by_line[(page.page_number, shared[0])]
            earlier = headings[position]
            headings[position] = replace(
                earlier, outline_orders=(*earlier.outline_orders, entry.order)
            )
            taken_by_earlier.append(entry)
            continue
        level = min(entry.level, MAXIMUM_HEADING_LEVEL)
        if found is None:
            not_found.append(entry)
            title = " ".join(normalise(entry.title).split())
            if not title:
                continue
            headings.append(
                Heading(
                    page_number=page.page_number,
                    top=entry.top if entry.top is not None else 0.0,
                    level=level,
                    text=title,
                    source=HeadingSource.BOOKMARK_TITLE,
                    line_indexes=(),
                    style=None,
                    outline_orders=(entry.order,),
                )
            )
            continue
        heading_by_line.update({(page.page_number, index): len(headings) for index in found})
        lines = [page.lines[index] for index in found]
        headings.append(
            Heading(
                page_number=page.page_number,
                top=lines[0].top,
                level=level,
                text=_heading_text(lines),
                source=HeadingSource.BOOKMARK,
                line_indexes=found,
                style=lines[0].style,
                outline_orders=(entry.order,),
            )
        )
    return BookmarkMatching(
        headings=tuple(headings),
        not_found=tuple(not_found),
        without_page=tuple(without_page),
        taken_by_earlier_bookmark=tuple(taken_by_earlier),
    )


def _find_heading_lines(
    page: PageContent, entry: OutlineEntry, candidates: Sequence[int]
) -> tuple[int, ...] | None:
    title_key = matching_key(entry.title)
    if not title_key:
        return None
    if entry.top is not None:
        target = entry.top
        from_target = [i for i in candidates if page.lines[i].bottom >= target - TARGET_TOLERANCE]
        for index in from_target[:_LINES_SEARCHED_FROM_TARGET]:
            at_target = abs(page.lines[index].top - target) <= TARGET_TOLERANCE
            if _matches(matching_key(page.lines[index].text), title_key, at_target=at_target):
                return _with_continuation_lines(page, index, candidates, title_key)
    for index in candidates:
        if _matches(matching_key(page.lines[index].text), title_key, at_target=False):
            return _with_continuation_lines(page, index, candidates, title_key)
    return None


def _matches(line_key: str, title_key: str, *, at_target: bool) -> bool:
    if not line_key:
        return False
    if line_key == title_key:
        return True
    if title_key.startswith(line_key) and len(line_key) >= MINIMUM_PARTIAL_KEY_LENGTH:
        return at_target or 2 * len(line_key) >= len(title_key)
    return (
        at_target
        and line_key.startswith(title_key)
        and len(title_key) >= MINIMUM_PARTIAL_KEY_LENGTH
    )


def _with_continuation_lines(
    page: PageContent, first: int, candidates: Sequence[int], title_key: str
) -> tuple[int, ...]:
    found = [first]
    key = matching_key(page.lines[first].text)
    following = first + 1
    while (
        len(found) < MAXIMUM_HEADING_LINES
        and key != title_key
        and following in candidates
        and page.lines[following].style == page.lines[first].style
    ):
        extended = key + matching_key(page.lines[following].text)
        if not title_key.startswith(extended):
            break
        found.append(following)
        key = extended
        following += 1
    return tuple(found)


def _heading_text(lines: Sequence[PageLine]) -> str:
    text = lines[0].text
    for line in lines[1:]:
        text = join_lines(text, line.text).text
    return normalise(text)
