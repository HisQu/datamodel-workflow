"""A project's preflight for the DMW process ontology 1.0.0, read from DMW's stores (V21,
AR-01): what `preflight_project` needs around a content version, the libraries it pins and
their pinned closures, each judged current through what it reaches (`reached_through`).
Holds the two caches the upgrade's reads share: currentness by blob, and completed
preflights by their inputs' versions, which never change, built in a worker thread."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import model_closure, version_types
from dmw.content.services.process.project_libraries import library_closure
from dmw.content.upgrades.process_ontology_1.currentness import KnownAnswers, is_current
from dmw.content.upgrades.process_ontology_1.preflight import (
    PinnedLibrary,
    ProjectPreflight,
    preflight_project,
    reached_through,
)
from dmw.kernel.bounded_cache import BoundedCache

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import CollectionVersionRef

_CACHED_PREFLIGHTS: Final = 256
_KNOWN_BLOBS: Final = 100_000


@final
class PreflightReads:
    __slots__ = ("_context", "_known", "_libraries", "_preflights", "_project_content")

    def __init__(
        self,
        context: ContentContext,
        *,
        project_content: ProjectContentService,
        libraries: ProjectLibraryService,
    ) -> None:
        self._context = context
        self._project_content = project_content
        self._libraries = libraries
        self._known = KnownAnswers()
        """Whether each item file, by blob and data types, needs a next version
        (`is_current`)."""
        self._preflights: BoundedCache[tuple[str, ...], ProjectPreflight] = BoundedCache(
            _CACHED_PREFLIGHTS
        )

    async def closure_is_current(self, version: CollectionVersionRef) -> bool:
        """Whether the content version and every library version its pinned closure holds
        are current, what each pins read across all of them."""
        closure = (
            version,
            *(pin.version for pin in await self._libraries.library_versions(version)),
        )

        def all_current() -> bool:
            stores = [self._context.open_store(at.collection_id) for at in closure]
            return all(
                self.is_current(store, at, stores)
                for store, at in zip(stores, closure, strict=True)
            )

        return await in_worker_thread(all_current)

    async def preflight_at(
        self,
        version: CollectionVersionRef,
        *,
        only: frozenset[ItemId] | None = None,
        moved: Mapping[str, str] | None = None,
    ) -> ProjectPreflight:
        """The preflight at `version` (`preflight_project`), with what it reads around it;
        with `only` and `moved`, of an open change set's items after the system change."""
        bindings = await self._libraries.bindings(version)
        pinned = {} if bindings is None else dict(bindings.bindings.library_versions)
        latest = {
            library: await self._project_content.latest_version(library) for library in pinned
        }
        # Content versions never change: a preflight is one of its inputs' versions.
        key = (
            str(version),
            *sorted(str(latest_version) for latest_version in latest.values()),
            *sorted(str(item) for item in only or ()),
            *sorted(f"{old}>{new}" for old, new in (moved or {}).items()),
        )

        def read() -> ProjectPreflight:
            closure = library_closure(self._context, version)
            closures_of = {
                library: library_closure(self._context, pin) for library, pin in pinned.items()
            }
            store = self._context.open_store(version.collection_id)
            opened = {version.collection_id: store}

            def open_store(at: CollectionVersionRef) -> VersionStore:
                if at.collection_id not in opened:
                    opened[at.collection_id] = self._context.open_store(at.collection_id)
                return opened[at.collection_id]

            def all_current(
                versions: Iterable[CollectionVersionRef], closure_of: Sequence[CollectionVersionRef]
            ) -> bool:
                """Each of `versions` current, what it pins read across `closure_of`."""
                others = [open_store(at) for at in closure_of]
                return all(self.is_current(open_store(at), at, others) for at in versions)

            members = [member.version for member in closure]
            through = reached_through(pinned, closure, closures_of)
            libraries: list[PinnedLibrary] = []
            for library, pin in pinned.items():
                newest = (
                    latest[library],
                    *(m.version for m in library_closure(self._context, latest[library])),
                )
                libraries.append(
                    PinnedLibrary(
                        project_id=library,
                        pinned=pin,
                        latest=latest[library],
                        store=open_store(pin),
                        pinned_is_current=all_current((pin, *through[library]), members),
                        latest_is_current=all_current(newest, newest),
                    )
                )
            return preflight_project(
                store,
                version,
                self._context.item_files,
                libraries=libraries,
                closure_stores=[open_store(at) for at in members],
                closure_modules=lambda: tuple(
                    model_closure(self._context, version, store).modules()
                ),
                types=version_types(self._context, version, store),
                only=only,
                moved=moved,
            )

        return await in_worker_thread(partial(self._preflights.get_or_build, key, read))

    def is_current(
        self,
        store: VersionStore,
        version: CollectionVersionRef,
        others: Sequence[VersionStore] = (),
    ) -> bool:
        """Whether the content version is current (`is_current`), read with its own data
        types; synchronous."""
        if len(self._known) > _KNOWN_BLOBS:
            self._known.clear()
        types = version_types(self._context, version, store)
        return is_current(
            store, version.commit, self._context.item_files, self._known, others, types=types
        )
