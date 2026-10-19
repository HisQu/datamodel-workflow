"""Page furniture: running headers, navigation bars, footers and page numbers. Pure.

A row of lines in the top or bottom band (`header_footer_band` of the page height; lines
at the same height, as column splitting may cut a running header in two) is furniture if
its text, with digits replaced, in the same font size, recurs in a band on at least
`repeat_minimum_pages` pages, or if it holds no letters (a page number). Repetition is
counted in pages, not as a share of all pages, because running headers often name the
part (ingestion IN-4 suggests 30 % of pages; a part's header repeats on fewer, see
README.md). The font size keeps a part's title, set large at the top of its first page,
apart from the small running header that repeats it.

Furniture is left out of the text; every distinct text removed is reported. A page
number found there (a number alone, which wins, or one ending a running line) is kept as
the page's printed number, for PDFs without page labels.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw_ar.reading.model import PageContent, PageLine

_DIGITS: Final = re.compile(r"\d+")
_WHITESPACE: Final = re.compile(r"\s+")
_PAGE_NUMBER: Final = re.compile(r"(?:^|\s)(\d{1,3})$")
"""At most three digits, so a running header ending in the year is not read as one."""


@dataclass(frozen=True, slots=True)
class FurnitureRemoval:
    pages: tuple[PageContent, ...]
    """The pages without their furniture lines."""
    removed_texts: dict[str, int]
    """Each removed text (digits as `#`) and on how many pages it was removed."""
    removed_line_count: int
    printed_page_numbers: dict[int, str]
    """Page number → the number printed in its furniture, where one was found."""


def remove_page_furniture(
    pages: Sequence[PageContent], band: float, minimum_repeats: int
) -> FurnitureRemoval:
    rows_by_page = [_band_rows(page, band) for page in pages]
    pages_by_key: Counter[tuple[str, int]] = Counter()
    for rows in rows_by_page:
        pages_by_key.update({key for key, _ in rows.values()})
    removed_texts: Counter[str] = Counter()
    kept_pages: list[PageContent] = []
    printed: dict[int, str] = {}
    removed_line_count = 0
    for page, rows in zip(pages, rows_by_page, strict=True):
        kept_lines: list[PageLine] = []
        removed_on_page: set[str] = set()
        for index, line in enumerate(page.lines):
            row = rows.get(index)
            if row is not None and (
                pages_by_key[row[0]] >= minimum_repeats
                or not any(character.isalpha() for character in row[0][0])
            ):
                removed_on_page.add(row[0][0])
                removed_line_count += 1
                number = _PAGE_NUMBER.search(row[1])
                if number is not None and number.group(0).strip() == row[1].strip():
                    printed[page.page_number] = number.group(1)
                elif number is not None:
                    printed.setdefault(page.page_number, number.group(1))
            else:
                kept_lines.append(line)
        removed_texts.update(removed_on_page)
        kept_pages.append(replace(page, lines=tuple(kept_lines)))
    return FurnitureRemoval(
        pages=tuple(kept_pages),
        removed_texts=dict(sorted(removed_texts.items())),
        removed_line_count=removed_line_count,
        printed_page_numbers=printed,
    )


def _band_rows(page: PageContent, band: float) -> dict[int, tuple[tuple[str, int], str]]:
    """For each line in a band: the key of its row (its text with digits as `#`, and the
    row's font size) and the row's text."""
    rows: dict[float, list[int]] = {}
    for index, line in enumerate(page.lines):
        if line.top <= page.height * band or line.bottom >= page.height * (1 - band):
            rows.setdefault(round(line.top), []).append(index)
    keyed: dict[int, tuple[tuple[str, int], str]] = {}
    for indexes in rows.values():
        members = sorted((page.lines[index] for index in indexes), key=lambda line: line.x0)
        text = " ".join(line.text for line in members).strip()
        key = (
            _WHITESPACE.sub(" ", _DIGITS.sub("#", text)).casefold(),
            max(line.style.size_tenths for line in members),
        )
        keyed.update(dict.fromkeys(indexes, (key, text)))
    return keyed
