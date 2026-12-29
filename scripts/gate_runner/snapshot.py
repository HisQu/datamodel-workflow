"""Refresh snapshots and preserve installed dependencies."""

from __future__ import annotations

import contextlib
import hashlib
import io
import itertools
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, BinaryIO, Final

from process_tree import ProcessTree
from tracked_files import GATE_BASE_FILES, GATE_CHANGED_FILES

from .common import GateError, run, snapshot_slot, tool

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

    from process_tree import Stream

    from .phases import Phase


@contextlib.contextmanager
def claimed_snapshot(local: Path) -> Iterator[Path]:
    """The first snapshot slot no other gate holds: `gate` alone, `gate-2` and on beside others.

    A slot keeps its installed packages for the next gate that claims it. The claim is an OS
    file lock, so a gate that dies frees its slot."""
    for number in itertools.count(1):
        snapshot = local / snapshot_slot(number)
        if (lock := try_lock(local / f"{snapshot.name}.lock")) is not None:
            with lock:
                yield snapshot
            return


def try_lock(path: Path) -> BinaryIO | None:
    """An exclusive lock on the file, held while the handle is open; None if another holds it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+b")
    handle.seek(0)
    try:
        if sys.platform == "win32":
            import msvcrt  # noqa: PLC0415 - platform-specific

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl  # noqa: PLC0415 - platform-specific

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


@contextlib.contextmanager
def held_lock(path: Path, seconds: float) -> Iterator[None]:
    """try_lock until it holds, for at most `seconds` (TimeoutError); the system releases it
    when its holder ends, also one that was killed."""
    deadline = time.monotonic() + seconds
    while (handle := try_lock(path)) is None:
        if time.monotonic() > deadline:
            message = f"{path} stayed locked for {seconds:g} s"
            raise TimeoutError(message)
        time.sleep(0.2)
    with handle:
        yield


# Vitest's file-system module cache keys a module by its own text, so a module whose
# `import.meta.glob` finds files the snapshot added is served with the old list (help pages
# missing, 27 Oct). Each gate starts it empty instead of carrying it over with the packages.
# The tool checks' own environments (justfile, check-tool-researchspace-config).
CHECK_ENVIRONMENTS: Final = Path(".local/check-environments")
UNKEPT_CACHES: Final = (
    Path("connector/node_modules/.vitest-cache"),
    Path("frontend/node_modules/.vitest-cache"),
)


def preserved_folders(root: Path) -> list[Path]:
    """The installed packages of a checkout, relative to `root`: a gate keeps them between
    snapshots, and `just wt` looks there for one borrowed from a tree (worktree_guards.py)."""
    found = [Path("server/.venv"), Path("connector/node_modules"), Path("frontend/node_modules")]
    found += [Path("connector/packaging/tray/node_modules")]
    found += [Path("tools") / tool.name / ".venv" for tool in (root / "tools").glob("*")]
    found += [CHECK_ENVIRONMENTS]
    return [relative for relative in found if (root / relative).is_dir()]


# `git archive` of a DMW commit (108 MB) took 1.2 s here on 22 Dec 2026; past this, git is stuck.
GIT_SECONDS: Final = 300
ARCHIVE_FILE: Final = ".gate-archive.tar"


def bounded_git(
    repository: Path,
    *arguments: str,
    stdin: Stream = subprocess.DEVNULL,
    stdout: Stream = subprocess.PIPE,
) -> bytes:
    """What git wrote to a piped stdout, read while it runs. GateError with git's own message
    when it fails, and when it hasn't ended within GIT_SECONDS: it is stopped then."""
    git = ProcessTree(
        [tool("git"), *arguments], repository, stdin=stdin, stdout=stdout, stderr=subprocess.PIPE
    )
    command = f"`git {' '.join(arguments)}`"
    try:
        output, errors = git.communicate(GIT_SECONDS)
    except subprocess.TimeoutExpired as error:
        message = f"{command} did not end within {GIT_SECONDS} s and was stopped."
        raise GateError(message) from error
    if code := git.process.returncode:
        told = errors.decode(errors="replace").strip()
        message = f"{command} failed (exit {code}): {told}"
        raise GateError(message)
    return output


def commit_files(repository: Path, commit: str, folder: Path) -> Path:
    """`commit`'s files, as git archives them, in the new `folder`. Git writes the whole archive
    to a file there before any of it is read: through a pipe, git waited for a reader that had
    stopped at the tar's end mark, and the gate for git (22 Dec 2026). A failure leaves the
    unfinished folder, that file in it, to whoever owns the folder."""
    folder.mkdir(parents=True)
    packed = folder / ARCHIVE_FILE
    with packed.open("wb") as output:
        bounded_git(repository, "archive", "--format=tar", commit, stdout=output)
    with tarfile.open(packed, "r:") as files:
        files.extractall(folder, filter="data")
    packed.unlink()
    return folder


def refresh_snapshot(snapshot: Path, kept: Path, repository: Path, commit: str) -> None:
    """Replace the snapshot's files with the commit's, moving installed packages out and back."""
    for relative in preserved_folders(snapshot):
        target = kept / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            remove_tree(target)
        shutil.move(snapshot / relative, target)
    remove_tree(snapshot)
    commit_files(repository, commit, snapshot)
    for relative in preserved_folders(kept):
        target = snapshot / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            remove_tree(target)
        shutil.move(kept / relative, target)
    remove_tree(kept)
    for cache in UNKEPT_CACHES:
        remove_tree(snapshot / cache)


def record_history(snapshot: Path, repository: Path, commit: str, base: str) -> None:
    """What a check compares against the integration branch, taken here, where the history is
    (tracked_files reads it): `base`, the paths changed from it to `commit`, and those paths'
    files at `base`, one `git cat-file --batch` for them all."""
    changed = bounded_git(repository, "diff", "--name-only", "--no-renames", "-z", base, commit)
    paths = [path for path in changed.decode().split("\0") if path]
    (snapshot / GATE_CHANGED_FILES).write_text("\0".join([base, *paths]), encoding="utf-8")
    # Asked in a file: a write to the pipe of a git that is stuck has no bound on Windows.
    with tempfile.TemporaryFile() as asked:
        asked.write("".join(f"{base}:{path}\n" for path in paths).encode())
        asked.seek(0)
        blobs = io.BytesIO(bounded_git(repository, "cat-file", "--batch", stdin=asked))
    with tarfile.open(snapshot / GATE_BASE_FILES, "w") as archive:
        for path in paths:
            header = blobs.readline().split()
            if header[-1] == b"missing":  # added since the base
                continue
            data = blobs.read(int(header[2]))
            blobs.readline()
            entry = tarfile.TarInfo(path)
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))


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


def install_node_packages(
    snapshot: Path,
    phase: Phase | None = None,
    packages: Sequence[str] = ("connector", "frontend"),
) -> None:
    """`npm ci` of each of `packages`, only when its lock file changed since the last install."""
    for package in packages:
        lock = snapshot / package / "package-lock.json"
        stamp = snapshot / package / "node_modules" / ".gate-lock"
        digest = hashlib.sha256(lock.read_bytes()).hexdigest()
        if stamp.is_file() and stamp.read_text(encoding="utf-8") == digest:
            continue
        npm_ci = [tool("npm"), "--prefix", package, "ci", "--no-audit", "--no-fund"]
        run(npm_ci, snapshot, phase=phase)
        stamp.write_text(digest, encoding="utf-8")
