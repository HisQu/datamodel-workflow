"""Segment boundary patterns, run by RE2 in linear time (D-6, Q-32).

Patterns are user input. Python's `re` backtracks and has no timeout, so one bad pattern
such as `(a+)+$` could hang the server. RE2 never backtracks: matching takes time linear in
the text, for every pattern. The price is RE2's syntax: no lookarounds and no
backreferences. A pattern marks where a child starts with the named group `start`
instead of a lookahead: `(?m)(?:^|; )(?P<start>\\S)` starts a child at the first
non-space character of each line and after each "; ".

This is the only module that imports `re2`, so the engine can be swapped here (NFR-12).
Matching works on the document's UTF-8 bytes, encoded once per document; offsets come
back in Unicode code points, the unit of segment spans.
"""

from __future__ import annotations

from array import array
from bisect import bisect_left
from dataclasses import dataclass
from typing import Final

import re2

START_GROUP_NAME: Final = "start"
"""The named group that, if present and matched, marks where a child starts."""
_GROUP_NOT_MATCHED: Final = -1


class InvalidBoundaryPatternError(ValueError):
    """The pattern does not compile under RE2. The message says why, for the user."""


@dataclass(frozen=True, slots=True)
class BoundaryPattern:
    """A compiled pattern, ready to find child starts in many documents."""

    source: str
    _regexp: re2._Regexp
    _start_group: int | None

    def child_starts(self, text: EncodedText, start: int, end: int) -> list[int]:
        """Where children start in `text[start:end]`, in code points, sorted and unique.

        The whole text is the matching context, so `^` and `\\b` see the real line and
        word starts, also inside nested segments.
        """
        starts: set[int] = set()
        for match in self._regexp.finditer(
            text.utf8, text.byte_offset(start), text.byte_offset(end)
        ):
            byte_start = match.start(self._start_group) if self._start_group is not None else -1
            if byte_start == _GROUP_NOT_MATCHED:
                byte_start = match.start()
            starts.add(text.character_offset(byte_start))
        return sorted(starts)


def compile_boundary_pattern(pattern: str) -> BoundaryPattern:
    """Compile with RE2, or raise `InvalidBoundaryPatternError` naming the problem."""
    options = re2.Options()
    options.log_errors = False
    try:
        regexp = re2.compile(pattern, options)
    except re2.error as error:
        reason = _error_reason(error)
        message = (
            f"is not a valid RE2 regular expression ({reason}). RE2 runs in linear time and "
            f"has no lookarounds or backreferences; mark where a child starts with the "
            f"named group (?P<{START_GROUP_NAME}>…) instead of a lookahead"
        )
        raise InvalidBoundaryPatternError(message) from error
    return BoundaryPattern(
        source=pattern, _regexp=regexp, _start_group=regexp.groupindex.get(START_GROUP_NAME)
    )


@dataclass(frozen=True, slots=True)
class EncodedText:
    """A text with its UTF-8 bytes and the byte offset of every code point.

    ASCII text needs no table: its byte and code-point offsets are equal.
    """

    utf8: bytes
    _byte_offsets: array[int] | None

    @classmethod
    def of(cls, text: str) -> EncodedText:
        utf8 = text.encode()
        if len(utf8) == len(text):
            return cls(utf8=utf8, _byte_offsets=None)
        byte_offsets = array("q", [0])
        position = 0
        for character in text:
            position += len(character.encode())
            byte_offsets.append(position)
        return cls(utf8=utf8, _byte_offsets=byte_offsets)

    def byte_offset(self, character_offset: int) -> int:
        if self._byte_offsets is None:
            return character_offset
        return self._byte_offsets[character_offset]

    def character_offset(self, byte_offset: int) -> int:
        if self._byte_offsets is None:
            return byte_offset
        return bisect_left(self._byte_offsets, byte_offset)


def _error_reason(error: re2.error) -> str:
    """RE2's own explanation, such as `invalid perl operator: (?<=`."""
    reason = error.args[0] if error.args else "unknown error"
    return reason.decode(errors="replace") if isinstance(reason, bytes) else str(reason)
