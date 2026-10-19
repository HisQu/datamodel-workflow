"""From a report's pages to its blocks in reading order, with every finding on the way. Pure.

    pages ─ furniture removed ─ tables found ─ bookmarks matched to their headings
          ─ headings from fonts (shallow outlines only) ─ blocks assembled

Each step is a module of this package; this module runs them in order and turns what they
report into findings.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import pairwise
from typing import TYPE_CHECKING, Final

from dmw_ar.findings import Finding, FindingCode
from dmw_ar.layout.blocks import BlockKind, assemble_blocks
from dmw_ar.layout.bookmarks import match_bookmarks
from dmw_ar.layout.figures import is_figure
from dmw_ar.layout.furniture import remove_page_furniture
from dmw_ar.layout.headings import Heading, HeadingSource
from dmw_ar.layout.layout_headings import detect_layout_headings
from dmw_ar.layout.styles import style_statistics
from dmw_ar.layout.tables import find_tables

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw_ar.layout.blocks import Block
    from dmw_ar.layout.bookmarks import BookmarkMatching
    from dmw_ar.layout.styles import LineId
    from dmw_ar.layout.tables import DetectedTable
    from dmw_ar.output import JsonValue
    from dmw_ar.reading.model import PageContent, ReportContent, TextStyle
    from dmw_ar.reports import ReportSource

UNMAPPED_MARKS: Final = ("(cid:", "�")
UNMAPPED_SHARE: Final = 0.01
CHART_FRAGMENTS_PER_PAGE: Final = 12
_CHART_FRAGMENT_WORDS: Final = 3
_LISTED_EXAMPLES: Final = 12
_LISTED_FURNITURE_TEXTS: Final = 40


@dataclass(slots=True)
class LaidOutReport:
    blocks: tuple[Block, ...]
    printed_labels: dict[int, str]
    """Page number → printed page number, from page labels or else the page's footer."""
    findings: list[Finding] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)


def lay_out_report(source: ReportSource, content: ReportContent) -> LaidOutReport:
    report_id = source.id
    settings = source.settings
    findings = _page_findings(report_id, content.pages)
    findings.extend(_language_findings(source, content))

    furniture = remove_page_furniture(
        content.pages, settings.header_footer_band, settings.repeat_minimum_pages
    )
    pages = furniture.pages
    if furniture.removed_texts:
        listed = sorted(furniture.removed_texts.items(), key=lambda item: (-item[1], item[0]))
        detail: dict[str, JsonValue] = {
            "lines_removed": furniture.removed_line_count,
            "distinct_texts": len(listed),
            "pages_by_text": dict(listed[:_LISTED_FURNITURE_TEXTS]),
        }
        findings.append(Finding(FindingCode.PAGE_FURNITURE_REMOVED, report_id, detail=detail))

    tables_by_page = {page.page_number: find_tables(page) for page in pages}
    table_lines: set[LineId] = {
        (table.page_number, index)
        for tables in tables_by_page.values()
        for table in tables
        for index in table.line_indexes
    }
    findings.extend(_chart_findings(report_id, pages, table_lines))
    bookmarks = match_bookmarks(
        {page.page_number: page for page in pages}, content.outline, table_lines
    )
    findings.extend(_bookmark_findings(report_id, bookmarks))
    outline_depth = max(
        (entry.level for entry in content.outline if entry.page_number is not None), default=0
    )
    if outline_depth == 0:
        detail = {"has_outline": content.has_outline}
        findings.append(Finding(FindingCode.OUTLINE_MISSING, report_id, detail=detail))

    statistics = style_statistics(pages, table_lines)
    heading_lines = {
        (heading.page_number, index)
        for heading in bookmarks.headings
        for index in heading.line_indexes
    }
    layout = detect_layout_headings(
        pages, statistics, table_lines | heading_lines, bookmarks.headings, outline_depth
    )
    if layout.headings:
        findings.append(_layout_heading_finding(report_id, layout.headings, layout.level_by_style))

    headings_by_page: defaultdict[int, list[Heading]] = defaultdict(list)
    for heading in (*bookmarks.headings, *layout.headings):
        headings_by_page[heading.page_number].append(heading)
    assembled = assemble_blocks(
        pages, tables_by_page, headings_by_page, statistics, settings.hyphenation_keep_before
    )
    blocks = assembled.blocks
    if assembled.pipes_in_cells:
        detail = {"pipes": assembled.pipes_in_cells}
        findings.append(Finding(FindingCode.PIPE_IN_CELL, report_id, detail=detail))
    findings.extend(_table_findings(report_id, blocks))

    printed_labels = dict(furniture.printed_page_numbers)
    printed_labels.update({page.page_number: page.label for page in content.pages if page.label})
    counts = {
        "pages": content.page_count,
        "bookmarks": len(content.outline),
        "outline_depth": outline_depth,
        "tables": sum(1 for block in blocks if block.kind is BlockKind.TABLE),
        "headings_from_bookmarks": _count_headings(blocks, HeadingSource.BOOKMARK),
        "headings_from_bookmark_titles": _count_headings(blocks, HeadingSource.BOOKMARK_TITLE),
        "headings_from_layout": _count_headings(blocks, HeadingSource.LAYOUT),
        "furniture_lines_removed": furniture.removed_line_count,
        "hyphen_joins": assembled.dehyphenated_line_breaks,
        "multi_column_pages": sum(1 for page in content.pages if page.column_count > 1),
    }
    return LaidOutReport(blocks, printed_labels, findings, counts)


