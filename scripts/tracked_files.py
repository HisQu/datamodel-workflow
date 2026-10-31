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
        listing = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True, check=True, timeout=30
        ).stdout.decode("utf-8")
    return [path for path in listing.split("\0") if path]
