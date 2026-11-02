"""Script source as the one-owner check (`scripts/check_one_owner.py`) and its rule modules read
it. Standard library only."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

# A string, kept, or a comment, blanked; a regular expression literal is read as code.
_STRING_OR_COMMENT: Final = re.compile(
    r"""(?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)"""
    r"|//[^\n]*|/\*.*?\*/",
    re.DOTALL,
)


def code_lines(path: Path) -> Iterator[tuple[int, str]]:
    """TypeScript and JavaScript lines that are not comment lines."""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.lstrip().startswith(("*", "/*", "//")):
            yield number, line


def code_without_comments(text: str) -> list[tuple[int, str]]:
    """A script's lines with every comment blanked, inline and block alike; strings stay, and so
    does each line's number."""
    blanked = _STRING_OR_COMMENT.sub(
        lambda match: match[0] if match["string"] else "\n" * match[0].count("\n"), text
    )
    return list(enumerate(blanked.splitlines(), 1))
