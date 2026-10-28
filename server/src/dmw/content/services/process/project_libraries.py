"""A project's bindings and the library versions it pins (process-governance.md PG-5).

The bindings are the project's one artifact of schema `dmw-bindings/1` (`bindings.py`).
Read at a content version, they say which library content versions the project depends
on, transitively, and which of its items fill each role. Everything here reads; a pin or a
role changes only through a reviewed change set of the project.

- `library_closure(context, version)`: the pinned library versions, the libraries' own
  pins included, nearest first, each library once. Synchronous, for worker threads.
- `searched_modules(context, version)`: where references made at a content version
  resolve, for runs and definition checks alike: the version, then that closure.
- `resolve_role(version, role)`: the item a role names, as a floating selector would.
- `may_reference(project_id, reference)`: whether a project's references may name an exact
  version: its own, or what the library versions its `main` pins hold (M-3, JD-2).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.process.artifacts import parse_artifact
from dmw.content.process.bindings import (
    BINDINGS_SCHEMA,
    BindingsAt,
    LibraryUnavailableError,
    ModuleKind,
    ProjectBindings,
    UnavailableLibrary,
    module_of,
)
from dmw.content.project.bindings_edits import bindings_changes
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.project.item_kinds import ITEM_KIND_LAYOUTS, ProjectItemKind, item_paths
from dmw.content.project.project_repository import ontology_module_versions, read_item_version
from dmw.content.project.rdf_item_files import read_rdf_item_header
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.process_repository import (
    MAXIMUM_REVIEWED_HISTORY,
    is_reviewed,
)
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence

    from pydantic import JsonValue

    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import CollectionId, ItemId, ProjectId
    from dmw.kernel.refs import GitObjectId

MAXIMUM_LIBRARY_DEPTH: Final = 8
"""Libraries pinning libraries: how deep the closure is followed."""
MAXIMUM_LIBRARY_OPENS: Final = 64
"""Library repositories one reference search opens at most, over the whole closure."""
_JSON_SUFFIX: Final = ".json"


@dataclass(frozen=True, slots=True)
class LibraryVersion:
    """A library content version a project depends on, directly or through a library."""

    project_id: ProjectId
    version: CollectionVersionRef


def read_bindings(store: VersionStore, commit: GitObjectId) -> BindingsAt | None:
    """The bindings artifact in the commit's tree; `None` if there is none. A project has
    one; a second is a stored-content error."""
    found: list[BindingsAt] = []
    directory = ITEM_KIND_LAYOUTS[ProjectItemKind.ARTIFACT].directory
    for stored in store.list_files(commit, directory):
        if not stored.path.text.endswith(_JSON_SUFFIX):
            continue
        content = required_blob(store, stored.blob)
        if json.loads(content).get("schema") != BINDINGS_SCHEMA:
            continue
        artifact = parse_artifact(content)
        found.append(
            BindingsAt(
                reference=VersionRef(item_id=artifact.item_id, version=stored.blob),
                bindings=ProjectBindings.model_validate(artifact.content.content),
            )
        )
    if len(found) > 1:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            f"A content version holds more than one {BINDINGS_SCHEMA} artifact.",
            details={"references": [str(at.reference) for at in found]},
        )
    return found[0] if found else None


def bindings_at(
    context: ContentContext, version: CollectionVersionRef, store: VersionStore | None = None
) -> BindingsAt | None:
    """The bindings at a content version, cached (content versions never change); `store`
    is its repository if the caller has it open."""
    return context.process_graphs.bindings(
        version,
        lambda: read_bindings(store or context.open_store(version.collection_id), version.commit),
    )


def library_closure(
    context: ContentContext, version: CollectionVersionRef
) -> tuple[LibraryVersion, ...]:
    """Every library version a content version depends on, nearest first, each library
    once: the nearest pin wins, as an import closure resolves it. Synchronous."""
    found = bindings_at(context, version)

    def bindings_of(library: LibraryVersion) -> ProjectBindings | None:
        pinned = bindings_at(context, library.version)
        return None if pinned is None else pinned.bindings

    pins = walk_pins(None if found is None else found.bindings, version.collection_id, bindings_of)
    return tuple(pins)


def walk_pins(
    bindings: ProjectBindings | None,
    collection_id: CollectionId,
    bindings_of: Callable[[LibraryVersion], ProjectBindings | None],
) -> Iterator[LibraryVersion]:
    """The library versions the bindings of collection `collection_id` depend on, nearest
    first, each library once. Lazy: the libraries of one level are read (`bindings_of`)
    only once the caller has used up the level before."""
    seen: set[ProjectId] = set()
    level = [] if bindings is None else [bindings]
    for _depth in range(MAXIMUM_LIBRARY_DEPTH):
        following: list[LibraryVersion] = []
        for current in level:
            for project_id, pinned in sorted(
                current.library_versions.items(), key=lambda pin: str(pin[0])
            ):
                if project_id not in seen and pinned.collection_id != collection_id:
                    seen.add(project_id)
                    library = LibraryVersion(project_id, pinned)
                    following.append(library)
                    yield library
        level = [found for library in following if (found := bindings_of(library)) is not None]
        if not level:
            return


type Module = tuple[CollectionVersionRef, VersionStore]
"""A content version and its repository."""


@dataclass(frozen=True, slots=True)
class OntologyModuleVersion:
    """An ontology module of a pinned closure, at the exact version it is (NFR-16)."""

    reference: VersionRef
    library: LibraryVersion | None
    """The pinned library it comes from; `None` for the content version's own."""
    content: bytes

    @property
    def graph(self) -> CheckedGraph:
        """What it extends, from its header: the domain model (`model`), or the DMW process
        ontology (`process`, ADR-0029 V-c). An ontology module's header cannot say
        `process` yet, so every module is `model` today."""
        return read_rdf_item_header(self.content).graph or CheckedGraph.MODEL


