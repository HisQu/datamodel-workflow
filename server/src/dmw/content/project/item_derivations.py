"""Derivations expanded into ordinary edits (ADR-0037 D2, D7; FR-WF-7). Pure but for the
reads it is given (`ItemEditContext`).

A `DeriveItem` names an exact version, its changed content, and the Workflow version that
runs it. The changed item becomes a new item that records its source. Every version on the
way from that Workflow to a placement of the source is rewritten, children first, so each
pins its child's new version: one the project holds is replaced on the version pinned (a
newer one in its tree is the usual conflict); any other is copied under a new ID that
records where it came from. Each version is rewritten once, so every placement of the
source gets the same copy. A root copied under a new ID takes the old root's place in the
bindings' `workflows`. Siblings, prompts, tools and skills keep their exact pins: only what
a run executes moves (`ReferencePurpose.RUN`), never where an item comes from.

Saved again into a tree that already holds its copy, as a retried or a second save does, a
derivation continues: the copy gets its next version, and each Workflow that runs it in place
of a version on the way, the root's included, is replaced on the version the tree holds, so
nothing is copied twice and the root runs the latest copy.

Workflows and steps record their source (`derived_from`); other kinds are copied without
it (PK12-J2, built provisionally, awaiting acceptance).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_references import (
    ReferencePurpose,
    repinned,
    structured_references,
)
from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.edit_operations import CreateItem, DeriveItem, ReplaceItem
from dmw.content.project.item_edits import stored_item_file
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import item_version_from
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.process.definition_context import BlobReader
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.edit_operations import ItemEdit, ProjectEdit
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_edits import ItemEditContext
    from dmw.kernel.ids import ItemId


def derived_edits(edits: Sequence[ProjectEdit], context: ItemEditContext) -> tuple[ItemEdit, ...]:
    """`edits` with its derivation expanded: the copy in the derivation's place, so a
    problem with it is at that edit's index, and the Workflows and bindings it moves after
    the caller's edits. One derivation per commit: two in one Workflow would each copy it."""
    derivations = [index for index, edit in enumerate(edits) if isinstance(edit, DeriveItem)]
    if len(derivations) > 1:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "One commit derives one item; derive the next one in another commit.",
            details={"field": f"edits.{derivations[1]}"},
        )
    expanded: list[ItemEdit] = []
    moved: list[ItemEdit] = []
    for edit in edits:
        if isinstance(edit, DeriveItem):
            derivation = _Derivation(edit, context)
            expanded.append(derivation.copy_edit())
            moved = derivation.moved_edits()
        else:
            expanded.append(edit)
    return (*expanded, *moved)


