"""The edits a change set applies to a project's items (D-8, mcp-endpoint.md, Tools).

`based_on` is the version the editor read. If the item has another version in the tree
the edit applies to, the edit fails with `content_version_conflict` and nothing is
written, so nobody overwrites a change they did not see.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId, VersionRef


class SaveIntent(StrEnum):
    """What a new Workflow under a name one of the project's own Workflows holds is saved as
    (workflow-names WN-3a; the orchestrator's decision of 25 Nov on E3): the saver says it, so
    Content never turns a copy into another Workflow's version unasked."""

    CONTINUE = "continue"
    """That Workflow's next version (`named_versions.py`): an agent's or a saved path's new
    Workflow under a name in use."""
    NEW = "new"
    """A new Workflow, such as a library Workflow's copy or one made by hand: refused, with
    `workflow_name_held`, where one of the tree's own Workflows holds the name."""


@dataclass(frozen=True, slots=True)
class CreateItem:
    """A new item. It gets a new item ID, or `item_id` if the caller generated one, so a
    definition in the same commit can pin it (reviews.md R-8); that ID must be new."""

    content: AnyItemContent
    item_id: ItemId | None = None
    intent: SaveIntent = SaveIntent.CONTINUE
    """For a Workflow: what it is saved as where one of the tree's own holds its name."""
    library_source: VersionRef | None = None
    """The library version this item is the project's own version of (ADR-0037 D7), which a
    review compares it with (`library_edits.py`); set only by Content's own expansions."""


@dataclass(frozen=True, slots=True)
class ReplaceItem:
    """New content for an existing item of the same kind."""

    item_id: ItemId
    content: AnyItemContent
    based_on: GitObjectId | None = None
    """The blob the editor read; `None` replaces whatever is there."""


@dataclass(frozen=True, slots=True)
class PatchRdfItem:
    """Triples added to and removed from an ontology module or shapes graph.

    The patch's Turtle may use the prefixes the item declares. Every removed triple must be
    in the item; a removed blank-node structure must be given whole, as it is matched by
    its canonical form (D-9)."""

    kind: ProjectItemKind
    item_id: ItemId
    based_on: GitObjectId
    add_turtle: str
    remove_turtle: str


@dataclass(frozen=True, slots=True)
class RemoveItem:
    kind: ProjectItemKind
    item_id: ItemId
    based_on: GitObjectId | None = None


@dataclass(frozen=True, slots=True)
class DeriveItem:
    """An exact item version, changed in this project as the Workflow `within` runs it
    (ADR-0037 D2, D7). Module B expands it into ordinary edits (`item_derivations.py`): the
    changed item under a new ID that records `source`, each Workflow on the way to `within`
    pinning its new child, and the bindings' `workflows` moved to the new root. Every other
    pin stays as it is."""

    source: VersionRef
    """The version changed: a pinned library's, or one the project no longer holds."""
    content: AnyItemContent
    """The changed item, of the source's kind."""
    within: VersionRef | None
    """The Workflow version whose placements of `source` change: the one the request is about,
    as the editor opened it or the person names it; never inferred (PK12-J1).
    `None` makes only the copy, which no Workflow uses
    yet."""
    item_id: ItemId | None = None
    """The copy's ID, if the caller generated one, as `CreateItem` takes it."""
    intent: SaveIntent = SaveIntent.CONTINUE
    """The copy's, as `CreateItem` takes it; the Workflows a derivation moves continue. `NEW` goes
    on from a copy the tree holds only where `based_on` names its version."""
    based_on: GitObjectId | None = None
    """The copy's version a derivation saved again goes on from, as `ReplaceItem` takes it."""


@dataclass(frozen=True, slots=True)
class CarriedCopy:
    """A copy made while a Workflow was edited (`copy`, saved in this change set), and the
    exact version it was copied from (`source`)."""

    source: VersionRef
    copy: VersionRef


@dataclass(frozen=True, slots=True)
class CarryCopies:
    """A Workflow's own edit, with the copies made while editing it carried first into every
    placement of their sources inside its tree, children first: each Workflow on the way is
    replaced where the project holds it, else copied recording its source, as a derivation
    moves them (`item_derivations.py`; WD-1+3 D-8b).
    The edit then saves the carried content: a `ReplaceItem` as it is, a
    `DeriveItem` up to its `within`."""

    edit: ReplaceItem | DeriveItem
    """The Workflow's own edit: its content is the editor's draft."""
    copies: tuple[CarriedCopy, ...]
    submitted: Mapping[str, VersionRef]
    """The draft's placements by key as the editor last saved them, or as it opened them before
    any save: a placement the draft still has as submitted may continue in the copy that save
    made; one changed since is the person's choice and is never continued."""


type ItemEdit = CreateItem | ReplaceItem | PatchRdfItem | RemoveItem
"""What a commit's plan writes (`item_edits.py`)."""
type ProjectEdit = ItemEdit | DeriveItem | CarryCopies
"""What a proposal takes: ordinary edits, and derivations and carries module B expands into
them."""


def edited_kind(edit: ItemEdit) -> ProjectItemKind:
    """The kind of item the edit writes or removes."""
    match edit:
        case CreateItem(content=content) | ReplaceItem(content=content):
            return content.item_kind
        case PatchRdfItem(kind=kind) | RemoveItem(kind=kind):
            return kind
