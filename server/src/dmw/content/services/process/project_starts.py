"""A project's pin of the DMW library, which every project holds (ADR-0037 D2, F16,
ADR-0021, process-governance.md PG-5).

- `start` writes a new project's first content: its bindings pinning the library at its
  latest version, a copy of each starter artifact the library names, bound to its role, and
  the Workflows the library names for a project to run.
- `pin` gives a project that holds items but lacks the library the pin, in its bindings.
- `pin_edit` is the one edit that makes a project's bindings pin a library at a version:
  `pin` commits it, and the offer of a newer version proposes it as a change set.

`start` and `pin` are one commit on `main` each, on the actor's behalf, as the project's
workspace is made; no change set, since a project gains the library automatically (Johannes,
ADR-0037 D2). Every later change to the pin, a role or a copied starter goes through review.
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
from dmw.content.project.item_kinds import ProjectItemKind, item_paths
from dmw.content.services.change_sets.edit_planning import plan_project_edits
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import bindings_at
from dmw.content.versioning.blob_reads import required_blob
from dmw.content.versioning.branch_operations import commit_on_branch
from dmw.content.versioning.ports import CommitDescription
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.services.change_sets.edit_planning import PinAdmission
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import ProjectId, UserId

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
        existing = await self._project_content.find_project_content(project_id)
        if existing is not None and not await self._holds_no_items(project_id):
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
        return await self._commit_on_main(
            project_id, edits, actor, admit_pins, "Start the project with the DMW library"
        )

    async def pin(
        self, project_id: ProjectId, library: ProjectId, *, actor: UserId, admit_pins: PinAdmission
    ) -> CollectionVersionRef | None:
        """Pin `library` at its latest version into a project, unless it pins it already: a
        project without items starts from it (`start`); one with items gets the pin in its
        bindings, made if it has none. `None` if it pins the library at any version."""
        if await self._project_content.find_project_content(
            project_id
        ) is None or await self._holds_no_items(project_id):
            return await self.start(project_id, library, actor=actor, admit_pins=admit_pins)
        head = await self._project_content.latest_version(project_id)
        stored = await self._libraries.bindings(head)
        if stored is not None and library in stored.bindings.library_versions:
            return None
        edit = await self.pin_edit(project_id, library)
        if edit is None:
            return None
        return await self._commit_on_main(
            project_id, [edit], actor, admit_pins, "Pin the DMW library, which every project holds"
        )

    async def pin_edit(self, project_id: ProjectId, library: ProjectId) -> ItemEdit | None:
        """The edit of the project's `main` bindings that pins `library` at its latest
        version, keeping every other pin, role and Workflow; the bindings artifact is made if
        the project has none. `None` if it pins that version already."""
        version = await self._project_content.latest_version(library)
        head = await self._project_content.latest_version(project_id)
        stored = await self._libraries.bindings(head)
        if stored is None:
            pinned = ProjectBindings(libraries={str(library): str(version)})
            return CreateItem(content=_bindings_artifact(pinned))
        if stored.bindings.library_versions.get(library) == version:
            return None
        store = self._context.open_store(head.collection_id)
        artifact = await in_worker_thread(
            lambda: parse_artifact(required_blob(store, stored.reference.version)).content
        )
        # Only the pin changes; the rest of the stored bindings stays as written.
        libraries = {**stored.bindings.libraries, str(library): str(version)}
        content = artifact.content if isinstance(artifact.content, dict) else {}
        return ReplaceItem(
            item_id=stored.reference.item_id,
            content=artifact.model_copy(update={"content": {**content, "libraries": libraries}}),
            based_on=stored.reference.version,
        )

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

    async def _holds_no_items(self, project_id: ProjectId) -> bool:
        latest = await self._project_content.latest_version(project_id)
        listing = await self._project_content.list_items(latest, offset=0, limit=1)
        return listing.total_item_count == 0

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
