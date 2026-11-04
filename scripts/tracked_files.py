"""Tracked paths from the gate archive manifest or the working tree."""
from __future__ import annotations

import subprocess
from pathlib import Path

GATE_TRACKED_FILES = ".gate-tracked-files"


def tracked_files(root: Path) -> list[str]:
    manifest = root / GATE_TRACKED_FILES
    if manifest.is_file():
        listing = manifest.read_text(encoding="utf-8")
    else:
        listing = _git_listing(root, "ls-files", "-z")
    return [path for path in listing.split("\0") if path]


def untracked_files(root: Path) -> list[str]:
    """A working tree's files that Git neither tracks nor ignores: a new file before its
    `git add`. None in a gate's archive, which holds only what its manifest lists."""
    if (root / GATE_TRACKED_FILES).is_file():
        return []
    listing = _git_listing(root, "ls-files", "--others", "--exclude-standard", "-z")
    return [path for path in listing.split("\0") if path]


def _git_listing(root: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *arguments],
        capture_output=True, check=True, timeout=30
    ).stdout.decode("utf-8")