@final
class SearchedModules:
    """Where a reference made at a content version resolves, at a run and in the definition
    checks alike: the content version, then the library versions it pins, nearest first
    (PG-5). The libraries are opened one at a time, as a lookup reaches them, each once
    per search and at most `MAXIMUM_LIBRARY_OPENS` in all. A library that cannot be read
    raises `LibraryUnavailableError`, never "not found". Synchronous and short-lived, for
    one worker-thread task."""

    __slots__ = ("_bindings", "_context", "_failure", "_opened", "_pins", "own")

    def __init__(
        self,
        context: ContentContext,
        own: Module,
        bindings: Callable[[], ProjectBindings | None],
    ) -> None:
        self._context = context
        self.own = own
        self._bindings = bindings
        self._pins: Iterator[LibraryVersion] | None = None
        self._opened: list[tuple[LibraryVersion, VersionStore]] = []
        self._failure: LibraryUnavailableError | None = None

    def read_blob(self, blob: GitObjectId) -> bytes | None:
        """The blob from the first module that holds it: a pinned reference."""
        found = self.own[1].read_blob(blob)
        if found is not None:
            return found
        for library, store in self._libraries():
            found = _library_read(library, store.read_blob, blob)
            if found is not None:
                return found
        return None

    def stored_item(self, kinds: Iterable[ProjectItemKind], item_id: ItemId) -> VersionRef | None:
        """The version an item of one of `kinds` has in the first module whose tree holds it:
        a floating reference."""
        searched = tuple(kinds)
        version, store = self.own
        found = _stored_item(store, version.commit, searched, item_id)
        if found is not None:
            return found
        for library, library_store in self._libraries():
            found = _library_read(
                library, _stored_item, library_store, library.version.commit, searched, item_id
            )
            if found is not None:
                return found
        return None

    def own_ontology_modules(self) -> Iterator[OntologyModuleVersion]:
        """The content version's own ontology modules; no library is opened."""
        version, store = self.own
        for reference, content in ontology_module_versions(store, version.commit).items():
            yield OntologyModuleVersion(reference, None, content)

    def ontology_modules(self) -> Iterator[OntologyModuleVersion]:
        """The ontology modules of the content version, then of each library version it
        pins: its pinned closure's (ADR-0029 V-c). `model_closure.py` reads them."""
        yield from self.own_ontology_modules()
        for library, library_store in self._libraries():
            files = _library_read(
                library, ontology_module_versions, library_store, library.version.commit
            )
            for reference, content in files.items():
                yield OntologyModuleVersion(reference, library, content)

    def _libraries(self) -> Iterator[tuple[LibraryVersion, VersionStore]]:
        """The pinned libraries opened so far, then the next ones as they are asked for."""
        index = 0
        while True:
            while index < len(self._opened):
                yield self._opened[index]
                index += 1
            if self._failure is not None:
                raise self._failure
            if self._pins is None:
                own_collection = self.own[0].collection_id
                self._pins = walk_pins(self._bindings(), own_collection, self._library_bindings)
            try:
                library = next(self._pins, None)
                if library is None:
                    return
                self._opened.append((library, self._open(library)))
            except LibraryUnavailableError as error:
                self._failure = error
                raise

    def _open(self, library: LibraryVersion) -> VersionStore:
        if len(self._opened) >= MAXIMUM_LIBRARY_OPENS:
            raise LibraryUnavailableError(
                UnavailableLibrary(
                    library.project_id,
                    library.version,
                    f"one search opens at most {MAXIMUM_LIBRARY_OPENS} library repositories",
                ),
                cause=None,
            )
        try:
            return self._context.open_store(library.version.collection_id)
        except DmwError as error:
            reason = (
                "its repository does not exist"
                if error.code is ErrorCode.RESOURCE_NOT_FOUND
                else "its repository cannot be opened"
            )
            raise LibraryUnavailableError(
                UnavailableLibrary(library.project_id, library.version, reason), cause=error
            ) from error

    def _library_bindings(self, library: LibraryVersion) -> ProjectBindings | None:
        """The bindings of a library this search opened, read with its open store."""
        store = next(opened for found, opened in self._opened if found == library)
        found = _library_read(library, bindings_at, self._context, library.version, store)
        return None if found is None else found.bindings


