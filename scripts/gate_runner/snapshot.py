# ruff: noqa: S101
"""Refresh snapshots and preserve installed dependencies."""

from __future__ import annotations

import hashlib
import shutil
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING

from .common import GateError, run, tool

if TYPE_CHECKING:
    import subprocess
    from collections.abc import Callable


def preserved_folders(root: Path) -> list[Path]:
    """Installed packages worth keeping between snapshots, relative to `root`."""
    found = [Path("server/.venv"), Path("connector/node_modules"), Path("frontend/node_modules")]
    found += [Path("tools") / tool.name / ".venv" for tool in (root / "tools").glob("*")]
    return [relative for relative in found if (root / relative).is_dir()]


def refresh_snapshot(snapshot: Path, kept: Path, archive: subprocess.Popen[bytes]) -> None:
    """Replace the snapshot's files with the archive's, moving installed packages out and back."""
    for relative in preserved_folders(snapshot):
        target = kept / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            remove_tree(target)
        shutil.move(snapshot / relative, target)
    remove_tree(snapshot)
    snapshot.mkdir(parents=True)
    assert archive.stdout is not None
    with tarfile.open(fileobj=archive.stdout, mode="r|") as tar:
        tar.extractall(snapshot, filter="data")
    if archive.wait() != 0:
        message = "git archive HEAD failed."
        raise GateError(message)
    for relative in preserved_folders(kept):
        target = snapshot / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            remove_tree(target)
        shutil.move(kept / relative, target)
    remove_tree(kept)


def remove_tree(path: Path) -> None:
    def make_writable(
        function: Callable[[str], object], location: str, _error: BaseException
    ) -> None:
        Path(location).chmod(0o700)
        function(location)

    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path, onexc=make_writable)
    elif path.exists() or path.is_symlink():
        path.unlink()


def install_node_packages(snapshot: Path) -> None:
    """`npm ci` only when the lock file changed since the last install."""
    for package in ("connector", "frontend"):
        lock = snapshot / package / "package-lock.json"
        stamp = snapshot / package / "node_modules" / ".gate-lock"
        digest = hashlib.sha256(lock.read_bytes()).hexdigest()
        if stamp.is_file() and stamp.read_text(encoding="utf-8") == digest:
            continue
        run([tool("npm"), "--prefix", package, "ci", "--no-audit", "--no-fund"], snapshot)
        stamp.write_text(digest, encoding="utf-8")
