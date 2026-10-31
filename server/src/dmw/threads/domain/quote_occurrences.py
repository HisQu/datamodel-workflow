"""Where a quote occurs in a text, counted as agents name a span: a quote and its occurrence
number, never offsets (W-6, mcp-endpoint.md `submit_annotations`). Pure.

Anchoring turns an agent's (quote, occurrence) into offsets (`nth_occurrence`), and says
how many there are when the number is too high (`occurrence_count`); a talk names a
reviewed mark the same way back (`occurrence_at`, F105).
"""

from __future__ import annotations


def nth_occurrence(text: str, quote: str, occurrence: int) -> int | None:
    position = -1
    for _ in range(occurrence):
        position = text.find(quote, position + 1)
        if position < 0:
            return None
    return position


def occurrence_count(text: str, quote: str) -> int:
    """How many occurrences of `quote` `text` holds, as `nth_occurrence` counts them."""
    count, found = 0, text.find(quote)
    while found >= 0:
        count += 1
        found = text.find(quote, found + 1)
    return count


def occurrence_at(text: str, quote: str, position: int) -> int | None:
    """Which occurrence of `quote` in `text` starts at `position`, as `nth_occurrence`
    counts them; `None` when it does not start there."""
    if text.find(quote, position) != position:
        return None
    count, found = 0, text.find(quote)
    while 0 <= found <= position:
        count += 1
        found = text.find(quote, found + 1)
    return count