def _stored_item(
    store: VersionStore, commit: GitObjectId, kinds: tuple[ProjectItemKind, ...], item_id: ItemId
) -> VersionRef | None:
    for kind in kinds:
        for path in item_paths(kind, item_id):
            stored = store.read_file(commit, path)
            if stored is not None:
                return VersionRef(item_id=item_id, version=stored.blob)
    return None


def _library_read[**P, T](
    library: LibraryVersion, read: Callable[P, T], *args: P.args, **kwargs: P.kwargs
) -> T:
    """`read` of a pinned library's repository; its failure is the library's."""
    try:
        return read(*args, **kwargs)
    except LibraryUnavailableError:
        raise
    except DmwError as error:
        raise LibraryUnavailableError(
            UnavailableLibrary(
                library.project_id, library.version, "its repository cannot be read"
            ),
            cause=error,
        ) from error


def searched_modules(
    context: ContentContext, version: CollectionVersionRef, store: VersionStore | None = None
) -> SearchedModules:
    """The content version and the library versions its bindings pin; `store` is its
    repository if the caller has it open."""
    own = (version, store or context.open_store(version.collection_id))

    def bindings() -> ProjectBindings | None:
        found = bindings_at(context, version, own[1])
        return None if found is None else found.bindings

    return SearchedModules(context, own, bindings)


def searched_modules_with(
    context: ContentContext, own: Module, bindings: ProjectBindings | None
) -> SearchedModules:
    """A content version and the library versions `bindings` pin: those a commit on it
    writes, or else those it has."""
    return SearchedModules(context, own, lambda: bindings)


