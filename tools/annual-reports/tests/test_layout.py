"""Columns, cells and tables from positioned words, without PDFs."""

from __future__ import annotations

from typing import Final

from dmw_ar.layout.tables import find_tables
from dmw_ar.reading.lines import PositionedWord, build_lines
from dmw_ar.reading.model import PageContent, TextStyle

BODY: Final = TextStyle(size_tenths=90, font="Body")
WORD_GAP: Final = 2.5
CHARACTER_WIDTH: Final = 4.5


def _words(text: str, x: float, top: float) -> list[PositionedWord]:
    words = []
    for part in text.split():
        width = CHARACTER_WIDTH * len(part)
        words.append(PositionedWord(part, x, x + width, top, top + 9, BODY))
        x += width + WORD_GAP
    return words


def _right_aligned(text: str, right: float, top: float) -> PositionedWord:
    width = CHARACTER_WIDTH * len(text)
    return PositionedWord(text, right - width, right, top, top + 9, BODY)


def _page(words: list[PositionedWord]) -> PageContent:
    built = build_lines(1, (595, 842), words)
    return PageContent(1, 595, 842, built.lines, None, built.column_count, 0, 0)


def test_two_prose_columns_are_read_one_after_the_other() -> None:
    left = "Links steht ein Absatz mit vielen gewöhnlichen Wörtern hier"
    right = "rechts steht ein zweiter Absatz mit anderen Wörtern dort"
    words = []
    for row in range(10):
        words += _words(left, 50, 100 + 12 * row)
        words += _words(right, 320, 100 + 12 * row)
    built = build_lines(1, (595, 842), words)
    assert built.column_count == 2
    texts = [line.text for line in built.lines]
    assert texts[:10] == [left] * 10
    assert texts[10:] == [right] * 10


def test_a_table_keeps_its_cells_in_columns_with_empty_cells() -> None:
    rows = [("in Mio. €", "2025", "2024"), ("Goodwill", "1.234", "1.100"), ("Software", "", "420")]
    words = []
    for index, (label, current, previous) in enumerate(rows):
        top = 100 + 12 * index
        words += _words(label, 50, top)
        words += [
            _right_aligned(text, edge, top)
            for text, edge in ((current, 400), (previous, 500))
            if text
        ]
    [table] = find_tables(_page(words))
    assert table.rows == (
        ("in Mio. €", "2025", "2024"),
        ("Goodwill", "1.234", "1.100"),
        ("Software", "", "420"),
    )
    assert table.header_rows == 1


def test_justified_prose_with_wide_gaps_is_not_a_table() -> None:
    words = []
    for row in range(4):
        x = 50.0
        for part in ("Im", "Jahr", "2025", "stieg", "der", "Umsatz", "um", "12", "Prozent"):
            width = CHARACTER_WIDTH * len(part)
            words.append(PositionedWord(part, x, x + width, 100 + 12 * row, 109 + 12 * row, BODY))
            x += width + 10.0
    assert find_tables(_page(words)) == ()


def test_a_text_table_needs_aligned_second_cells() -> None:
    words = []
    for index, (term, meaning) in enumerate(
        (
            ("Herbizide", "gegen Unkräuter"),
            ("Fungizide", "gegen Pilzbefall"),
            ("Insektizide", "gegen Insekten"),
        )
    ):
        words += _words(term, 50, 100 + 12 * index)
        words += _words(meaning, 250, 100 + 12 * index)
    [table] = find_tables(_page(words))
    assert table.rows[0] == ("Herbizide", "gegen Unkräuter")
    assert table.header_rows == 0
