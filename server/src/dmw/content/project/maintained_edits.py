"""Only DMW's rebuild writes a maintained item (ADR-0044). Pure: given the bindings a commit
starts from and its item edits, the edits as they may be written.

- An edit that replaces, patches, derives or removes an item the bindings *after* the commit
  maintain is refused with `maintained_item_edited`, unless the caller is the rebuild and
  names the item in `rebuilt`. So a hand edit is never lost to a rebuild, and a maintained item
  is always what its step built. Creating the bound item is allowed: the rebuild replaces it.
  A commit that stops maintaining a role may edit its item in the same commit.
- `built` is DMW's: every other write leaves it out, so no edit carries one forward or makes
  one up.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.project.bindings_edits import bindings_after
from dmw.content.project.edit_operations import (
    CreateItem,
    PatchRdfItem,
    RemoveItem,
    ReplaceItem,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.process.bindings import BindingsAt
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.kernel.ids import ItemId


def checked_maintained_edits(
    stored: BindingsAt | None, edits: Sequence[ItemEdit], rebuilt: frozenset[ItemId]
) -> tuple[ItemEdit, ...]:
    """`edits` with `built` left out of every artifact they write but the rebuilt ones;
    `MAINTAINED_ITEM_EDITED` for an edit of a maintained item that is not the rebuild's."""
    after = bindings_after(stored, edits).bindings
    maintained = {} if after is None else after.maintained_targets()
    stray = rebuilt - maintained.keys()
    if stray:
        raise DmwError(
            ErrorCode.MAINTAINED_ITEM_EDITED,
            "A rebuild wrote an item no role keeps up to date.",
            details={"item_ids": ", ".join(sorted(str(item) for item in stray))},
        )
    checked: list[ItemEdit] = []
    for edit in edits:
        target = _written_item(edit)
        if target is not None and target in maintained and target not in rebuilt:
            raise DmwError(
                ErrorCode.MAINTAINED_ITEM_EDITED,
                f"This item is kept up to date by the project's '{maintained[target]}' role: "
                "change what it is built from, or stop keeping it up to date.",
                details={"item_id": str(target), "role": maintained[target]},
            )
        checked.append(edit if target in rebuilt else _without_built(edit))
    return tuple(checked)


def _written_item(edit: ItemEdit) -> ItemId | None:
    """The existing item an edit changes; `None` for one that only creates. Derivations are
    expanded into these edits before planning (`item_derivations.derived_edits`)."""
    match edit:
        case ReplaceItem(item_id=item_id) | PatchRdfItem(item_id=item_id):
            return item_id
        case RemoveItem(item_id=item_id):
            return item_id
        case _:
            return None


def _without_built(edit: ItemEdit) -> ItemEdit:
    match edit:
        case (
            CreateItem(content=ArtifactContent(built=built) as content)
            | ReplaceItem(content=ArtifactContent(built=built) as content)
        ) if built is not None:
            return replace(edit, content=content.model_copy(update={"built": None}))
        case _:
            return edit
