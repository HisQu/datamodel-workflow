"""Spec: workflows.md W-2: the prompt grammar can write any text literally.
`PromptTemplate.literal_body` gives a body that parses to exactly that text and holds no
placeholder, so a saved reply's messages become a prompt that sends them unchanged
(reviews.md R-8)."""

from __future__ import annotations

from itertools import product

from dmw.content.public.process import PromptTemplate

_ALPHABET = ("{", "}", "a", "1", "_")
"""Braces, a character a placeholder name starts with, and two it may continue with."""
_LONGEST = 7
"""Long enough for a placeholder nested in braces, `{{a}}}`, and an escape beside it."""
_LONG_NAMES = "Mark {" + "a" * 63 + "} and {" + "a" * 64 + "}, never {{{a}}} or {\u00fc}."
"""The longest placeholder name there is, and one character more."""


def test_every_text_is_written_literally() -> None:
    short = (
        "".join(characters)
        for length in range(_LONGEST + 1)
        for characters in product(_ALPHABET, repeat=length)
    )
    failing = []
    for text in (*short, _LONG_NAMES):
        template = PromptTemplate.parse(PromptTemplate.literal_body(text))
        if template.placeholder_names or template.render({}) != text:
            failing.append(text)
    assert failing == []
