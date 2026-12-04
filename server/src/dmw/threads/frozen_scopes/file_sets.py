"""Frozen inputs as file sets, the only form a `tool_runs/2` connector stages (tool-agnostic
connector, design §3.2). The connector knows paths, digests and sizes; what a file means stays
here and in the SDK that reads it.

- A frozen source scope is one file per unit, `units/<index, 8 digits>` in the manifest's unit
  order, named by the unit's text SHA-256 and labelled `{unit, kind}`. Its bytes are the unit's
  text, given again by the module that owns it and checked against the manifest.
- A frozen source version is one file per selected file of its commit, `files/<path>`, named by
  its Git blob ID, which the connector computes from the bytes as Git does. The commit and tree
  were checked when the version was frozen, here; the connector has no copy of that rule.

A set's digest is `sha256:` over each entry's RFC 8785 form and a line feed, in path order. It
is computed when a turn is sent, streaming, and kept in memory by scope digest or by commit and
selection, so nothing stored changes. The same pass over a scope's manifest keeps every
`ORDINAL_STRIDE`th unit key, so a listing page or a file is found by its index near where it
sits (`units_from`). Reads answer only the running turn's own inputs
(`SourceInputs.allowed_input`).
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import re
from collections import OrderedDict
from contextlib import closing
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.digests import sha256_digest
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.frozen_scopes.manifests import (
    ORDINAL_STRIDE,
    open_manifest,
    ordered_units,
    units_from,
)
from dmw.threads.frozen_scopes.models import FrozenScope, FrozenUnit
from dmw.threads.frozen_scopes.versions import SOURCE_VERSION_FORMAT, FrozenSourceVersion
from dmw.threads.protocol.tool_runs import (
    FILE_CONTENTS_PAGE_BYTES,
    FILE_CONTENTS_PAGE_FILES,
    FILE_SET_PAGE_ENTRIES,
    FileContent,
    FileContentsPage,
    FileSetEntry,
    FileSetPage,
    FileSetReference,
    file_set_line,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Iterator, Sequence
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.git_host import SourceVersionTree
    from dmw.kernel.ids import ConnectorId, TurnId
    from dmw.kernel.refs import GitObjectId
    from dmw.threads.frozen_scopes.service import SourceInputs

SCOPE_FORMAT: Final = "dmw-source-scope/1"
_UNIT_PATH: Final = re.compile(r"^units/(?P<index>[0-9]{8})$")
_FILE_PREFIX: Final = "files/"
_CACHED_SETS: Final = 64
_SHA1_HEX_DIGITS: Final = 40

type FrozenInput = FrozenScope | FrozenSourceVersion
type Read = Callable[[], Awaitable[bytes]]


@dataclass(frozen=True, slots=True)
class _KnownSet:
    reference: FileSetReference
    kept: tuple[str, ...] = ()
    """A scope's every `ORDINAL_STRIDE`th unit key, in order (`units_from`)."""


