"""The quarantine of every upstream fetch (ADR-0035 D5).

A mirror's is a repository inside the source's folder that borrows the source's objects
(Git alternates) and starts from its refs, so the fetch stays incremental while nothing new
enters the source's object store. What it holds is admitted under the source's write lock,
for a private upstream only while module A keeps the grant; otherwise, and after a failed or
killed fetch, it is deleted. DMW's Git host serves only `info/refs`, `git-upload-pack` and
`git-receive-pack` of a repository, so the folder itself is never served.

A read of an upstream that no source keeps (an import of pinned files) fetches into a lone
quarantine beside the repositories, reads the files it needs and deletes it.
"""

from __future__ import annotations

import tempfile
import uuid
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


def lone_quarantine_path(parent: Path) -> Path:
    """Where a lone quarantine for one read of an upstream that no source keeps goes
    (`upstream_reads.py`): a new name in `parent`, made by `make_lone_quarantine`, so its
    reader can delete it on every way out, a stop while it is made included."""
    return parent / f"{_PREFIX}{uuid.uuid4().hex}"


def make_lone_quarantine(quarantine: Path) -> None:
    """An empty bare repository at `quarantine` that borrows nothing."""
    quarantine.mkdir(parents=True)
    pygit2.init_repository(str(quarantine), bare=True).free()


def files_at(
    quarantine: Path, reference: str, paths: Sequence[str], *, maximum_bytes: int
) -> tuple[str, dict[str, bytes]]:
    """The commit `reference` names in `quarantine`, and the bytes of each of `paths` that
    is a file there; a missing path is left out. A path ending in `/` names a folder: every
    file under it, at any depth, up to `MAXIMUM_FOLDER_FILES`. `CONTENT_LIMIT_EXCEEDED` for
    a file over `maximum_bytes` or a folder over that count."""
    repository = pygit2.Repository(str(quarantine))
    try:
        commit = repository.references[reference].peel(pygit2.Commit)
        files: dict[str, bytes] = {}
        for path in paths:
            for found, blob in _blobs_at(repository, commit.tree, path):
                if blob.size > maximum_bytes:
                    raise DmwError(
                        ErrorCode.CONTENT_LIMIT_EXCEEDED,
                        f"{found} has more than {maximum_bytes} bytes.",
                        details={"setting": "content.maximum_item_bytes"},
                    )
                files[found] = blob.data
        return str(commit.id), files
    finally:
        repository.free()


MAXIMUM_FOLDER_FILES: Final = 100
"""The files one folder read may take (a skill folder holds at most 50 bundled files)."""


def _blobs_at(
    repository: pygit2.Repository, tree: pygit2.Tree, path: str
) -> list[tuple[str, pygit2.Blob]]:
    """The file at `path`, or every file under the folder `path/`; none when it is absent."""
    try:
        entry = tree[path.rstrip("/")] if path.rstrip("/") else tree
    except KeyError:
        return []
    found = repository.get(entry.id)
    if not path.endswith("/"):
        return [(path, found)] if isinstance(found, pygit2.Blob) else []
    if not isinstance(found, pygit2.Tree):
        return []
    blobs: list[tuple[str, pygit2.Blob]] = []
    folders = [(path, found)]
    while folders:
        prefix, folder = folders.pop()
        for child in folder:
            item = repository.get(child.id)
            if isinstance(item, pygit2.Tree):
                folders.append((f"{prefix}{child.name}/", item))
            elif isinstance(item, pygit2.Blob):
                blobs.append((f"{prefix}{child.name}", item))
                if len(blobs) > MAXIMUM_FOLDER_FILES:
                    raise DmwError(
                        ErrorCode.CONTENT_LIMIT_EXCEEDED,
                        f"{path} holds more than {MAXIMUM_FOLDER_FILES} files.",
                        details={"rule": "folder_files"},
                    )
    return sorted(blobs, key=lambda pair: pair[0])


def discard_quarantine(quarantine: Path) -> None:
    """Delete a quarantine; never raises, so it cannot hide the error that ended a fetch.
    One that cannot be deleted now goes with the source's next fetch."""
    remove_scratch(quarantine)
