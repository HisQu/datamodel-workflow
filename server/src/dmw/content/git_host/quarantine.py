"""The quarantine of every mirror fetch (ADR-0035 D5): a repository inside the source's
folder that borrows the source's objects (Git alternates) and starts from its refs, so the
fetch stays incremental while nothing new enters the source's object store. What it holds
is admitted under the source's write lock, for a private upstream only while module A keeps
the grant; otherwise, and after a failed or killed fetch, it is deleted. DMW's Git host
serves only `info/refs`, `git-upload-pack` and `git-receive-pack` of a repository, so the
folder itself is never served.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pygit2

from dmw.content.git_host.mirror import MIRROR_TRACKING_PREFIX
from dmw.content.git_host.scratch_repositories import borrow_objects, remove_scratch
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence


_PREFIX: Final = "dmw-quarantine-"


def new_quarantine(directory: Path) -> Path:
    """An empty quarantine folder inside the source's `directory`. Leftovers of a fetch that
    stopped half-way are deleted first: one fetch of a source runs at a time (its job)."""
    for stale in directory.glob(f"{_PREFIX}*"):
        discard_quarantine(stale)
    return Path(tempfile.mkdtemp(prefix=_PREFIX, dir=directory))


def prepare_quarantine(directory: Path, quarantine: Path) -> None:
    """Make `quarantine` a bare repository that borrows the source's objects and starts from
    its branches and tracking refs, for the fetch (`upstream_git.fetch_into`)."""
    held: pygit2.Repository | None = None
    source: pygit2.Repository | None = None
    try:
        held = pygit2.init_repository(str(quarantine), bare=True)
        borrow_objects(quarantine, [directory])
        source = pygit2.Repository(str(directory))
        for name in source.references:
            if name.startswith(("refs/heads/", MIRROR_TRACKING_PREFIX)):
                held.references.create(name, source.references[name].target, force=True)
    finally:
        for repository in (held, source):
            if repository is not None:
                repository.free()


def admit_quarantine(directory: Path, quarantine: Path, branches: Sequence[str]) -> None:
    """Copy what the quarantine fetched into the source and set its tracking refs; a local
    fetch, without credentials."""
    source: pygit2.Repository | None = None
    try:
        source = pygit2.Repository(str(directory))
        source.remotes.create_anonymous(str(quarantine)).fetch(
            [f"+{ref}:{ref}" for ref in (f"{MIRROR_TRACKING_PREFIX}{name}" for name in branches)]
        )
    except (pygit2.GitError, OSError, ValueError) as error:
        raise DmwError(
            ErrorCode.CONTENT_STORE_FAILED,
            "A fetched upstream could not be taken into the source.",
            cause=error,
        ) from error
    finally:
        if source is not None:
            source.free()


def discard_quarantine(quarantine: Path) -> None:
    """Delete a quarantine; never raises, so it cannot hide the error that ended a fetch.
    One that cannot be deleted now goes with the source's next fetch."""
    remove_scratch(quarantine)
