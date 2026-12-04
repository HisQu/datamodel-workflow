"""A project's start and its pin of the DMW library, which every project holds (ADR-0037
D2, F16, ADR-0021, process-governance.md PG-5).

- A project starts once, at a version of its content recorded as its start
  (`refs/dmw/start`): its versions count from there (I-7, ADR-0033), and the DMW library's
  offers reach it from then on. `start` starts a new project with the library;
  `start_with_own_content` starts one whose creator loaded its content, such as a seed's,
  once that load has ended. `started_at` reads the start.
- `start` writes a new project's first content: its bindings pinning the library at its
  latest version, a copy of each starter artifact the library names, bound to its role, and
  the Workflows the library names for a project to run.
- `pin_edit` is the one edit that makes a project's bindings pin a library at a version:
  a project with items gets it as a change set, for the first pin and every newer version
  alike (`LibraryUpdates`).

`start` is one commit on `main`, on the actor's behalf, as the project's workspace is made;
no change set, since a project without items gains the library automatically (Johannes,
ADR-0037 D2). In a project with items every change to the pin, a role or a copied starter
is a change set: the DMW library's version a release ships is the installation's, merged
with its standing (D2 and D3 as amended on 2 Nov), and what a person changes is reviewed.
Module A admits the pins (`admit_pins`), as for any edit that writes them, and each edit is
planned and checked as a change set's would be.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.process.artifacts import ArtifactContent, ArtifactMediaType, parse_artifact
from dmw.content.process.bindings import BINDINGS_SCHEMA, ProjectBindings
from dmw.content.project.edit_operations import CreateItem, ReplaceItem
from dmw.content.project.item_files import display_name
from dmw.content.project.item_kinds import ProjectItemKind, item_paths
from dmw.content.services.change_sets.change_set_heads import touched_items
from dmw.content.services.change_sets.edit_planning import plan_project_edits
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import bindings_at
from dmw.content.versioning.blob_reads import required_blob
from dmw.content.versioning.branch_operations import commit_on_branch
from dmw.content.versioning.ports import CommitDescription, ReferenceUpdate
from dmw.content.versioning.repository_layout import PROJECT_START_REFERENCE
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.services.change_sets.edit_planning import PinAdmission
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.versioning.ports import StoredFile, VersionStore
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

BINDINGS_NAME: Final = "Project bindings"
_BINDINGS_DESCRIPTION: Final = (
    "The libraries this project pins and the items of its own that fill their roles."
)


@dataclass(frozen=True, slots=True)
class StarterCopy:
    """A library's starter for one role, as the new project's own artifact."""

    role: str
    item_id: ItemId
    content: ArtifactContent


@dataclass(frozen=True, slots=True)
class LibraryOffer:
    """What a new project takes from a library: copies of its starters, and the library
    Workflows the project runs (its bindings' `workflows`, which pickers offer first)."""

    starters: tuple[StarterCopy, ...]
    workflows: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PinEdit:
    """The edit that pins a library version, and the names of the library Workflows the
    project's bindings named that this version no longer holds: the edit stops naming them,
    since a Workflow without a version there cannot run."""

    edit: ItemEdit
    retired_workflows: tuple[str, ...] = ()
    only_ontology: bool = False
    """The library's versions differ in nothing but ontology modules, its DMW basis: a move the
    installation applies in every project (Johannes, 3 Nov)."""


@final
class ProjectStartService:
    __slots__ = ("_context", "_libraries", "_project_content")

    def __init__(
        self,
        context: ContentContext,
        project_content: ProjectContentService,
        libraries: ProjectLibraryService,
    ) -> None:
        self._context = context
        self._project_content = project_content
        self._libraries = libraries

    async def start(
        self, project_id: ProjectId, library: ProjectId, *, actor: UserId, admit_pins: PinAdmission
    ) -> CollectionVersionRef | None:
        """Pin `library` at its latest version in the new project's bindings, with a copy of
        each starter it names. `None` if the project's content holds items already; content
        without items (opened for a free Thread, or left by a start that failed) starts like
        none. The pin is admitted before anything is written, so a refusal leaves the project
        as it was."""
        if await self.holds_items(project_id):
            return None
        version = await self._project_content.latest_version(library)
        await admit_pins(frozenset({library}))
        offered = await in_worker_thread(partial(self._offered_at, version))
        bindings = ProjectBindings(
            libraries={str(library): str(version)},
            roles={copy.role: str(copy.item_id) for copy in offered.starters},
            workflows=offered.workflows,
        )
        edits = [
            *(CreateItem(content=copy.content, item_id=copy.item_id) for copy in offered.starters),
            CreateItem(content=_bindings_artifact(bindings)),
        ]
        started = await self._commit_on_main(
            project_id, edits, actor, admit_pins, "Start the project with the DMW library"
        )
        await self._record_start(started)
        return started

    async def start_with_own_content(self, project_id: ProjectId) -> CollectionVersionRef:
        """Start a project whose creator loaded its content themselves, such as a seed's,
        at its latest version, once that load has ended. A project that has started keeps
        its start. `RESOURCE_NOT_FOUND` while it has no content."""
        started = await self.started_at(project_id)
        if started is not None:
            return started
        latest = await self._project_content.latest_version(project_id)
        await self._record_start(latest)
        return latest

    async def started_at(self, project_id: ProjectId) -> CollectionVersionRef | None:
        """The version the project started at; `None` before its start, and for a project
        started before starts were recorded."""
        record = await self._project_content.find_project_content(project_id)
        if record is None:
            return None
        commit = await in_worker_thread(
            lambda: recorded_start(self._context.open_store(record.collection_id))
        )
        return None if commit is None else CollectionVersionRef(record.collection_id, commit)

    async def _record_start(self, version: CollectionVersionRef) -> None:
        update = ReferenceUpdate(PROJECT_START_REFERENCE, expected=None, new=version.commit)
        await in_worker_thread(
            lambda: self._context.open_store(version.collection_id).update_references([update])
        )

    async def pin_edit(self, project_id: ProjectId, library: ProjectId) -> PinEdit | None:
        """The edit of the project's `main` bindings that pins `library` at its latest
        version, keeping every other pin, role and Workflow but those of the library the new
        version no longer holds; the bindings artifact is made if the project has none.
        `None` if it pins that version already."""
        version = await self._project_content.latest_version(library)
        head = await self._project_content.latest_version(project_id)
        stored = await self._libraries.bindings(head)
        if stored is None:
            pinned = ProjectBindings(libraries={str(library): str(version)})
            return PinEdit(CreateItem(content=_bindings_artifact(pinned)))
        before = stored.bindings.library_versions.get(library)
        if before == version:
            return None
        store = self._context.open_store(head.collection_id)
        artifact = await in_worker_thread(
            lambda: parse_artifact(required_blob(store, stored.reference.version)).content
        )
        retired = (
            {}
            if before is None
            else await in_worker_thread(
                partial(
                    _retired_workflows, self._context, stored.bindings.workflows, before, version
                )
            )
        )
        only_ontology = (
            before is not None
            and not retired
            and await in_worker_thread(
                partial(_changes_only_ontology, self._context, before, version)
            )
        )
        # Only the pin and the retired Workflows change; the rest stays as written.
        written = artifact.content if isinstance(artifact.content, dict) else {}
        libraries = {**stored.bindings.libraries, str(library): str(version)}
        content: dict[str, object] = {**written, "libraries": libraries}
        if retired:
            content["workflows"] = [w for w in stored.bindings.workflows if w not in retired]
        edit = ReplaceItem(
            item_id=stored.reference.item_id,
            content=artifact.model_copy(update={"content": content}),
            based_on=stored.reference.version,
        )
        return PinEdit(edit, retired_workflows=tuple(retired.values()), only_ontology=only_ontology)

    async def _commit_on_main(
        self,
        project_id: ProjectId,
        edits: Sequence[ItemEdit],
        actor: UserId,
        admit_pins: PinAdmission,
        title: str,
    ) -> CollectionVersionRef:
        record = await self._project_content.open_project_content(project_id, actor)
        head = await self._project_content.latest_version(project_id)
        # Planning asks about the pins it writes, as for every writer.
        plan = await plan_project_edits(
            self._context,
            self._libraries,
            record.collection_id,
            head.commit,
            edits,
            admit_pins=admit_pins,
        )
        # Locations first: every committed item can be found by its bare reference (D-3).
        await self._context.records.item_locations.register(
            record.collection_id, plan.created_item_ids
        )
        description = CommitDescription(message=f"{title}: {plan.message}", author=actor)
        commit = await in_worker_thread(
            lambda: commit_on_branch(
                self._context.open_store(record.collection_id),
                branch=self._context.main_branch,
                expected_head=head.commit,
                changes=plan.changes,
                description=description,
            )
        )
        return CollectionVersionRef(collection_id=record.collection_id, commit=commit)

    async def holds_items(self, project_id: ProjectId) -> bool:
        """Whether the project's content holds an item; content opened without one (for a
        free Thread, or left by a start that failed) holds none."""
        if await self._project_content.find_project_content(project_id) is None:
            return False
        latest = await self._project_content.latest_version(project_id)
        listing = await self._project_content.list_items(latest, offset=0, limit=1)
        return listing.total_item_count > 0

    def _offered_at(self, library: CollectionVersionRef) -> LibraryOffer:
        """What a library version offers a new project: its starters, each a copy derived
        from its version there, and the Workflows it names. Synchronous."""
        found = bindings_at(self._context, library)
        if found is None:
            return LibraryOffer(starters=(), workflows=())
        store = self._context.open_store(library.collection_id)
        copies: list[StarterCopy] = []
        for role, target in sorted(found.bindings.starters.items()):
            item_id = ItemId.parse(target)
            stored = next(
                (
                    file
                    for path in item_paths(ProjectItemKind.ARTIFACT, item_id)
                    if (file := store.read_file(library.commit, path)) is not None
                ),
                None,
            )
            if stored is None:
                raise DmwError(
                    ErrorCode.STORED_CONTENT_INVALID,
                    "A library names a starter it does not hold.",
                    details={"library_version": str(library), "role": role, "item_id": target},
                )
            artifact = parse_artifact(required_blob(store, stored.blob)).content
            origin = VersionRef(item_id=item_id, version=stored.blob)
            copies.append(
                StarterCopy(
                    role=role,
                    item_id=ItemId.generate(),
                    content=artifact.model_copy(update={"derived_from": (str(origin),)}),
                )
            )
        return LibraryOffer(starters=tuple(copies), workflows=found.bindings.workflows)


def _changes_only_ontology(
    context: ContentContext, before: CollectionVersionRef, after: CollectionVersionRef
) -> bool:
    """Whether the library's items that differ between the versions are all ontology modules.
    Synchronous."""
    store = context.open_store(before.collection_id)
    changed = touched_items(store, before.commit, after.commit)
    return bool(changed) and all(item.kind is ProjectItemKind.ONTOLOGY_MODULE for item in changed)


def _retired_workflows(
    context: ContentContext,
    named: Sequence[str],
    before: CollectionVersionRef,
    after: CollectionVersionRef,
) -> dict[str, str]:
    """The names, by item ID, of the Workflows among `named` that the library held at
    `before` and no longer holds at `after`. Synchronous."""
    store = context.open_store(before.collection_id)

    def workflow_at(commit: GitObjectId, item_id: ItemId) -> StoredFile | None:
        paths = item_paths(ProjectItemKind.WORKFLOW, item_id)
        return next(
            (file for path in paths if (file := store.read_file(commit, path)) is not None), None
        )

    retired: dict[str, str] = {}
    for named_id in named:
        item_id = ItemId.parse(named_id)
        held = workflow_at(before.commit, item_id)
        if held is not None and workflow_at(after.commit, item_id) is None:
            content = required_blob(store, held.blob)
            retired[named_id] = display_name(ProjectItemKind.WORKFLOW, content, None)
    return retired


def recorded_start(store: VersionStore) -> GitObjectId | None:
    """The commit a project content repository records as the project's start, if any."""
    return store.read_reference(PROJECT_START_REFERENCE)


def _bindings_artifact(bindings: ProjectBindings) -> ArtifactContent:
    return ArtifactContent(
        kind="artifact",
        name=BINDINGS_NAME,
        media_type=ArtifactMediaType.JSON,
        schema=BINDINGS_SCHEMA,
        derived_from=(),
        content=bindings.model_dump(mode="json", exclude_defaults=True),
        description=_BINDINGS_DESCRIPTION,
    )
