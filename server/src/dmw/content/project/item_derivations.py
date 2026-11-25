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

A carry (`CarryCopies`; WD-1+3 D-8b, built provisionally, awaiting acceptance) runs the same
walk down from a Workflow's draft: copies made while editing it, each checked to be held in the
tree as a copy of exactly its source, take every placement of their sources inside the draft's
tree, as a derivation's copy does. Where the draft kept a placement as the editor last saved it
and the saved Workflow now runs, under the same key, a copy that save made, the walk goes on in
that copy's own content, so saving again copies nothing twice; a placement changed since is
never continued. An older version of a carried copy moves to its current one. The
carried draft is then saved by the Workflow's own edit, a derivation's included, which stays the
commit's one derivation.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_references import (
    ReferencePurpose,
    repinned,
    structured_references,
)
from dmw.content.process.steps import StepContent
from dmw.content.process.workflow_offers import ListedWorkflow
from dmw.content.process.workflows import WorkflowContent, placed_version
from dmw.content.project.edit_operations import (
    CarryCopies,
    CreateItem,
    DeriveItem,
    ReplaceItem,
    SaveIntent,
)
from dmw.content.project.item_edits import stored_item_file
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.named_versions import names_held
from dmw.content.project.project_repository import item_version_from
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.process.definition_context import BlobReader
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.edit_operations import CarriedCopy, ItemEdit, ProjectEdit
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_edits import ItemEditContext
    from dmw.kernel.ids import ItemId


def derived_edits(edits: Sequence[ProjectEdit], context: ItemEditContext) -> tuple[ItemEdit, ...]:
    """`edits` with its derivation and carries expanded: the copy, or the carried Workflow, in
    the edit's place, so a problem with it is at that edit's index, and the Workflows and
    bindings they move after the caller's edits. One derivation per commit: two in one Workflow
    would each copy it."""
    derivations = [
        index
        for index, edit in enumerate(edits)
        if isinstance(edit, DeriveItem)
        or (isinstance(edit, CarryCopies) and isinstance(edit.edit, DeriveItem))
    ]
    if len(derivations) > 1:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "One commit derives one item; derive the next one in another commit.",
            details={"field": f"edits.{derivations[1]}"},
        )
    expanded: list[ItemEdit] = []
    moved: list[ItemEdit] = []

    def derive(edit: DeriveItem, index: int) -> None:
        derivation = _Derivation(context, edit, at=f"edits.{index}")
        expanded.append(derivation.copy_edit())
        moved.extend(derivation.moved_edits())

    for index, edit in enumerate(edits):
        match edit:
            case CarryCopies(edit=own):
                # Down into the draft's tree first; then the Workflow's own edit saves the result.
                content, carried = _Derivation(context).carried(edit, f"edits.{index}")
                moved.extend(carried)
                if isinstance(own, ReplaceItem):
                    expanded.append(replace(own, content=content))
                else:
                    derive(replace(own, content=content), index)
            case DeriveItem():
                derive(edit, index)
            case _:
                expanded.append(edit)
    return (*expanded, *moved)


