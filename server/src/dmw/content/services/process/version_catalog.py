"""What a content version sees, nearest first (process-governance.md PG-5): the one catalog.

The content version, then the library versions its bindings pin (`walk_pins`), opened one at a
time as a lookup reaches them. Runs, definition checks, listings and role lookups all ask it:
an item by id or blob, every item of a kind, the item a role names, the steps that build a
role. Synchronous and short-lived, for one worker-thread task.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.process.bindings import LibraryUnavailableError, UnavailableLibrary
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.definition_values import RoleItemSelector
from dmw.content.process.steps import StepContent
from dmw.content.process.tool_steps import ProposalTarget, ToolStepDefinition
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.project.item_kinds import ProjectItemKind, item_paths
from dmw.content.project.project_repository import item_versions
from dmw.content.project.rdf_item_files import read_rdf_item_header
from dmw.content.services.process.project_libraries import LibraryVersion, bindings_at, walk_pins
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from dmw.content.process.bindings import ProjectBindings
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import CollectionId, ItemId, ProjectId
    from dmw.kernel.refs import GitObjectId

MAXIMUM_LIBRARY_OPENS: Final = 64
"""Library repositories one reference search opens at most, over the whole closure."""


type Module = tuple[CollectionVersionRef, VersionStore]
"""A content version and its repository."""


@dataclass(frozen=True, slots=True)
class CatalogItem:
    """An item a content version sees, at the exact version it is (NFR-16)."""

    reference: VersionRef
    library: LibraryVersion | None
    """The pinned library it comes from; `None` for the content version's own."""
    content: bytes
    """Its stored file."""

    @property
    def library_project(self) -> ProjectId | None:
        """The project of the pinned library it comes from; `None` for the version's own."""
        return None if self.library is None else self.library.project_id


@dataclass(frozen=True, slots=True)
class BoundItem:
    """The item a role names (PG-5)."""

    item_id: ItemId
    reference: VersionRef | None
    """Its version where the content version or a pinned library holds it; `None`: bound,
    but not there."""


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
        ontology (`process`: a release of it, or an extension of it, ADR-0029 V-c)."""
        return read_rdf_item_header(self.content).graph or CheckedGraph.MODEL


@dataclass(frozen=True, slots=True)
class RoleBuilder:
    """A tool step that proposes its output as the item bound to a role (ADR-0044)."""

    step: CatalogItem
    output: str
    """The step output it proposes."""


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
        found = self.own_item(searched, item_id)
        if found is not None:
            return found
        for library, library_store in self._libraries():
            found = _library_read(
                library, _stored_item, library_store, library.version.commit, searched, item_id
            )
            if found is not None:
                return found
        return None

    def own_item(self, kinds: Iterable[ProjectItemKind], item_id: ItemId) -> VersionRef | None:
        """The version an item of one of `kinds` has in the content version's own tree, never
        a library's: what a change set of the project can replace."""
        version, store = self.own
        return _stored_item(store, version.commit, tuple(kinds), item_id)

    def modules(self) -> Iterator[tuple[CollectionVersionRef, LibraryVersion | None]]:
        """The content version, then each library version it pins, nearest first, each
        opened as it is reached."""
        yield self.own[0], None
        for library, _store in self._libraries():
            yield library.version, library

    def items(self, kind: ProjectItemKind) -> Iterator[CatalogItem]:
        """Every item of `kind` the content version sees: its own, then each pinned library
        version's, each module in creation order."""
        version, store = self.own
        for reference, content in item_versions(store, version.commit, kind).items():
            yield CatalogItem(reference, None, content)
        for library, library_store in self._libraries():
            files = _library_read(
                library, item_versions, library_store, library.version.commit, kind
            )
            for reference, content in files.items():
                yield CatalogItem(reference, library, content)

    def role_item(self, role: str, kinds: Iterable[ProjectItemKind]) -> BoundItem | None:
        """The item of one of `kinds` the project binds to `role`, where it holds it or a
        pinned library does; `None` only if it binds nothing to the role (PG-5)."""
        bindings = self._bindings()
        item_id = None if bindings is None else bindings.bound_item(role)
        if item_id is None:
            return None
        return BoundItem(item_id, self.stored_item(kinds, item_id))

    def builders(self, role: str, kind: ProjectItemKind) -> Iterator[RoleBuilder]:
        """The tool steps the content version sees that propose their output as the item of
        `kind` bound to `role`: what can build or rebuild it (ADR-0044)."""
        for item in self.items(ProjectItemKind.STEP):
            content = parse_definition(item.content).content
            definition = content.definition if isinstance(content, StepContent) else None
            propose = definition.propose if isinstance(definition, ToolStepDefinition) else None
            target = None if propose is None else propose.target
            if (
                propose is not None
                and isinstance(target, ProposalTarget)
                and target.kind is kind
                and isinstance(target.item, RoleItemSelector)
                and target.item.role == role
            ):
                yield RoleBuilder(item, propose.output)

    def own_ontology_modules(self) -> Iterator[OntologyModuleVersion]:
        """The content version's own ontology modules; no library is opened."""
        version, store = self.own
        for reference, content in item_versions(
            store, version.commit, ProjectItemKind.ONTOLOGY_MODULE
        ).items():
            yield OntologyModuleVersion(reference, None, content)

    def ontology_modules(self) -> Iterator[OntologyModuleVersion]:
        """The ontology modules of the content version, then of each library version it
        pins: its pinned closure's (ADR-0029 V-c). `model_closure.py` reads them."""
        for item in self.items(ProjectItemKind.ONTOLOGY_MODULE):
            yield OntologyModuleVersion(item.reference, item.library, item.content)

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


def library_blob_reader_at(
    context: ContentContext, collection_id: CollectionId, store: VersionStore
) -> Callable[[GitObjectId], Callable[[GitObjectId], bytes | None]]:
    """For a commit of the collection, a reader of the blobs found where a run finds them with
    the libraries that commit pins (`library_edits.py` reads a library edit's version so)."""
    return lambda commit: (
        searched_modules(context, CollectionVersionRef(collection_id, commit), store).read_blob
    )


def searched_modules_with(
    context: ContentContext, own: Module, bindings: ProjectBindings | None
) -> SearchedModules:
    """A content version and the library versions `bindings` pin: those a commit on it
    writes, or else those it has."""
    return SearchedModules(context, own, lambda: bindings)
