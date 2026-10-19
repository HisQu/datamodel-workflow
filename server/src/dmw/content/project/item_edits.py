"""Turn a change set's item edits into tree changes (D-8 to D-10). Pure but for CPU work.

Every edit is serialised to its canonical file. An edit whose file equals the stored one
changes nothing, so re-sending an unchanged module (however it is formatted) makes no
commit. Replacing or removing needs the item to exist at the head; one commit edits each
item at most once.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.project.competency_question_files import serialise_competency_question
from dmw.content.project.item_contents import (
    CompetencyQuestionContent,
    CreateItem,
    RemoveItem,
    ReplaceItem,
)
from dmw.content.project.item_kinds import item_path
from dmw.content.versioning.ports import RemoveFile, WriteFile
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content.project.item_contents import AnyItemContent, ItemEdit
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.project.rdf_item_files import RdfItemCodec
    from dmw.content.versioning.ports import RepositoryPath, StoredFile, TreeChange
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class PlannedItemEdits:
    changes: tuple[TreeChange, ...]
    created_item_ids: tuple[ItemId, ...]
    message: str
    """The commit message: what the edits do, by count."""


@dataclass(frozen=True, slots=True)
class ItemEditContext:
    """What planning reads: the files at the head, blob IDs, and the codec."""

    stored_file_at: Callable[[RepositoryPath], StoredFile | None]
    blob_id_of: Callable[[bytes], GitObjectId]
    codec: RdfItemCodec
    new_item_id: Callable[[], ItemId]
    maximum_edits_per_commit: int


def plan_item_edits(edits: Sequence[ItemEdit], context: ItemEditContext) -> PlannedItemEdits:
    if len(edits) > context.maximum_edits_per_commit:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            f"One commit may edit at most {context.maximum_edits_per_commit} items.",
            details={"setting": "content.maximum_edits_per_commit"},
        )
    changes: list[TreeChange] = []
    created: list[ItemId] = []
    edited: set[ItemId] = set()
    replaced = removed = 0
    for edit in edits:
        match edit:
            case CreateItem(content=content):
                item_id = context.new_item_id()
                created.append(item_id)
                path = item_path(content.item_kind, item_id)
                changes.append(WriteFile(path, serialised_item(item_id, content, context.codec)))
            case ReplaceItem(item_id=item_id, content=content):
                stored = _existing(context, content.item_kind, item_id, edited)
                file_content = serialised_item(item_id, content, context.codec)
                if context.blob_id_of(file_content) != stored.blob:
                    changes.append(WriteFile(stored.path, file_content))
                    replaced += 1
            case RemoveItem(kind=kind, item_id=item_id):
                changes.append(RemoveFile(_existing(context, kind, item_id, edited).path))
                removed += 1
    return PlannedItemEdits(
        changes=tuple(changes),
        created_item_ids=tuple(created),
        message=(
            f"Edit project content: {len(created)} created, {replaced} replaced, {removed} removed"
        ),
    )


def serialised_item(item_id: ItemId, content: AnyItemContent, codec: RdfItemCodec) -> bytes:
    """The canonical file of `content` for item `item_id`."""
    if isinstance(content, CompetencyQuestionContent):
        file_content = serialise_competency_question(item_id, content)
        if len(file_content) > codec.limits.maximum_item_bytes:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"An item may have at most {codec.limits.maximum_item_bytes} bytes.",
                details={"setting": "content.maximum_item_bytes"},
            )
        return file_content
    return codec.serialise(item_id, content).content


def _existing(
    context: ItemEditContext, kind: ProjectItemKind, item_id: ItemId, edited: set[ItemId]
) -> StoredFile:
    if item_id in edited:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "One commit may edit each item only once.",
            details={"item_id": str(item_id)},
        )
    edited.add(item_id)
    stored = context.stored_file_at(item_path(kind, item_id))
    if stored is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            f"The change set has no {kind.value.replace('_', ' ')} with this ID.",
            details={"resource_kind": "item", "item_kind": kind.value, "item_id": str(item_id)},
        )
    return stored