@final
class ProjectLibraryService:
    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def bindings(self, version: CollectionVersionRef) -> BindingsAt | None:
        """The project's bindings at a content version; `None` if it has none."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        return await in_worker_thread(lambda: bindings_at(self._context, version))

    async def module_kind(self, version: CollectionVersionRef) -> ModuleKind:
        found = await self.bindings(version)
        return module_of(None if found is None else found.bindings)

    async def library_versions(self, version: CollectionVersionRef) -> tuple[LibraryVersion, ...]:
        """Every library version the content version depends on, nearest first."""
        return await in_worker_thread(lambda: library_closure(self._context, version))

    async def resolve_role(self, version: CollectionVersionRef, role: str) -> ItemId:
        """The item the project binds to `role` at its content version; a missing role is
        `RESOURCE_NOT_FOUND` with `resource_kind: role` (PG-5's `role_unbound`)."""
        found = await self.bindings(version)
        item_id = None if found is None else found.bindings.bound_item(role)
        if item_id is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                f"The project binds no item to the role '{role}'. Bind it in the project's "
                f"bindings ({BINDINGS_SCHEMA}).",
                details={"resource_kind": "role", "role": role},
            )
        return item_id

    async def latest_library_versions(self, project_id: ProjectId) -> tuple[LibraryVersion, ...]:
        """The library versions the project's `main` depends on."""
        own = await self._own_content(project_id)
        return () if own is None else await self.library_versions(own)

    async def may_reference(
        self, project_id: ProjectId, reference: VersionRef | SegmentRef | CollectionVersionRef
    ) -> bool:
        """Whether the project's references may name this exact version (security review
        M-3, JD-2): anything of its own collections, or what a library version its `main`
        pins holds, directly or through a library. Of a library that is an item version in
        the pinned commit's tree or the first-parent history before it, merged there by
        the library's curators (P-5's `is_reviewed`), or a commit on that history. The
        library's drafts and its versions after the pin are not the project's."""
        record = await self._collection_of(reference)
        if record is None:
            return False
        if record.project_id == project_id:
            return True
        if record.kind is not CollectionKind.PROJECT_CONTENT or isinstance(reference, SegmentRef):
            return False
        pinned = next(
            (
                library.version
                for library in await self.latest_library_versions(project_id)
                if library.version.collection_id == record.collection_id
            ),
            None,
        )
        return pinned is not None and await in_worker_thread(
            lambda: _pinned_version_holds(self._context, pinned, reference)
        )

    async def _collection_of(
        self, reference: VersionRef | SegmentRef | CollectionVersionRef
    ) -> CollectionRecord | None:
        await self._context.records.ensure_ready()
        match reference:
            case CollectionVersionRef():
                collection_id: CollectionId | None = reference.collection_id
            case SegmentRef():
                collection_id = await self._context.records.item_locations.collection_of(
                    reference.document.item_id
                )
            case VersionRef():
                collection_id = await self._context.records.item_locations.collection_of(
                    reference.item_id
                )
        if collection_id is None:
            return None
        return await self._context.records.collections.find(collection_id)

    async def require_valid_pins(
        self, collection_id: CollectionId, edits: Sequence[ItemEdit]
    ) -> None:
        """Refuse bindings whose library pins do not resolve: each names another project's
        content at a commit it has, and that project declares itself a library. A project
        never pins itself, and the closure never comes back to it (PS-11, no cycles).
        `DEFINITION_INVALID` listing every problem."""
        problems: list[JsonValue] = []
        for change in bindings_changes(edits):
            if change.bindings is None:
                continue
            for project_id, pinned in change.bindings.library_versions.items():
                message = await self._pin_problem(collection_id, project_id, pinned)
                if message is not None:
                    path = f"edits.{change.edit_index}.content.content.libraries.{project_id}"
                    problems.append({"path": path, "message": message})
        if problems:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                f"The bindings have {len(problems)} problem(s); see details.problems.",
                details={"problems": problems},
            )

    async def _pin_problem(
        self, collection_id: CollectionId, project_id: ProjectId, pinned: CollectionVersionRef
    ) -> str | None:
        await self._context.records.ensure_ready()
        record = await self._context.records.collections.find(pinned.collection_id)
        if record is None or record.kind is not CollectionKind.PROJECT_CONTENT:
            return "No project content has this collection ID."
        if record.project_id != project_id or pinned.collection_id == collection_id:
            return "Name another project's own content: a project never pins itself."
        store = self._context.open_store(pinned.collection_id)
        if await in_worker_thread(lambda: store.commit_summary(pinned.commit)) is None:
            return "The library has no version with this commit."
        if await self.module_kind(pinned) is not ModuleKind.LIBRARY:
            return f"The pinned project is no library: its {BINDINGS_SCHEMA} says module: library."
        closure = await self.library_versions(pinned)
        if any(library.version.collection_id == collection_id for library in closure):
            return "The library depends on this project; libraries never depend on projects."
        return None

    async def _own_content(self, project_id: ProjectId) -> CollectionVersionRef | None:
        await self._context.records.ensure_ready()
        records = await self._context.records.collections.list_for_project(
            project_id, CollectionKind.PROJECT_CONTENT
        )
        if not records:
            return None
        collection_id = records[0].collection_id
        head = await in_worker_thread(
            lambda: self._context.open_store(collection_id).read_reference(
                self._context.main_branch
            )
        )
        return None if head is None else CollectionVersionRef(collection_id, head)


def _pinned_version_holds(
    context: ContentContext,
    pinned: CollectionVersionRef,
    reference: VersionRef | CollectionVersionRef,
) -> bool:
    """Whether the pinned library version holds the reference: a commit on its first-parent
    history, or an item version in its tree or that history (P-5's `is_reviewed`)."""
    store = context.open_store(pinned.collection_id)
    if isinstance(reference, CollectionVersionRef):
        history = store.first_parent_history(pinned.commit, MAXIMUM_REVIEWED_HISTORY)
        return any(commit.commit == reference.commit for commit in history)
    item = read_item_version(store, reference, context.item_files)
    return item is not None and is_reviewed(store, pinned.commit, item.kind, reference)
