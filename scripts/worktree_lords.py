"""Lords Command's copies in a package worktree, which a retire sets aside (WT-L; worktrees.py).

Lords renders into each checkout, and keeps out of git: its role files in `.lords/` and each stack
skill's copy in `.claude/skills/<skill>/`, each folder hidden by its own `.gitignore` of `*`, and
each harness's instructions file (`CLAUDE.local.md`, `AGENTS.override.md`), ignored through the
repository's `info/exclude` and whole between Lords' compose markers. A retire moves exactly those
into `<package>.scratch/lords-copies/`, where they go with the package; anything else ignored still
stops it (worktree_guards.py). The markers are Lords' own (lords-core sync.rs and compose.rs), so
no list of Lords' skills is copied here. Standard library only.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Final

LORDS_COPIES: Final = "lords-copies"
LORDS_FOLDER: Final = ".lords"
LORDS_SKILLS: Final = (".claude", "skills")
LORDS_INSTRUCTIONS: Final = frozenset({"CLAUDE.local.md", "AGENTS.override.md"})
LORDS_IGNORE: Final = b"*\n"
LORDS_BLOCK: Final = re.compile(
    r"\s*<!-- lords-command:begin -->.*<!-- lords-command:end -->\s*", re.DOTALL
)


def lords_copy(tree: Path, path: str) -> bool:
    """Whether an ignored `path` in the tree, as git names it, is a copy Lords rendered there."""
    parts = Path(path).parts
    if path in LORDS_INSTRUCTIONS:
        return LORDS_BLOCK.fullmatch((tree / path).read_text(encoding="utf-8")) is not None
    if parts[:1] == (LORDS_FOLDER,) and len(parts) > 1:
        folder = tree / LORDS_FOLDER
    elif parts[:2] == LORDS_SKILLS and len(parts) > 3:
        folder = tree.joinpath(*parts[:3])
    else:
        return False
    marker = folder / ".gitignore"
    return marker.is_file() and marker.read_bytes() == LORDS_IGNORE


def held_aside(scratch: Path, copies: list[str]) -> list[str]:
    """Which of `copies` `scratch`/lords-copies holds already: setting them aside refuses."""
    return [path for path in copies if os.path.lexists(scratch / LORDS_COPIES / path)]


def set_aside(tree: Path, scratch: Path, copies: list[str]) -> None:
    """Move each of `copies` from the tree to the same path under `scratch`/lords-copies, then
    remove the folders that move emptied; never over a path that is there already."""
    target = scratch / LORDS_COPIES
    if held := held_aside(scratch, copies):
        message = f"{target} holds already: {', '.join(held)}"
        raise FileExistsError(message)
    for path in copies:
        (target / path).parent.mkdir(parents=True, exist_ok=True)
        (tree / path).replace(target / path)
    for emptied in sorted({(tree / path).parent for path in copies}, key=lambda p: -len(p.parts)):
        folder = emptied
        while folder != tree and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
            folder = folder.parent
