"""The mark beside each retired package worktree: its stage and the date it began (worktrees.py).

A retire or purge that stops part way leaves its stage for the same command to finish. Moved
out of worktrees.py (WT-L) as it is. Standard library only.
"""

from __future__ import annotations

import datetime
import os
import re
import tempfile
from enum import StrEnum
from pathlib import Path
from random import shuffle
from typing import Final

from worktree_guards import is_link

# Retired worktrees wait here, beside .local/wt, until a purge after the retention removes them.
RETIRED_FOLDER: Final = "wt-retired"


class Stage(StrEnum):
    """A retired package's state, in its mark with the date it began."""

    RETIRING = "retiring"
    """Moving aside; if it stopped, `retire` finishes it."""
    RETIRED = "retired"
    """Aside; `purge` removes it once the retention has passed."""
    PURGING = "purging"
    """Being removed after its guards passed; if it stopped, `purge` finishes it."""


MARK_TEXT: Final = re.compile(r"(retiring|retired|purging) (\d{4}-\d{2}-\d{2})")
# A package's mark is `<package>.retired` in .local/wt-retired.
RETIRED_MARK: Final = ".retired"
STOPPED: Final = (Stage.RETIRING, Stage.PURGING)


def read_mark(mark: Path) -> tuple[Stage, datetime.date] | None:
    """The mark's stage and date; None for a link, a folder, a file that can't be read or text
    `retire` didn't write, which is never shown."""
    try:
        if is_link(mark) or not mark.is_file():
            return None
        found = MARK_TEXT.fullmatch(mark.read_text(encoding="utf-8", errors="replace").strip())
        return (Stage(found[1]), datetime.date.fromisoformat(found[2])) if found else None
    except (OSError, ValueError):
        return None


def marked(retired: Path) -> list[tuple[str, tuple[Stage, datetime.date] | None]]:
    """Each package with a mark in `retired` and its stage: those whose retire or purge stopped
    part way first, so a step's budget reaches them before the others, which come in random
    order, so none a guard keeps holds the same place at every step (worktrees.on_the_way)."""
    if not retired.is_dir():
        return []
    names = sorted(path.name for path in retired.iterdir() if path.name.endswith(RETIRED_MARK))
    shuffle(names)
    found = [(name.removesuffix(RETIRED_MARK), read_mark(retired / name)) for name in names]
    return sorted(found, key=lambda each: each[1] is None or each[1][0] not in STOPPED)


def write_mark(mark: Path, stage: Stage, since: datetime.date) -> None:
    """Replace the mark whole: a write that fails leaves the stage it had. The draft is a new
    file under a random name beside it, never an existing one (a hard link could lead out)."""
    descriptor, name = tempfile.mkstemp(dir=mark.parent, prefix=f".{mark.name}.")
    draft = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(f"{stage} {since.isoformat()}\n")
        draft.replace(mark)
    finally:
        draft.unlink(missing_ok=True)