@final
class FileSets:
    """Listings and bytes of the file sets a running tool run reads."""

    __slots__ = ("_content", "_directory", "_known", "_sources")

    def __init__(self, sources: SourceInputs, content: ContentModule, *, directory: Path) -> None:
        self._sources = sources
        self._content = content
        self._directory = directory.resolve()
        self._known: OrderedDict[str, _KnownSet] = OrderedDict()

    async def reference(self, value: JsonValue) -> FileSetReference | None:
        """The file set of a frozen input value, for its turn's `run`; `None` for a value that
        is not a frozen scope or source version."""
        frozen = _frozen(value)
        return None if frozen is None else (await self._known_set(frozen)).reference

    async def _known_set(self, frozen: FrozenInput) -> _KnownSet:
        key = _cache_key(frozen)
        known = self._known.get(key)
        if known is not None:
            self._known.move_to_end(key)
            return known
        if isinstance(frozen, FrozenScope):
            known = await asyncio.to_thread(self._scope_set, frozen)
        else:
            known = _KnownSet(_summary(_file_entries(await self._tree(frozen))))
        self._known[key] = known
        if len(self._known) > _CACHED_SETS:
            self._known.popitem(last=False)
        return known

    async def page(
        self,
        turn_id: TurnId,
        connector_id: ConnectorId,
        input_name: str,
        *,
        offset: int,
        limit: int,
    ) -> FileSetPage:
        if offset < 0 or not 1 <= limit <= FILE_SET_PAGE_ENTRIES:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"Listing pages need offset >= 0 and limit between 1 and {FILE_SET_PAGE_ENTRIES}.",
            )
        frozen = await self._sources.allowed_input(turn_id, connector_id, input_name)
        known = await self._known_set(frozen)
        reference = known.reference
        if offset > reference.file_count:
            raise DmwError(ErrorCode.INVALID_VALUE, "The offset is past the end of the listing.")
        if isinstance(frozen, FrozenScope):
            entries = await asyncio.to_thread(self._unit_page, frozen, known.kept, offset, limit)
        else:
            entries = list(_file_entries(await self._tree(frozen), offset, limit))
        end = offset + len(entries)
        return FileSetPage(
            digest=reference.digest,
            file_count=reference.file_count,
            offset=offset,
            next_offset=end if end < reference.file_count else None,
            entries=entries,
        )

    async def contents(
        self, turn_id: TurnId, connector_id: ConnectorId, input_name: str, paths: Sequence[str]
    ) -> FileContentsPage:
        """As many of `paths` as fit a page, in the order asked, at least one. Every path is
        checked to be in the set before any file is read."""
        if not 1 <= len(paths) <= FILE_CONTENTS_PAGE_FILES or len(set(paths)) != len(paths):
            raise DmwError(
                ErrorCode.INVALID_VALUE, "A contents page names 1 to 128 distinct files."
            )
        frozen = await self._sources.allowed_input(turn_id, connector_id, input_name)
        files: list[FileContent] = []
        size = 0
        for path, read in await self._located(frozen, paths, page_bytes=FILE_CONTENTS_PAGE_BYTES):
            data = await read()
            if len(data) > FILE_CONTENTS_PAGE_BYTES:
                if files:
                    break
                raise DmwError(
                    ErrorCode.CONTENT_LIMIT_EXCEEDED,
                    "This file is larger than a contents page: read it on its own.",
                    details={"path": path},
                )
            if files and size + len(data) > FILE_CONTENTS_PAGE_BYTES:
                break
            files.append(FileContent(path=path, base64=base64.b64encode(data).decode("ascii")))
            size += len(data)
        return FileContentsPage(files=files)

    async def content(
        self, turn_id: TurnId, connector_id: ConnectorId, input_name: str, path: str
    ) -> bytes:
        """One file of the set, whatever its size."""
        frozen = await self._sources.allowed_input(turn_id, connector_id, input_name)
        ((_, read),) = await self._located(frozen, [path])
        return await read()

    async def content_stream(
        self, turn_id: TurnId, connector_id: ConnectorId, input_name: str, path: str
    ) -> tuple[int, AsyncIterator[bytes]]:
        """Stream one file of the set with its declared byte size without materializing large
        source blobs in memory."""
        frozen = await self._sources.allowed_input(turn_id, connector_id, input_name)
        if isinstance(frozen, FrozenScope):
            ((_, read),) = await self._located(frozen, [path])
            data = await read()
            return len(data), _single_chunk(data)
        selected = {
            f"{_FILE_PREFIX}{entry.path}": entry for entry in (await self._tree(frozen)).selected()
        }
        entry = selected.get(path)
        if entry is None:
            raise _outside_the_set()
        stream = await self._content.source_versions.open_blob_stream(
            CollectionVersionRef.parse(frozen.source), frozen.paths, entry.object_id
        )
        return entry.size, _async_chunks(stream)

    def _scope_set(self, scope: FrozenScope) -> _KnownSet:
        """A scope's file set and kept unit keys, from one pass over its manifest; runs in a
        thread."""
        kept: list[str] = []

        def entries(units: Iterable[FrozenUnit]) -> Iterator[FileSetEntry]:
            for index, unit in enumerate(units):
                if index % ORDINAL_STRIDE == 0:
                    kept.append(unit.unit)
                yield _unit_entry(index, unit)

        with closing(open_manifest(self._directory, scope.scope_digest)) as connection:
            reference = _summary(entries(ordered_units(connection)))
        return _KnownSet(reference, tuple(kept))

    def _unit_page(
        self, scope: FrozenScope, kept: Sequence[str], offset: int, limit: int
    ) -> list[FileSetEntry]:
        """A listing page of a scope from `offset`; runs in a thread."""
        with closing(open_manifest(self._directory, scope.scope_digest)) as connection:
            units = units_from(connection, kept, offset, limit)
        return [_unit_entry(offset + number, unit) for number, unit in enumerate(units)]

    def _units_at(
        self, scope: FrozenScope, kept: Sequence[str], indexes: Sequence[int]
    ) -> list[FrozenUnit | None]:
        """The units at `indexes`, read in one opening of the manifest; runs in a thread."""
        with closing(open_manifest(self._directory, scope.scope_digest)) as connection:
            return [next(iter(units_from(connection, kept, index, 1)), None) for index in indexes]

    async def _located(
        self, frozen: FrozenInput, paths: Sequence[str], *, page_bytes: int | None = None
    ) -> list[tuple[str, Read]]:
        """Each path with how to read it; `RESOURCE_NOT_FOUND` before any read if one is not
        in the set. With `page_bytes`, a scope's units are first cut to the leading ones that
        fit it by their frozen sizes (at least one), and only those are read, in one batch."""
        if isinstance(frozen, FrozenScope):
            indexes = [_unit_index(frozen, path) for path in paths]
            kept = (await self._known_set(frozen)).kept
            found = await asyncio.to_thread(self._units_at, frozen, kept, indexes)
            units = [unit for unit in found if unit is not None]
            if len(units) != len(paths):
                raise _outside_the_set()
            if page_bytes is not None:
                units = _page_of(units, paths, page_bytes)
            # One read for the page: a whole corpus's files come from one opened repository.
            texts = await self._sources.unit_texts(frozen, units)
            chosen = paths[: len(units)]
            return [
                (path, _unit_read(unit, text))
                for path, unit, text in zip(chosen, units, texts, strict=True)
            ]
        selected = {
            f"{_FILE_PREFIX}{entry.path}": entry for entry in (await self._tree(frozen)).selected()
        }
        entries = []
        for path in paths:
            entry = selected.get(path)
            if entry is None:
                raise _outside_the_set()
            entries.append(entry)
        if page_bytes is not None:
            entries = _fit_page(entries, paths, page_bytes, size_of=lambda item: item.size)
        chosen = paths[: len(entries)]
        return [
            (path, _blob_read(self._content, frozen, entry.object_id))
            for path, entry in zip(chosen, entries, strict=True)
        ]

    async def _tree(self, frozen: FrozenSourceVersion) -> SourceVersionTree:
        tree = await self._content.source_versions.tree(
            CollectionVersionRef.parse(frozen.source), frozen.paths
        )
        if len(tree.entries) != frozen.entry_count or str(tree.tree) != frozen.tree:
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "The source tree no longer matches its frozen form.",
            )
        return tree


