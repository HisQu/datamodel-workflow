"""The process graph's cache (process-governance.md PG-2): derived data, rebuilt on demand,
never written to Git or the database.

Bounded least-recently-used tables, safe across worker threads: each item version's quads
by its `VersionRef` (a new commit rebuilds only changed items), each content version's
finished bytes by its `CollectionVersionRef` and whatever else went into them (the
curators, the library versions), each content version's bindings (PG-5), which every
selector resolution and process check reads, and each content version's type model, the
data types of its pinned closure (ADR-0032 D1).
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from typing import TYPE_CHECKING, Final, cast, final

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.kernel.rdf import Quad
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

MAXIMUM_CACHED_ITEM_VERSIONS: Final = 20_000
MAXIMUM_CACHED_GRAPHS: Final = 64
MAXIMUM_CACHED_BINDINGS: Final = 512
MAXIMUM_CACHED_TYPE_MODELS: Final = 64


@final
class _BoundedCache[KeyT: Hashable, ValueT]:
    __slots__ = ("_entries", "_lock", "_maximum")

    def __init__(self, maximum: int) -> None:
        self._maximum = maximum
        self._entries: OrderedDict[KeyT, ValueT] = OrderedDict()
        self._lock = threading.Lock()

    def get_or_build(self, key: KeyT, build: Callable[[], ValueT]) -> ValueT:
        with self._lock:
            if key in self._entries:
                self._entries.move_to_end(key)
                return self._entries[key]
        value = build()
        with self._lock:
            self._entries[key] = value
            self._entries.move_to_end(key)
            while len(self._entries) > self._maximum:
                self._entries.popitem(last=False)
        return value


@final
class ProcessGraphCache:
    __slots__ = ("_bindings", "_graphs", "_type_models", "_versions")

    def __init__(
        self,
        *,
        maximum_item_versions: int = MAXIMUM_CACHED_ITEM_VERSIONS,
        maximum_graphs: int = MAXIMUM_CACHED_GRAPHS,
    ) -> None:
        self._versions: _BoundedCache[VersionRef, tuple[Quad, ...]] = _BoundedCache(
            maximum_item_versions
        )
        self._graphs: _BoundedCache[tuple[CollectionVersionRef, Hashable], bytes] = _BoundedCache(
            maximum_graphs
        )
        self._bindings: _BoundedCache[CollectionVersionRef, object] = _BoundedCache(
            MAXIMUM_CACHED_BINDINGS
        )
        self._type_models: _BoundedCache[CollectionVersionRef, TypeModel] = _BoundedCache(
            MAXIMUM_CACHED_TYPE_MODELS
        )

    def version_quads(
        self, reference: VersionRef, build: Callable[[], tuple[Quad, ...]]
    ) -> tuple[Quad, ...]:
        return self._versions.get_or_build(reference, build)

    def graph(
        self, reference: CollectionVersionRef, inputs: Hashable, build: Callable[[], bytes]
    ) -> bytes:
        return self._graphs.get_or_build((reference, inputs), build)

    def bindings[BindingsT](
        self, reference: CollectionVersionRef, build: Callable[[], BindingsT]
    ) -> BindingsT:
        """A content version's bindings; content versions are immutable, so never stale."""
        return cast("BindingsT", self._bindings.get_or_build(reference, build))

    def type_model(
        self, reference: CollectionVersionRef, build: Callable[[], TypeModel]
    ) -> TypeModel:
        """A content version's type model: its pins are part of it, so never stale."""
        return self._type_models.get_or_build(reference, build)
