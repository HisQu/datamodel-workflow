"""Exact reads of a hosted source at one commit, for a tool input of kind `source_version`
(processes.md P-6, ADR-0022).

A `source_version` names a source repository and a commit (`<collection id>@<commit>`)
and, optionally, the paths a tool needs. This service gives module C what it freezes and
serves: the commit's raw object and every tree entry, so a receiver can check the commit
ID itself, and the bytes of a selected file. Nothing else of the repository is readable
this way.
"""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from dmw.content.git_host.host import GitRepositoryHost
    from dmw.content.versioning.ports import TreeEntry
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId

FILE_MODES: Final = frozenset({"100644", "100755"})
"""The modes a tool can receive: plain and executable files."""
_CACHED_TREES: Final = 8


@dataclass(frozen=True, slots=True)
class SourceVersionTree:
    version: CollectionVersionRef
    tree: GitObjectId
    commit_body: bytes
    entries: tuple[TreeEntry, ...]
    """Every non-directory entry of the commit, sorted by the path's bytes."""
    paths: tuple[str, ...]
    """The selection; empty: everything."""
    selected_count: int
    selected_bytes: int

    def selected(self) -> tuple[TreeEntry, ...]:
        """The selected files, in path order: what a tool reading this version receives."""
        return tuple(entry for entry in self.entries if is_selected(entry.path, self.paths))


def is_selected(path: str, paths: Sequence[str]) -> bool:
    """Whether `path` is a selected path or lies below one; everything for no selection."""
    return not paths or any(path == chosen or path.startswith(f"{chosen}/") for chosen in paths)


@final
class SourceVersionReads:
    __slots__ = ("_cache", "_host", "_maximum_bytes")

    def __init__(self, host: GitRepositoryHost, *, maximum_selected_bytes: int) -> None:
        self._host = host
        self._maximum_bytes = maximum_selected_bytes
        self._cache: OrderedDict[tuple[str, tuple[str, ...]], SourceVersionTree] = OrderedDict()

    async def tree(self, version: CollectionVersionRef, paths: Sequence[str]) -> SourceVersionTree:
        """The commit's object and entries with the selection checked: it must name
        something, cover only plain files, and stay within the configured byte bound."""
        key = (str(version), tuple(paths))
        cached = self._cache.get(key)
        if cached is not None:
            self._cache.move_to_end(key)
            return cached
        record = await self._host.describe(version.collection_id)
        if record.kind is not CollectionKind.SOURCE:
            message = "The version names no hosted source."
            raise _not_found(message)
        found = await asyncio.to_thread(self._read, version, tuple(paths))
        self._cache[key] = found
        if len(self._cache) > _CACHED_TREES:
            self._cache.popitem(last=False)
        return found

    async def blob(
        self, version: CollectionVersionRef, paths: Sequence[str], object_id: GitObjectId
    ) -> bytes:
        """The bytes of one selected file of the commit; `RESOURCE_NOT_FOUND` for anything
        else, so an ID alone never grants a read."""
        await self._require_selected_blob(version, paths, object_id)

        def read() -> bytes | None:
            return self._host.provider.open(version.collection_id).read_blob(object_id)

        content = await asyncio.to_thread(read)
        if content is None:
            raise DmwError(ErrorCode.STORED_CONTENT_INVALID, "A source file's object is missing.")
        return content

    async def open_blob_stream(
        self, version: CollectionVersionRef, paths: Sequence[str], object_id: GitObjectId
    ) -> Iterator[bytes]:
        """A chunk iterator over one selected file's bytes; `RESOURCE_NOT_FOUND` for
        anything outside the selection."""
        await self._require_selected_blob(version, paths, object_id)

        def open_stream() -> Iterator[bytes] | None:
            return self._host.provider.open(version.collection_id).open_blob_stream(object_id)

        stream = await asyncio.to_thread(open_stream)
        if stream is None:
            raise DmwError(ErrorCode.STORED_CONTENT_INVALID, "A source file's object is missing.")
        return stream

    async def _require_selected_blob(
        self, version: CollectionVersionRef, paths: Sequence[str], object_id: GitObjectId
    ) -> None:
        found = await self.tree(version, paths)
        if not any(
            entry.object_id == object_id and is_selected(entry.path, found.paths)
            for entry in found.entries
            if entry.mode in FILE_MODES
        ):
            message = "That object is not a selected file of this source version."
            raise _not_found(message)

    def _read(self, version: CollectionVersionRef, paths: tuple[str, ...]) -> SourceVersionTree:
        store = self._host.provider.open(version.collection_id)
        commit = store.commit_object(version.commit)
        if commit is None:
            message = "The source has no commit with this ID."
            raise _not_found(message)
        entries = tuple(store.iter_tree_entries(version.commit))
        selected = [entry for entry in entries if is_selected(entry.path, paths)]
        if paths and not selected:
            message = "The selection names no file of this source version."
            raise _invalid(message)
        if any(entry.mode not in FILE_MODES for entry in selected):
            message = "The selection covers a link or a submodule; select plain files."
            raise _invalid(message)
        size = sum(entry.size for entry in selected)
        if size > self._maximum_bytes:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "The selected files of this source version are larger than a tool may receive.",
                details={"limit_bytes": self._maximum_bytes, "selected_bytes": size},
            )
        return SourceVersionTree(
            version=version,
            tree=commit.tree,
            commit_body=commit.body,
            entries=entries,
            paths=paths,
            selected_count=len(selected),
            selected_bytes=size,
        )


def _not_found(message: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND, message, details={"resource_kind": "source_version"}
    )


def _invalid(message: str) -> DmwError:
    return DmwError(ErrorCode.INVALID_VALUE, message, details={"field": "paths"})