@dataclass(slots=True)
class _Derivation:
    """The walk from a Workflow down to the placements of what moves, rewriting each version on
    the way once, children first: a derivation's from its `within`, a carry's from the draft."""

    context: ItemEditContext
    edit: DeriveItem | None = None
    """The derivation walked; `None` for a carry."""
    at: str = "edits"
    """The caller's edit the derivation is, which a refusal names."""
    _walked: VersionRef | None = None
    """The version the walk looks for: the source, or the copy the tree holds (saved again)."""
    _carried: dict[ItemId, VersionRef] = field(default_factory=dict)
    """A carry's copies by item, at their versions in the tree: each takes the place of its
    source, and of any older version of itself."""
    _continued: dict[VersionRef, VersionRef] = field(default_factory=dict)
    """The copies an earlier save of a carry's draft made in its own placements, by the version
    each was copied from: that version is continued in its copy rather than copied again."""
    _read_blob: BlobReader | None = None
    _contents: dict[VersionRef, ProcessContent | None] = field(default_factory=dict)
    _reaches: dict[VersionRef, bool] = field(default_factory=dict)
    _moved: dict[VersionRef, VersionRef] = field(default_factory=dict)
    _edits: list[ItemEdit] = field(default_factory=list)

    def carried(self, carry: CarryCopies, at: str) -> tuple[WorkflowContent, list[ItemEdit]]:
        """The Workflow's draft with each copy in every placement of its source in its tree,
        and the edits that move the Workflows on the way; `at` is the edit's field."""
        draft = carry.edit.content
        if not isinstance(draft, WorkflowContent):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Copies are carried into a Workflow.",
                details={"field": f"{at}.content"},
            )
        for position, pair in enumerate(carry.copies):
            self._carry(pair, f"{at}.carry.{position}")
        held = self._held_root(carry.edit)
        if held is not None:
            self._continue_in(draft, held, carry.submitted)
        pins = {
            str(pin): str(self._moved_version(pin))
            for pin in self._pins_of(draft)
            if self._reaches_source(pin)
        }
        return repinned(draft, pins, purpose=ReferencePurpose.RUN, types=self.context.types()), (
            self._edits
        )

    def _carry(self, pair: CarriedCopy, at: str) -> None:
        """Take `pair` only if the tree holds its copy at that version, recording exactly its
        source; a copy is never taken for one by itself."""
        copy = self._readable(pair.copy)
        stored = (
            None
            if copy is None
            else stored_item_file(self.context, copy.item_kind, pair.copy.item_id)
        )
        if copy is None or stored is None or stored.blob != pair.copy.version:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "This change set doesn't hold the copy at this version; read it again.",
                details={"field": f"{at}.copy", "reference": str(pair.copy)},
            )
        if pair.source not in _sources_of(copy):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The copy doesn't record this source.",
                details={"field": f"{at}.source", "reference": str(pair.source)},
            )
        self._carried[pair.copy.item_id] = pair.copy
        self._moved[pair.source] = pair.copy

    def _held_root(self, edit: ReplaceItem | DeriveItem) -> VersionRef | None:
        """The version of the edited Workflow the tree holds already: the item a replace names,
        or the copy a derivation saved before."""
        if isinstance(edit, ReplaceItem):
            stored = stored_item_file(self.context, ProjectItemKind.WORKFLOW, edit.item_id)
            return None if stored is None else VersionRef(edit.item_id, stored.blob)
        return None if edit.item_id is None else _Derivation(self.context, edit).held_copy()

    def _continue_in(
        self, draft: WorkflowContent, held: VersionRef, submitted: Mapping[str, VersionRef]
    ) -> None:
        """Note the copies an earlier save of `draft` made, placement by placement: the draft
        kept the placement as it was last `submitted`, and under its key the held Workflow now
        runs a copy recording exactly that version. A placement changed since is the person's
        choice, and a copy placed anywhere else, such as a fork the project made itself, is not
        this draft's. Below, the walk goes on in each copy's own content."""
        stored = self._readable(held)
        if not isinstance(stored, WorkflowContent):
            return
        held_placements = _placements(stored)
        for key, pin in _placements(draft).items():
            copy = held_placements.get(key)
            if submitted.get(key) != pin or copy is None or copy == pin:
                continue
            copied = self._readable(copy)
            if copied is not None and pin in _sources_of(copied):
                self._continued[pin] = copy

    def held_copy(self) -> VersionRef | None:
        """The derivation's copy the tree holds already, if any (`_held_copy`)."""
        edit = self._derive()
        item_id = edit.item_id
        return None if item_id is None else self._held_copy(item_id, edit.content)

    def _derive(self) -> DeriveItem:
        if self.edit is None:
            message = "A carry has no derivation."
            raise AssertionError(message)
        return self.edit

    def copy_edit(self) -> ItemEdit:
        """The changed item under its new ID, recording its source; its next version where the
        tree already holds this derivation's copy."""
        edit = self._derive()
        source = self._read(edit.source, "source")
        if edit.content.item_kind is not source.item_kind:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The source is a {source.item_kind.value.replace('_', ' ')}; derive it as one.",
                details={"field": "content", "item_kind": edit.content.item_kind.value},
            )
        item_id = edit.item_id or self.context.new_item_id()
        content = _with_source(edit.content, edit.source)
        held = self._held_copy(item_id, content)
        if held is None:
            self._walked = edit.source
            self._moved[edit.source] = self._version(item_id, content)
            return CreateItem(content, item_id, intent=edit.intent)
        if edit.intent is SaveIntent.NEW and isinstance(content, WorkflowContent):
            # Saved as new onto its own earlier copy: the save continues that copy only when it
            # says so (review of E3 round 3).
            listed = ListedWorkflow(reference=held, name=self._read_name(held))
            raise names_held([(f"{self.at}.content.name", listed)])
        self._walked = held
        self._moved[held] = self._version(item_id, content)
        return ReplaceItem(item_id, content, based_on=held.version)

    def _read_name(self, version: VersionRef) -> str:
        stored = self._read(version, "item_id")
        return stored.name if isinstance(stored, WorkflowContent) else str(version)

    def _copy_intent(self) -> SaveIntent:
        """What each Workflow the walk copies on the way is saved as: the derivation's own
        intent (E3 round 3). A carry keeps the default: its own check (WN-3b) refuses a copy
        under a name the project's fork holds, naming that fork."""
        return SaveIntent.CONTINUE if self.edit is None else self.edit.intent

    def _held_copy(self, item_id: ItemId, content: AnyItemContent) -> VersionRef | None:
        """The copy's version where the tree holds the item and it records exactly the source;
        an item that records no ancestry is never taken for one."""
        edit = self._derive()
        if edit.item_id is None:
            return None
        stored = stored_item_file(self.context, content.item_kind, item_id)
        if stored is None:
            return None
        held = VersionRef(item_id, stored.blob)
        if edit.source not in _sources_of(self._read(held, "item_id")):
            return None
        return held

    def moved_edits(self) -> list[ItemEdit]:
        """Each Workflow on the way to `within` moved to its new child, then the bindings."""
        edit = self._derive()
        root = edit.within
        if root is None:
            return []
        if not isinstance(self._read(root, "within"), WorkflowContent):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A derivation is made within a Workflow version.",
                details={"field": "within", "reference": str(root)},
            )
        if self._walked != edit.source:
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
        if root == self._derive().source and self._walked is not None:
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
        if version == self._walked or version in self._moved or self._older_copy(version):
            return True
        found = self._reaches.get(version)
        if found is None:
            found = any(self._reaches_source(pin) for pin in self._run_pins(version))
            self._reaches[version] = found
        return found

    def _moved_version(self, version: VersionRef) -> VersionRef:
        """The version that takes `version`'s place, children first."""
        moved = self._moved.get(version) or self._older_copy(version)
        if moved is not None:
            return moved
        continued = self._continued.get(version)
        if continued is not None:
            # An earlier save of the draft copied `version`: go on in that copy, as it is now.
            moved = self._moved_version(continued) if self._reaches_source(continued) else continued
            self._moved[version] = moved
            return moved
        pins = {
            str(pin): str(self._moved_version(pin))
            for pin in self._run_pins(version)
            if self._reaches_source(pin)
        }
        content = repinned(
            self._read(version, "within"),
            pins,
            purpose=ReferencePurpose.RUN,
            types=self.context.types(),
        )
        if stored_item_file(self.context, content.item_kind, version.item_id) is not None:
            moved = self._version(version.item_id, content)
            self._edits.append(ReplaceItem(version.item_id, content, based_on=version.version))
        else:
            item_id = self.context.new_item_id()
            content = _with_source(content, version)
            moved = self._version(item_id, content)
            self._edits.append(CreateItem(content, item_id, intent=self._copy_intent()))
        self._moved[version] = moved
        return moved

    def _older_copy(self, version: VersionRef) -> VersionRef | None:
        """The carried copy `version` is an older version of: it moves to the current one."""
        current = self._carried.get(version.item_id)
        return current if current is not None and current != version else None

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
        return () if content is None else self._pins_of(content)

    def _pins_of(self, content: ProcessContent) -> tuple[VersionRef, ...]:
        return tuple(
            VersionRef.parse(text)
            for _path, text in structured_references(
                content, {}, purpose=ReferencePurpose.RUN, types=self.context.types()
            )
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


def _placements(workflow: WorkflowContent) -> dict[str, VersionRef]:
    """The exact version each of the Workflow's own placements runs, by its key; an abstract
    step runs none of its own."""
    return {
        use.key: VersionRef.parse(placed)
        for use in workflow.steps
        if (placed := placed_version(use)) is not None
    }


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
