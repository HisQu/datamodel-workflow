"""Script source as the one-owner check (`scripts/check_one_owner.py`) and its rule modules read
it. Standard library only."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


def code_lines(path: Path) -> Iterator[tuple[int, str]]:
    """TypeScript and JavaScript lines that are not comment lines."""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.lstrip().startswith(("*", "/*", "//")):
            yield number, line
