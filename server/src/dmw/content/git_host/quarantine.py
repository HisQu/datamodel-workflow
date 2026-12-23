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

import math
import tempfile
import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pygit2

from dmw.content.git_host.mirror import MIRROR_TRACKING_PREFIX
from dmw.content.git_host.scratch_repositories import borrow_objects, remove_scratch
from dmw.content.versioning.pygit2_store import walk_tree_entries
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence


_PREFIX: Final = "dmw-quarantine-"
_BLOCK_BYTES: Final = 4096
"""What the usual file systems allocate at least for a file or a folder, however small."""


def discard_leftovers(directory: Path) -> None:
    """Delete what a fetch that stopped half-way left in the source's `directory`; for its
    jobs, which run one fetch at a time, between two of them."""
    for stale in directory.glob(f"{_PREFIX}*"):
        discard_quarantine(stale)


def new_quarantine(directory: Path) -> Path:
    """An empty quarantine folder inside the source's `directory`."""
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


def quarantine_bytes(quarantine: Path) -> int:
    """What `quarantine` takes on the disk and gives back when it is deleted: what was fetched
    and the refs it started from, not the borrowed objects. As the file system allocated it,
    where it says so (`st_blocks`, in units of 512 bytes), and at least in whole blocks."""
    found = [entry.stat() for entry in (quarantine, *quarantine.rglob("*"))]
    return sum(
        max(
            getattr(entry, "st_blocks", 0) * 512,
            math.ceil(max(entry.st_size, 1) / _BLOCK_BYTES) * _BLOCK_BYTES,
        )
        for entry in found
    )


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
    file under it, at any depth (`_sized_files`)."""
    repository = pygit2.Repository(str(quarantine))
    try:
        commit = repository.references[reference].peel(pygit2.Commit)
        files: dict[str, bytes] = {}
        for path in paths:
            for found, oid in _sized_files(repository, commit.tree, path, maximum_bytes):
                blob = repository[oid]
                assert isinstance(blob, pygit2.Blob)  # noqa: S101 - its header said blob
                files[found] = blob.data
        return str(commit.id), files
    finally:
        repository.free()


MAXIMUM_FOLDER_FILES: Final = 100
"""The files one folder read may take (a skill folder holds at most 50 bundled files)."""


def _sized_files(
    repository: pygit2.Repository, tree: pygit2.Tree, path: str, maximum_bytes: int
) -> list[tuple[str, pygit2.Oid]]:
    """The file at `path`, or every file under the folder `path/`, sized from object headers
    before any is read; none when absent. `CONTENT_LIMIT_EXCEEDED` for a file over
    `maximum_bytes`, or a folder over it in all or over `MAXIMUM_FOLDER_FILES` files;
    `INVALID_VALUE` naming a link or submodule in a folder, which no read follows."""
    name = path.rstrip("/")
    try:
        entry = tree[name] if name else tree
    except KeyError:
        return []
    if not path.endswith("/"):
        kind, size = repository.odb.read_header(entry.id)
        sized = [(path, entry.id, size)] if kind == pygit2.enums.ObjectType.BLOB else []
    else:
        if not isinstance(entry, pygit2.Tree):
            return []
        entries = list(walk_tree_entries(repository, entry, tuple(filter(None, name.split("/")))))
        unfollowed = [found.path for found in entries if found.mode not in {"100644", "100755"}]
        if unfollowed:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"{path} holds links or submodules, which a folder read doesn't follow: "
                f"{', '.join(unfollowed[:5])}.",
                details={"rule": "folder_entry"},
            )
        if len(entries) > MAXIMUM_FOLDER_FILES:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"{path} holds more than {MAXIMUM_FOLDER_FILES} files.",
                details={"rule": "folder_files"},
            )
        sized = [
            (found.path, pygit2.Oid(hex=str(found.object_id)), found.size) for found in entries
        ]
    over = next((found for found, _oid, size in sized if size > maximum_bytes), None)
    if over is not None or sum(size for _found, _oid, size in sized) > maximum_bytes:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            f"{over or path} has more than {maximum_bytes} bytes.",
            details={"setting": "content.maximum_item_bytes"},
        )
    return [(found, oid) for found, oid, _size in sized]


def discard_quarantine(quarantine: Path) -> None:
    """Delete a quarantine; never raises, so it cannot hide the error that ended a fetch.
    One that cannot be deleted now goes with the source's next fetch."""
    remove_scratch(quarantine)
