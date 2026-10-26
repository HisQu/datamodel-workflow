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
- `may_read(project_id, collection_id)`: whether a project's references may name items of
  a collection: its own, or a library its `main` pins (security review M-3, extended).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.process.artifacts import ArtifactContent, parse_artifact
from dmw.content.process.bindings import (
    BINDINGS_SCHEMA,
    ModuleKind,
    ProjectBindings,
    project_bindings_of,
)
from dmw.content.project.item_kinds import ITEM_KIND_LAYOUTS, ProjectItemKind, item_paths
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence

    from pydantic import JsonValue

    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import CollectionId, ItemId, ProjectId
    from dmw.kernel.refs import GitObjectId

MAXIMUM_LIBRARY_DEPTH: Final = 8
"""Libraries pinning libraries: how deep the closure is followed."""
_JSON_SUFFIX: Final = ".json"


@dataclass(frozen=True, slots=True)
class BindingsAt:
    """A project's bindings artifact at one content version."""

    reference: VersionRef
    bindings: ProjectBindings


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


def bindings_after(edits: Sequence[ItemEdit], current: BindingsAt | None) -> ProjectBindings | None:
    """The bindings a project has once `edits` apply: those an edit writes, else those at
    the base."""
    for item_edit in reversed(edits):
        content = getattr(item_edit, "content", None)
        written = project_bindings_of(content) if isinstance(content, ArtifactContent) else None
        if written is not None:
            return written
    return None if current is None else current.bindings


def module_of(bindings: ProjectBindings | None) -> ModuleKind:
    """The module kind the bindings declare; a project without bindings is a project."""
    return ModuleKind.PROJECT if bindings is None else bindings.module


def pinned_projects(edits: Sequence[ItemEdit]) -> frozenset[ProjectId]:
    """The library projects the bindings that `edits` write pin: whoever proposes them must
    be allowed to read each one (Q-98, built provisionally)."""
    return frozenset(
        project_id
        for item_edit in edits
        if isinstance(content := getattr(item_edit, "content", None), ArtifactContent)
        and (written := project_bindings_of(content)) is not None
        for project_id in written.library_versions
    )


def bindings_at(context: ContentContext, version: CollectionVersionRef) -> BindingsAt | None:
    """The bindings at a content version, cached (content versions never change)."""
    return context.process_graphs.bindings(
        version,
        lambda: read_bindings(context.open_store(version.collection_id), version.commit),
    )


def library_closure(
    context: ContentContext, version: CollectionVersionRef
) -> tuple[LibraryVersion, ...]:
    """Every library version a content version depends on, nearest first, each library
    once: the nearest pin wins, as an import closure resolves it. Synchronous."""
    found = bindings_at(context, version)
    return pins_closure(context, None if found is None else found.bindings, version.collection_id)


def pins_closure(
    context: ContentContext, bindings: ProjectBindings | None, collection_id: CollectionId
) -> tuple[LibraryVersion, ...]:
    """Every library version the bindings of collection `collection_id` depend on, as
    `library_closure` orders them."""
    closure: dict[ProjectId, LibraryVersion] = {}
    frontier = [] if bindings is None else [bindings]
    for _depth in range(MAXIMUM_LIBRARY_DEPTH):
        following: list[CollectionVersionRef] = []
        for current in frontier:
            for project_id, pinned in sorted(current.library_versions.items()):
                if project_id not in closure and pinned.collection_id != collection_id:
                    closure[project_id] = LibraryVersion(project_id, pinned)
                    following.append(pinned)
        frontier = [
            found.bindings
            for pinned in following
            if (found := bindings_at(context, pinned)) is not None
        ]
        if not frontier:
            break
    return tuple(closure.values())


type Module = tuple[CollectionVersionRef, VersionStore]
"""A content version and its repository."""


@final
class SearchedModules:
    """Where a reference made at a content version resolves, at a run and in the definition
    checks alike: the content version, then the library versions it pins, nearest first
    (PG-5). The pins are read and the libraries opened only once a lookup gets past the
    content version itself. Synchronous and short-lived, for one worker-thread task."""

    __slots__ = ("_context", "_libraries", "_library_modules", "own")

    def __init__(
        self,
        context: ContentContext,
        own: Module,
        libraries: Callable[[], Sequence[LibraryVersion]],
    ) -> None:
        self._context = context
        self.own = own
        self._libraries = libraries
        self._library_modules: tuple[Module, ...] | None = None

    def read_blob(self, blob: GitObjectId) -> bytes | None:
        """The blob from the first module that holds it: a pinned reference."""
        return next(
            (found for _, store in self._modules() if (found := store.read_blob(blob)) is not None),
            None,
        )

    def stored_item(self, kinds: Iterable[ProjectItemKind], item_id: ItemId) -> VersionRef | None:
        """The version an item of one of `kinds` has in the first module whose tree holds it:
        a floating reference."""
        searched_kinds = tuple(kinds)
        for version, store in self._modules():
            for kind in searched_kinds:
                for path in item_paths(kind, item_id):
                    stored = store.read_file(version.commit, path)
                    if stored is not None:
                        return VersionRef(item_id=item_id, version=stored.blob)
        return None

    def _modules(self) -> Iterator[Module]:
        yield self.own
        if self._library_modules is None:
            self._library_modules = tuple(
                (library.version, self._context.open_store(library.version.collection_id))
                for library in self._libraries()
            )
        yield from self._library_modules


def searched_modules(
    context: ContentContext, version: CollectionVersionRef, store: VersionStore | None = None
) -> SearchedModules:
    """The content version and the library versions its bindings pin; `store` is its
    repository if the caller has it open."""
    own = (version, store or context.open_store(version.collection_id))
    return SearchedModules(context, own, lambda: library_closure(context, version))


def searched_modules_with(
    context: ContentContext, own: Module, bindings: ProjectBindings | None
) -> SearchedModules:
    """A content version and the library versions `bindings` pin: those a commit on it
    writes, or else those it has."""
    collection_id = own[0].collection_id
    return SearchedModules(context, own, lambda: pins_closure(context, bindings, collection_id))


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

    async def may_read(self, project_id: ProjectId, collection_id: CollectionId) -> bool:
        """Whether the project's references may name items of this collection: one of its
        own, or the content of a library its `main` depends on (M-3, PG-5)."""
        await self._context.records.ensure_ready()
        record = await self._context.records.collections.find(collection_id)
        if record is None:
            return False
        if record.project_id == project_id:
            return True
        if record.kind is not CollectionKind.PROJECT_CONTENT:
            return False
        return any(
            library.version.collection_id == collection_id
            for library in await self.latest_library_versions(project_id)
        )

    async def require_valid_pins(
        self, collection_id: CollectionId, edits: Sequence[ItemEdit]
    ) -> None:
        """Refuse bindings whose library pins do not resolve: each names another project's
        content at a commit it has, and that project declares itself a library. A project
        never pins itself, and the closure never comes back to it (PS-11, no cycles).
        `DEFINITION_INVALID` listing every problem."""
        problems: list[JsonValue] = []
        for index, item_edit in enumerate(edits):
            content = getattr(item_edit, "content", None)
            if not isinstance(content, ArtifactContent):
                continue
            bindings = project_bindings_of(content)
            if bindings is None:
                continue
            for project_id, pinned in bindings.library_versions.items():
                message = await self._pin_problem(collection_id, project_id, pinned)
                if message is not None:
                    path = f"edits.{index}.content.content.libraries.{project_id}"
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
