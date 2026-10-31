"""Lords Command's copies in a package worktree, which a retire sets aside (WT-L; worktrees.py).

Lords renders into each checkout, and keeps out of git: its role files in `.lords/` and each stack
skill's copy in `.claude/skills/<skill>/`, each folder hidden by its own `.gitignore` of `*`, and
each harness's instructions file (`CLAUDE.local.md`, `AGENTS.override.md`), ignored through the
repository's `info/exclude` and whole between Lords' compose markers (lords-core sync.rs and
compose.rs). A file in such a folder counts only while the shared checkout holds the same bytes
at the same path, in a folder Lords marked there too: setting it aside then loses nothing, and a
person's file or an edited copy still stops the retire (Sol r1 on WT-L). An instructions file
names its own checkout, so it counts when it holds nothing but Lords' block. A retire moves what
counts into `<package>.scratch/lords-copies/`, where it goes with the package. Standard library
only.
"""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path
from typing import Final

LORDS_COPIES: Final = "lords-copies"
LORDS_FOLDER: Final = ".lords"
LORDS_SKILLS: Final = (".claude", "skills")
LORDS_INSTRUCTIONS: Final = frozenset({"CLAUDE.local.md", "AGENTS.override.md"})
LORDS_MARKER: Final = ".gitignore"
LORDS_IGNORE: Final = b"*\n"
LORDS_BLOCK: Final = re.compile(
    r"\s*<!-- lords-command:begin -->.*<!-- lords-command:end -->\s*", re.DOTALL
)


def plain_file(path: Path) -> bool:
    """A regular file, looked at without following a link."""
    return os.path.lexists(path) and stat.S_ISREG(path.lstat().st_mode)


def lords_copy(tree: Path, shared: Path, path: str) -> bool:
    """Whether an ignored `path` in the tree, as git names it, is a copy Lords rendered there,
    checked against the shared checkout's own."""
    parts = Path(path).parts
    if not plain_file(tree / path):
        return False
    if path in LORDS_INSTRUCTIONS:
        return LORDS_BLOCK.fullmatch((tree / path).read_text(encoding="utf-8")) is not None
    if parts[:1] == (LORDS_FOLDER,) and len(parts) > 1:
        folder = Path(LORDS_FOLDER)
    elif parts[:2] == LORDS_SKILLS and len(parts) > 3:
        folder = Path(*parts[:3])
    else:
        return False
    marker, reference = shared / folder / LORDS_MARKER, shared / path
    return (
        plain_file(marker)
        and marker.read_bytes() == LORDS_IGNORE
        and plain_file(reference)
        and reference.read_bytes() == (tree / path).read_bytes()
    )


def held_aside(scratch: Path, copies: list[str]) -> list[str]:
    """Which of `copies` `scratch`/lords-copies holds already: setting them aside refuses."""
    return [path for path in copies if os.path.lexists(scratch / LORDS_COPIES / path)]


def set_aside(tree: Path, scratch: Path, copies: list[str]) -> None:
    """Move each of `copies` from the tree to the same path under `scratch`/lords-copies, each
    folder's marker last, so a move that stops leaves the rest ignored for the retire that
    finishes it (Sol r1 on WT-L); then remove the folders the move emptied. Never over a path
    that is there already."""
    target = scratch / LORDS_COPIES
    if held := held_aside(scratch, copies):
        message = f"{target} holds already: {', '.join(held)}"
        raise FileExistsError(message)
    for path in sorted(copies, key=lambda path: Path(path).name == LORDS_MARKER):
        (target / path).parent.mkdir(parents=True, exist_ok=True)
        (tree / path).replace(target / path)
    for emptied in sorted({(tree / path).parent for path in copies}, key=lambda p: -len(p.parts)):
        folder = emptied
        while folder != tree and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
            folder = folder.parent
