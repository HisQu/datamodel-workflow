"""Headings: where the report's structure starts a part or a section. Pure data."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from dmw_ar.reading.model import TextStyle

PART_LEVEL: Final = 1
"""Level of the headings that start a part: the outline's top-level bookmarks."""
MAXIMUM_HEADING_LEVEL: Final = 6
"""Deeper outline levels are written at this level (`######`)."""


class HeadingSource(StrEnum):
    BOOKMARK = "bookmark"
    """A bookmark of the PDF's outline, found as a line on the page it points at."""
    BOOKMARK_TITLE = "bookmark_title"
    """A bookmark not found on its page: its title is written where it points."""
    LAYOUT = "layout"
    """A line whose font marks it as a heading: a guess."""
    REPORT_TITLE = "report_title"
    """The report's title from reports.toml, heading the front matter."""


@dataclass(frozen=True, slots=True)
class Heading:
    page_number: int
    top: float
    level: int
    text: str
    source: HeadingSource
    line_indexes: tuple[int, ...]
    """The page's lines that are this heading; empty for `BOOKMARK_TITLE`."""
    style: TextStyle | None
    outline_orders: tuple[int, ...] = ()
    """The bookmarks (by outline order) whose heading this is: several when a part and
    its first chapter point at the same line."""
