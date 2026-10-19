"""The edits a change set applies to a project's items (D-8, mcp-endpoint.md, Tools).

`based_on` is the version the editor read. If the item has another version in the tree
the edit applies to, the edit fails with `content_version_conflict` and nothing is
written, so nobody overwrites a change they did not see.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class CreateItem:
    """A new item. It gets a new item ID, or `item_id` if the caller generated one, so a
    definition in the same commit can pin it (reviews.md R-8); that ID must be new."""

    content: AnyItemContent
    item_id: ItemId | None = None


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


type ItemEdit = CreateItem | ReplaceItem | PatchRdfItem | RemoveItem
