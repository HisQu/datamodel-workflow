"""The pygit2 adapter's writing side: a commit's new blobs and trees.

`Pygit2VersionStore.write_commit` calls these; nothing else does.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pygit2
from pygit2.enums import FileMode

from dmw.content.versioning.blob_pack import write_blob_packs
from dmw.content.versioning.ports import (
    PlaceBlob,
    PlaceSourceBlob,
    RemoveFile,
    WriteFile,
    WriteSourceFile,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.versioning.ports import TreeChange

PACKED_WRITE_MINIMUM: Final = 512
"""From this many new files on, a commit writes its blobs as packs, not loose objects."""

type PathSegments = tuple[str, ...]


def store_blobs(
    repository: pygit2.Repository,
    changes: Sequence[TreeChange | WriteSourceFile | PlaceSourceBlob],
    *,
    durable: bool,
) -> dict[PathSegments, pygit2.Oid | None]:
    """Store the new blobs; map each changed path to its blob, or `None` to remove it."""
    if len({change.path.text for change in changes}) != len(changes):
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A commit changes the same path twice.")
    contents = [
        change.content
        for change in changes
        if not isinstance(change, PlaceBlob | PlaceSourceBlob | RemoveFile)
    ]
    packed = len(contents) >= PACKED_WRITE_MINIMUM
    if packed:
        write_blob_packs(Path(repository.path), contents, durable=durable)
    blobs: dict[PathSegments, pygit2.Oid | None] = {}
    for change in changes:
        segments = change.path.segments
        match change:
            case WriteFile(content=content) | WriteSourceFile(content=content):
                blobs[segments] = (
                    pygit2.hash(content) if packed else repository.create_blob(content)
                )
            case PlaceBlob(blob=blob) | PlaceSourceBlob(blob=blob):
                blobs[segments] = pygit2.Oid(hex=blob.hexadecimal)
            case RemoveFile():
                blobs[segments] = None
    return blobs


def write_tree(
    repository: pygit2.Repository,
    base: pygit2.Tree | None,
    changes: Mapping[PathSegments, pygit2.Oid | None],
) -> pygit2.Oid | None:
    """Write `base` with `changes` applied; `None` if the result is empty.

    Only directories that contain a change are rewritten; all others keep their trees.
    """
    builder = repository.TreeBuilder(base) if base is not None else repository.TreeBuilder()
    nested_changes: defaultdict[str, dict[PathSegments, pygit2.Oid | None]] = defaultdict(dict)
    written_files: set[str] = set()
    for segments, blob in changes.items():
        name, *rest = segments
        if rest:
            nested_changes[name][tuple(rest)] = blob
        elif blob is None:
            if builder.get(name) is None:
                raise DmwError(
                    ErrorCode.INTERNAL_ERROR,
                    "A commit removes a file that does not exist.",
                    details={"path_segment": name},
                )
            builder.remove(name)
        else:
            written_files.add(name)
            builder.insert(name, blob, FileMode.BLOB)
    for name, subtree_changes in nested_changes.items():
        if name in written_files:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "A commit writes below a path that is a file.",
                details={"path_segment": name},
            )
        existing = base[name] if base is not None and name in base else None
        if existing is not None and not isinstance(existing, pygit2.Tree):
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "A commit writes below a path that is a file.",
                details={"path_segment": name},
            )
        subtree_id = write_tree(repository, existing, subtree_changes)
        if subtree_id is None:
            if existing is not None:
                builder.remove(name)
        else:
            builder.insert(name, subtree_id, FileMode.TREE)
    return builder.write() if len(builder) else None