@dataclass(slots=True)
class _Derivation:
    edit: DeriveItem
    context: ItemEditContext
    _walked: VersionRef | None = None
    """The version the walk looks for: the source, or the copy the tree holds (saved again)."""
    _read_blob: BlobReader | None = None
    _contents: dict[VersionRef, ProcessContent | None] = field(default_factory=dict)
    _reaches: dict[VersionRef, bool] = field(default_factory=dict)
    _moved: dict[VersionRef, VersionRef] = field(default_factory=dict)
    _edits: list[ItemEdit] = field(default_factory=list)

    def copy_edit(self) -> ItemEdit:
        """The changed item under its new ID, recording its source; its next version where the
        tree already holds this derivation's copy."""
        source = self._read(self.edit.source, "source")
        if self.edit.content.item_kind is not source.item_kind:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The source is a {source.item_kind.value.replace('_', ' ')}; derive it as one.",
                details={"field": "content", "item_kind": self.edit.content.item_kind.value},
            )
        item_id = self.edit.item_id or self.context.new_item_id()
        content = _with_source(self.edit.content, self.edit.source)
        held = self._held_copy(item_id, content)
        if held is None:
            self._walked = self.edit.source
            self._moved[self.edit.source] = self._version(item_id, content)
            return CreateItem(content, item_id)
        self._walked = held
        self._moved[held] = self._version(item_id, content)
        return ReplaceItem(item_id, content, based_on=held.version)

    def _held_copy(self, item_id: ItemId, content: AnyItemContent) -> VersionRef | None:
        """The copy's version where the tree holds the item and it records exactly the source;
        an item that records no ancestry is never taken for one."""
        if self.edit.item_id is None:
            return None
        stored = stored_item_file(self.context, content.item_kind, item_id)
        if stored is None:
            return None
        held = VersionRef(item_id, stored.blob)
        if self.edit.source not in _sources_of(self._read(held, "item_id")):
            return None
        return held

    def moved_edits(self) -> list[ItemEdit]:
        """Each Workflow on the way to `within` moved to its new child, then the bindings."""
        root = self.edit.within
        if root is None:
            return []
        if not isinstance(self._read(root, "within"), WorkflowContent):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A derivation is made within a Workflow version.",
                details={"field": "within", "reference": str(root)},
            )
        if self._walked != self.edit.source:
            root = self._stand_in(root)
        if not self._reaches_source(root):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "This Workflow version does not run the source version; read it again.",
                details={
                    "field": "source",
                    "source": str(self._walked),
                    "within": str(root),
                },
            )
        new_root = self._moved_version(root)
        self._switch_bindings(root, new_root)
        return self._edits

    def _stand_in(self, root: VersionRef) -> VersionRef:
        """The Workflow version that runs in `root`'s place in this tree, which a derivation
        saved again continues in: the held copy where the root is the source itself, the root
        where the project holds it, else its copy that runs the held copy of the source."""
        if root == self.edit.source and self._walked is not None:
            return self._walked
        stored = stored_item_file(self.context, ProjectItemKind.WORKFLOW, root.item_id)
        if stored is not None:
            return VersionRef(root.item_id, stored.blob)
        copies = [
            copy
            for copy in self.context.held_derivations().get(root, ())
            if self._reaches_source(copy)
        ]
        if len(copies) != 1:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "This change set holds the copy, but not one Workflow that runs it in place of "
                "this Workflow version; read the change set again.",
                details={"field": "within", "within": str(root), "copies": len(copies)},
            )
        return copies[0]

    def _reaches_source(self, version: VersionRef) -> bool:
        if version == self._walked:
            return True
        found = self._reaches.get(version)
        if found is None:
            found = any(self._reaches_source(pin) for pin in self._run_pins(version))
            self._reaches[version] = found
        return found

    def _moved_version(self, version: VersionRef) -> VersionRef:
        """The version that takes `version`'s place, children first."""
        moved = self._moved.get(version)
        if moved is not None:
            return moved
        pins = {
            str(pin): str(self._moved_version(pin))
            for pin in self._run_pins(version)
            if self._reaches_source(pin)
        }
        content = _repinned(self._read(version, "within"), pins)
        if stored_item_file(self.context, content.item_kind, version.item_id) is not None:
            moved = self._version(version.item_id, content)
            self._edits.append(ReplaceItem(version.item_id, content, based_on=version.version))
        else:
            item_id = self.context.new_item_id()
            content = _with_source(content, version)
            moved = self._version(item_id, content)
            self._edits.append(CreateItem(content, item_id))
        self._moved[version] = moved
        return moved

    def _switch_bindings(self, root: VersionRef, new_root: VersionRef) -> None:
        stored = self.context.stored_bindings
        if (
            new_root.item_id == root.item_id
            or stored is None
            or str(root.item_id) not in stored.bindings.workflows
        ):
            return
        artifact = item_version_from(self.context.read_blob, stored.reference, self.context.codec)
        if not (
            isinstance(artifact, ProcessItemVersion)
            and isinstance(artifact.content, ArtifactContent)
        ):
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "The project's bindings artifact cannot be read.",
                details={"reference": str(stored.reference)},
            )
        switched = stored.bindings.with_workflow_switched(root.item_id, new_root.item_id)
        self._edits.append(
            ReplaceItem(
                stored.reference.item_id,
                artifact.content.model_copy(update={"content": switched.model_dump(mode="json")}),
                based_on=stored.reference.version,
            )
        )

    def _run_pins(self, version: VersionRef) -> tuple[VersionRef, ...]:
        """The exact versions `version` runs (structured pins, not its lineage); none for an
        item no repository holds, which cannot run the source either."""
        content = self._readable(version)
        if content is None:
            return ()
        fields = content.model_dump(mode="json")
        return tuple(
            VersionRef.parse(text)
            for _path, text in structured_references(fields, {}, purpose=ReferencePurpose.RUN)
        )

    def _read(self, version: VersionRef, role: str) -> ProcessContent:
        content = self._readable(version)
        if content is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No process item version this project can read has this reference.",
                details={"field": role, "reference": str(version)},
            )
        return content

    def _readable(self, version: VersionRef) -> ProcessContent | None:
        """The version where a run finds it: the repository, then the pinned libraries."""
        if version in self._contents:
            return self._contents[version]
        if self._read_blob is None:
            stored = self.context.stored_bindings
            self._read_blob = self.context.pinned_blob_reader(
                None if stored is None else stored.bindings
            )
        found = item_version_from(self._read_blob, version, self.context.codec)
        content = found.content if isinstance(found, ProcessItemVersion) else None
        self._contents[version] = content
        return content

    def _version(self, item_id: ItemId, content: AnyItemContent) -> VersionRef:
        return self.context.codec.version_of(item_id, content, self.context.blob_id_of)


def _with_source[Content: AnyItemContent](content: Content, source: VersionRef) -> Content:
    """`content` recording that it was derived from exactly `source`, where its kind records
    ancestry (P-16)."""
    sources = (str(source),)
    match content:
        case WorkflowContent():
            return content.model_copy(update={"derived_from": sources})
        case StepContent(definition=definition):
            derived = definition.model_copy(update={"derived_from": sources})
            return content.model_copy(update={"definition": derived})
        case _:
            return content


def _sources_of(content: ProcessContent) -> tuple[VersionRef, ...]:
    """The exact versions an item records deriving from (P-16); none for kinds that record
    no ancestry."""
    match content:
        case WorkflowContent():
            return content.derived_from_workflows
        case StepContent():
            return content.derived_from_steps
        case _:
            return ()


def _repinned(content: ProcessContent, pins: Mapping[str, str]) -> ProcessContent:
    """`content` running the versions `pins` maps its run pins to; lineage stays."""
    fields = content.model_dump(mode="json", by_alias=True)
    return type(content).model_validate(repinned(fields, pins, purpose=ReferencePurpose.RUN))