def _count_headings(blocks: Sequence[Block], source: HeadingSource) -> int:
    return sum(1 for block in blocks if block.heading_source is source)


def _page_findings(report_id: str, pages: Sequence[PageContent]) -> list[Finding]:
    findings: list[Finding] = []
    rotated: list[PageContent] = []
    columns: list[int] = []
    for page in pages:
        if page.unreadable_reason is not None:
            detail: dict[str, JsonValue] = {"reason": page.unreadable_reason}
            findings.append(
                Finding(FindingCode.PAGE_UNREADABLE, report_id, (page.page_number,), detail)
            )
        elif not page.lines:
            detail = {"images": page.image_count, "ocr_needed": page.image_count > 0}
            findings.append(
                Finding(FindingCode.PAGE_WITHOUT_TEXT, report_id, (page.page_number,), detail)
            )
        if page.rotated_characters:
            rotated.append(page)
        if page.column_count > 1:
            columns.append(page.page_number)
        characters = sum(len(line.text) for line in page.lines)
        unmapped = sum(line.text.count(mark) for line in page.lines for mark in UNMAPPED_MARKS)
        if characters and unmapped > UNMAPPED_SHARE * characters:
            detail = {"unmapped": unmapped, "characters": characters}
            findings.append(
                Finding(FindingCode.UNMAPPED_GLYPHS, report_id, (page.page_number,), detail)
            )
    if rotated:
        detail = {"characters": sum(page.rotated_characters for page in rotated)}
        pages_concerned = tuple(page.page_number for page in rotated)
        findings.append(
            Finding(FindingCode.ROTATED_TEXT_LEFT_OUT, report_id, pages_concerned, detail)
        )
    if columns:
        findings.append(Finding(FindingCode.COLUMNS_DETECTED, report_id, tuple(columns)))
    return findings


def _language_findings(source: ReportSource, content: ReportContent) -> list[Finding]:
    tag = content.language_tag
    if tag is None or tag.split("-", 1)[0].casefold() == source.language:
        return []
    detail: dict[str, JsonValue] = {"pdf_language_tag": tag, "language": source.language}
    return [Finding(FindingCode.LANGUAGE_TAG_DIFFERS, source.id, detail=detail)]


def _chart_findings(
    report_id: str, pages: Sequence[PageContent], table_lines: set[LineId]
) -> list[Finding]:
    suspected: list[int] = []
    for page in pages:
        fragments = 0
        for index, line in enumerate(page.lines):
            words = line.text.split()
            if (page.page_number, index) in table_lines or len(words) > _CHART_FRAGMENT_WORDS:
                continue
            if any(is_figure(word) for word in words):
                fragments += 1
        if fragments >= CHART_FRAGMENTS_PER_PAGE:
            suspected.append(page.page_number)
    if not suspected:
        return []
    return [Finding(FindingCode.CHART_TEXT_SUSPECTED, report_id, tuple(suspected))]


def _bookmark_findings(report_id: str, bookmarks: BookmarkMatching) -> list[Finding]:
    findings = [
        Finding(
            FindingCode.HEADING_NOT_FOUND_ON_START_PAGE,
            report_id,
            () if entry.page_number is None else (entry.page_number,),
            {"title": entry.title, "level": entry.level},
        )
        for entry in bookmarks.not_found
    ]
    findings.extend(
        Finding(FindingCode.OUTLINE_PAGE_OUT_OF_RANGE, report_id, detail={"title": entry.title})
        for entry in bookmarks.without_page
    )
    shared = bookmarks.taken_by_earlier_bookmark
    if shared:
        detail: dict[str, JsonValue] = {
            "bookmarks": len(shared),
            "titles": [entry.title for entry in shared[:_LISTED_EXAMPLES]],
        }
        pages = tuple(sorted({entry.page_number for entry in shared if entry.page_number}))
        findings.append(Finding(FindingCode.BOOKMARKS_SHARE_A_HEADING, report_id, pages, detail))
    return findings


def _table_findings(report_id: str, blocks: Sequence[Block]) -> list[Finding]:
    tables: list[DetectedTable] = [block.table for block in blocks if block.table is not None]
    findings: list[Finding] = []
    ragged = [table for table in tables if table.merged_cells]
    if ragged:
        detail: dict[str, JsonValue] = {
            "tables": len(ragged),
            "cells_joined": sum(table.merged_cells for table in ragged),
        }
        pages = tuple(sorted({table.page_number for table in ragged}))
        findings.append(Finding(FindingCode.TABLE_RAGGED_ROWS, report_id, pages, detail))
    continued = [
        current.page_number
        for block, following in pairwise(blocks)
        if (current := block.table) is not None
        and (next_table := following.table) is not None
        and next_table.page_number == current.page_number + 1
        and len(next_table.rows[0]) == len(current.rows[0])
    ]
    if continued:
        findings.append(
            Finding(FindingCode.TABLE_CONTINUES_ON_NEXT_PAGE, report_id, tuple(continued))
        )
    return findings


def _layout_heading_finding(
    report_id: str, headings: Sequence[Heading], level_by_style: Mapping[TextStyle, int]
) -> Finding:
    step = max(1, len(headings) // _LISTED_EXAMPLES)
    detail: dict[str, JsonValue] = {
        "headings": len(headings),
        "level_by_style": {style.label(): level for style, level in level_by_style.items()},
        "examples": [
            f"p. {heading.page_number}, level {heading.level}: {heading.text}"
            for heading in headings[::step][:_LISTED_EXAMPLES]
        ],
    }
    return Finding(FindingCode.HEADINGS_FROM_LAYOUT, report_id, detail=detail)
