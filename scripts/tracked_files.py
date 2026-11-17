# ruff: noqa: S603, S607
# Fixed git commands, as every quick check runs them.
"""Tracked paths, and the change against the integration branch, from a gate snapshot's records
or the working tree.

A gate's snapshot is no git work tree. Where the snapshot is made, from its commit's history, it
records the tracked files, its merge base with the integration branch, the paths changed since
and those paths' files at the base (gate_runner.snapshot.record_history). A check reads them
here, so it compares with the integration branch inside a gate as in a working tree."""

from __future__ import annotations

import io
import subprocess
import tarfile
from pathlib import Path

GATE_TRACKED_FILES = ".gate-tracked-files"
# The merge base with the integration branch, then each path changed since, NUL-separated.
GATE_CHANGED_FILES = ".gate-changed-files"
# The changed paths' files at the merge base, those that existed there, as a tar archive.
GATE_BASE_FILES = ".gate-base-files.tar"
INTEGRATION_REF = "origin/v2"


def in_gate_snapshot(root: Path) -> bool:
    return (root / GATE_TRACKED_FILES).is_file()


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
    if in_gate_snapshot(root):
        return []
    listing = _git_listing(root, "ls-files", "--others", "--exclude-standard", "-z")
    return [path for path in listing.split("\0") if path]


def changed_files(root: Path) -> frozenset[str] | None:
    """The paths that differ from the merge base with INTEGRATION_REF, a working tree's
    uncommitted and new files too; None when that is unknown here."""
    if in_gate_snapshot(root):
        record = root / GATE_CHANGED_FILES
        if not record.is_file():
            return None
        return frozenset(record.read_text(encoding="utf-8").split("\0")[1:]) - {""}
    if (base := _merge_base(root)) is None:
        return None
    listing = _git_listing(root, "diff", "--name-only", "--no-renames", "-z", base)
    return frozenset(path for path in listing.split("\0") if path) | set(untracked_files(root))


def base_text(root: Path, path: str) -> str | None:
    """`path`'s text at the merge base with INTEGRATION_REF, its newlines read as `read_text`
    reads them: `""` when it did not exist there, None when the base is unknown here."""
    if in_gate_snapshot(root):
        if (changed := changed_files(root)) is None:
            return None
        if path not in changed:
            unchanged = root / path
            return unchanged.read_text(encoding="utf-8") if unchanged.is_file() else ""
        with tarfile.open(root / GATE_BASE_FILES) as archive:
            try:
                member = archive.extractfile(path)
            except KeyError:
                return ""
            return _text(member.read()) if member is not None else ""
    if (base := _merge_base(root)) is None:
        return None
    shown = _git(root, "show", f"{base}:{path}")
    return "" if shown is None or shown.returncode != 0 else _text(shown.stdout)


def _text(data: bytes) -> str:
    return io.TextIOWrapper(io.BytesIO(data), encoding="utf-8").read()


def _merge_base(root: Path) -> str | None:
    found = _git(root, "merge-base", "HEAD", INTEGRATION_REF)
    return None if found is None or found.returncode != 0 else found.stdout.decode().strip()


def _git(root: Path, *arguments: str) -> subprocess.CompletedProcess[bytes] | None:
    try:
        return subprocess.run(
            ["git", "-C", str(root), *arguments], capture_output=True, check=False, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def _git_listing(root: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *arguments], capture_output=True, check=True, timeout=30
    ).stdout.decode("utf-8")
