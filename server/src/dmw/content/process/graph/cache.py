"""The process graph's cache (process-governance.md PG-2): derived data, rebuilt on demand,
never written to Git or the database.

The kernel's bounded tables, each building a key once at a time: each item version's quads
by its `VersionRef` (a new commit rebuilds only changed items), each content version's
finished bytes by its `CollectionVersionRef` and whatever else went into them (the
curators, the library versions), each content version's bindings (PG-5), which every
selector resolution and process check reads, each content version's type model, the
data types of its pinned closure (ADR-0032 D1), and the reading of each module version that
is a version of the DMW process ontology, which every closure that pins it needs (F73), and
whether each module version is a version of DMW's terms vocabulary (J-15 a).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, cast, final

from dmw.kernel.bounded_cache import BoundedCache

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.kernel.rdf import Quad
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

MAXIMUM_CACHED_ITEM_VERSIONS: Final = 20_000
MAXIMUM_CACHED_GRAPHS: Final = 64
MAXIMUM_CACHED_BINDINGS: Final = 512
MAXIMUM_CACHED_TYPE_MODELS: Final = 64
MAXIMUM_CACHED_CORE_MODULES: Final = 8


@final
class ProcessGraphCache:
    __slots__ = (
        "_bindings",
        "_core_modules",
        "_graphs",
        "_terms_modules",
        "_type_models",
        "_versions",
    )

    def __init__(
        self,
        *,
        maximum_item_versions: int = MAXIMUM_CACHED_ITEM_VERSIONS,
        maximum_graphs: int = MAXIMUM_CACHED_GRAPHS,
    ) -> None:
        self._versions: BoundedCache[VersionRef, tuple[Quad, ...]] = BoundedCache(
            maximum_item_versions
        )
        self._graphs: BoundedCache[tuple[CollectionVersionRef, Hashable], bytes] = BoundedCache(
            maximum_graphs
        )
        self._bindings: BoundedCache[CollectionVersionRef, object] = BoundedCache(
            MAXIMUM_CACHED_BINDINGS
        )
        self._type_models: BoundedCache[CollectionVersionRef, TypeModel] = BoundedCache(
            MAXIMUM_CACHED_TYPE_MODELS
        )
        self._core_modules: BoundedCache[VersionRef, object] = BoundedCache(
            MAXIMUM_CACHED_CORE_MODULES
        )
        self._terms_modules: BoundedCache[VersionRef, bool] = BoundedCache(
            MAXIMUM_CACHED_ITEM_VERSIONS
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

    def core_module[ReadingT](
        self, reference: VersionRef, build: Callable[[], ReadingT]
    ) -> ReadingT:
        """An ontology module version read as the DMW process ontology; item versions are
        immutable, so never stale."""
        return cast("ReadingT", self._core_modules.get_or_build(reference, build))

    def terms_module(self, reference: VersionRef, build: Callable[[], bool]) -> bool:
        """Whether a module version is a version of DMW's terms vocabulary; never stale."""
        return self._terms_modules.get_or_build(reference, build)
