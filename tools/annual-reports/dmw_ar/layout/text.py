"""Normalising text, joining a block's lines into one text, comparing texts loosely. Pure.

Normalisation, and only this (ingestion IN-4): ligature glyphs are written out, soft hyphens
(U+00AD) removed, and every Unicode space separator (category Zs, such as the thin space in
`1 234`) becomes U+0020, so agents can quote exactly. Digits, signs and dashes stay.

Line breaks inside a paragraph or heading become spaces, except at a hyphen: a soft hyphen
(U+00AD) or a hyphen between a letter and a lower-case word is a hyphenation and goes
("Unterneh-" + "mens"), a hyphen before an upper-case word is part of a compound and
stays ("Festnetz-" + "Anschlüsse"), and before "und", "oder" and the like it is a German
suspended hyphen and keeps its space ("Forschungs- und Entwicklungskosten"). Soft hyphens
inside words are invisible in the PDF and are dropped.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final

SOFT_HYPHEN: Final = "\u00ad"
_HYPHENS: Final = frozenset({"-", "\u2010", "\u2011"})
SUSPENDED_HYPHEN_FOLLOWERS: Final = frozenset({"und", "oder", "bzw.", "sowie", "and", "or"})
"""Words before which a line-end hyphen keeps its space (`hyphenation_keep_before`)."""
_SENTENCE_ENDS: Final = frozenset(".!?:")
_CLOSING_MARKS: Final = "\"'\u201d\u201c\u2019)]\u00bb\u00ab"
_NOT_ALPHANUMERIC: Final = re.compile(r"[\W_]+")


_LIGATURES: Final = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"}
_SPACE_SEPARATORS: Final = (
    "\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005"
    "\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000"
)
"""Unicode category Zs, apart from U+0020 itself."""
_NORMALISATION: Final = str.maketrans(
    {**_LIGATURES, **dict.fromkeys(_SPACE_SEPARATORS, " "), SOFT_HYPHEN: None}
)


def normalise(text: str) -> str:
    """Ligatures written out, space separators made U+0020, soft hyphens removed."""
    return text.translate(_NORMALISATION)


@dataclass(frozen=True, slots=True)
class JoinedText:
    text: str
    following_start: int
    """Where the following line's text starts in `text`."""
    dehyphenated: bool


def join_lines(
    previous: str, following: str, keep_before: frozenset[str] = SUSPENDED_HYPHEN_FOLLOWERS
) -> JoinedText:
    """`previous` and the next line of the same block, as one text."""
    if previous.endswith(SOFT_HYPHEN):
        return _joined(previous[:-1], "", following, dehyphenated=True)
    if len(previous) >= 2 and previous[-1] in _HYPHENS and previous[-2].isalpha() and following:
        first_word = following.split(" ", 1)[0]
        if first_word in keep_before:
            return _joined(previous, " ", following, dehyphenated=False)
        if following[0].islower():
            return _joined(previous[:-1], "", following, dehyphenated=True)
        return _joined(previous, "", following, dehyphenated=False)
    return _joined(previous, " ", following, dehyphenated=False)


def line_text(text: str) -> str:
    """A line's text for joining, normalised, but keeping a soft hyphen at its end, which
    `join_lines` reads as a hyphenation."""
    if text.endswith(SOFT_HYPHEN):
        return normalise(text) + SOFT_HYPHEN
    return normalise(text)


def _joined(previous: str, separator: str, following: str, *, dehyphenated: bool) -> JoinedText:
    start = len(previous) + len(separator)
    return JoinedText(previous + separator + following, start, dehyphenated=dehyphenated)


def without_soft_hyphens(text: str) -> str:
    return text.replace(SOFT_HYPHEN, "")


def ends_sentence(text: str) -> bool:
    stripped = text.rstrip().rstrip(_CLOSING_MARKS)
    return bool(stripped) and stripped[-1] in _SENTENCE_ENDS


def matching_key(text: str) -> str:
    """Letters and digits only, compatibility-normalised and case-folded: for comparing a
    bookmark's title with the line it points at."""
    normalised = unicodedata.normalize("NFKC", without_soft_hyphens(text)).casefold()
    return _NOT_ALPHANUMERIC.sub("", normalised)