def _summary(entries: Iterable[FileSetEntry]) -> FileSetReference:
    """A set's digest, count and size, from its entries in order, kept one at a time."""
    digest = hashlib.sha256()
    count = total = 0
    for entry in entries:
        digest.update(file_set_line(entry).encode("utf-8"))
        count += 1
        total += entry.size_bytes
    return FileSetReference(
        digest=f"sha256:{digest.hexdigest()}", file_count=count, total_bytes=total
    )


def _unit_entry(index: int, unit: FrozenUnit) -> FileSetEntry:
    return FileSetEntry(
        path=f"units/{index:08d}",
        digest=unit.text_sha256,
        size_bytes=unit.size_bytes,
        label={"unit": unit.unit, "kind": unit.kind},
    )


def _file_entries(
    tree: SourceVersionTree, offset: int = 0, limit: int | None = None
) -> Iterator[FileSetEntry]:
    selected = tree.selected()
    for entry in selected[offset:] if limit is None else selected[offset : offset + limit]:
        object_id = str(entry.object_id)
        kind = "git-blob-sha1" if len(object_id) == _SHA1_HEX_DIGITS else "git-blob-sha256"
        yield FileSetEntry(
            path=f"{_FILE_PREFIX}{entry.path}", digest=f"{kind}:{object_id}", size_bytes=entry.size
        )


def _unit_index(scope: FrozenScope, path: str) -> int:
    matched = _UNIT_PATH.fullmatch(path)
    index = int(matched["index"]) if matched is not None else -1
    if not 0 <= index < scope.unit_count:
        raise _outside_the_set()
    return index


def _page_of(units: list[FrozenUnit], paths: Sequence[str], page_bytes: int) -> list[FrozenUnit]:
    """The leading units whose frozen sizes fit a contents page, at least one; a first one
    larger than the page is refused before anything is read."""
    return _fit_page(units, paths, page_bytes, size_of=lambda unit: unit.size_bytes)


def _fit_page[ItemT](
    items: list[ItemT], paths: Sequence[str], page_bytes: int, *, size_of: Callable[[ItemT], int]
) -> list[ItemT]:
    if items and size_of(items[0]) > page_bytes:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            "This file is larger than a contents page: read it on its own.",
            details={"path": paths[0]},
        )
    chosen: list[ItemT] = []
    size = 0
    for item in items:
        item_size = size_of(item)
        if chosen and size + item_size > page_bytes:
            break
        chosen.append(item)
        size += item_size
    return chosen


async def _single_chunk(data: bytes) -> AsyncIterator[bytes]:
    if data:
        yield data


_STREAM_END: Final = object()


def _next_chunk(stream: Iterator[bytes]) -> bytes | object:
    return next(stream, _STREAM_END)


async def _async_chunks(stream: Iterator[bytes]) -> AsyncIterator[bytes]:
    try:
        while True:
            chunk = await asyncio.to_thread(_next_chunk, stream)
            if chunk is _STREAM_END:
                break
            if isinstance(chunk, bytes) and chunk:
                yield chunk
    finally:
        close = getattr(stream, "close", None)
        if callable(close):
            await asyncio.to_thread(close)


def _unit_read(unit: FrozenUnit, text: str) -> Read:
    async def read() -> bytes:
        data = text.encode("utf-8")
        if sha256_digest(data) != unit.text_sha256:
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "Source text no longer matches the frozen manifest.",
            )
        return data

    return read


def _blob_read(content: ContentModule, frozen: FrozenSourceVersion, object_id: GitObjectId) -> Read:
    async def read() -> bytes:
        return await content.source_versions.blob(
            CollectionVersionRef.parse(frozen.source), frozen.paths, object_id
        )

    return read


def _frozen(value: JsonValue) -> FrozenInput | None:
    if not isinstance(value, dict):
        return None
    if value.get("format") == SCOPE_FORMAT:
        return FrozenScope.model_validate(value)
    if value.get("format") == SOURCE_VERSION_FORMAT:
        return FrozenSourceVersion.model_validate(value)
    return None


def _cache_key(frozen: FrozenInput) -> str:
    if isinstance(frozen, FrozenScope):
        return f"scope:{frozen.scope_digest}"
    return f"version:{frozen.source}:{frozen.listing_digest}:{'|'.join(frozen.paths)}"


def _outside_the_set() -> DmwError:
    return DmwError(ErrorCode.RESOURCE_NOT_FOUND, "A requested file is outside this turn's input.")
