"""Curator assignments collection."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.identifiers import CuratorAssignmentId
from dmw.accounts.domain.projects import CurationScope, CuratorAssignment
from dmw.accounts.domain.values import ItemKindName
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

CURATOR_ASSIGNMENTS_COLLECTION_NAME: Final = "accounts_curator_assignments"

CURATOR_ASSIGNMENT_INDEXES: Final = (
    IndexDefinition(
        # A missing item ID is indexed as null, so one kind-wide assignment per user too.
        name="project_user_scope_unique",
        keys=(
            ("project_id", SortDirection.ASCENDING),
            ("user_id", SortDirection.ASCENDING),
            ("item_kind", SortDirection.ASCENDING),
            ("item_id", SortDirection.ASCENDING),
        ),
        unique=True,
    ),
)


class _CuratorAssignmentDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    user_id: uuid.UUID
    item_kind: str
    item_id: uuid.UUID | None
    assigned_by: uuid.UUID
    assigned_at: datetime


def _assignment_from(document: Document) -> CuratorAssignment:
    stored = _CuratorAssignmentDocument.from_document(document)
    return CuratorAssignment(
        id=CuratorAssignmentId(stored.id),
        project_id=ProjectId(stored.project_id),
        user_id=UserId(stored.user_id),
        scope=CurationScope(
            item_kind=ItemKindName(stored.item_kind),
            item_id=ItemId(stored.item_id) if stored.item_id is not None else None,
        ),
        assigned_by=UserId(stored.assigned_by),
        assigned_at=stored.assigned_at,
    )


class CuratorAssignmentRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, assignment: CuratorAssignment) -> bool:
        """True if written; false if the user already curates exactly this scope."""
        document = _CuratorAssignmentDocument(
            id=assignment.id.value,
            project_id=assignment.project_id.value,
            user_id=assignment.user_id.value,
            item_kind=assignment.scope.item_kind.name,
            item_id=(
                assignment.scope.item_id.value if assignment.scope.item_id is not None else None
            ),
            assigned_by=assignment.assigned_by.value,
            assigned_at=assignment.assigned_at,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def list_for(
        self, project_id: ProjectId, *, user_id: UserId | None = None
    ) -> list[CuratorAssignment]:
        """The project's assignments, or only `user_id`'s."""
        query: Document = {"project_id": project_id.value}
        if user_id is not None:
            query["user_id"] = user_id.value
        documents = await self._collection.find_many(
            query, sort=(("assigned_at", SortDirection.ASCENDING),), limit=None
        )
        return [_assignment_from(document) for document in documents]

    async def delete(self, project_id: ProjectId, assignment_id: CuratorAssignmentId) -> bool:
        return await self._collection.delete_one(
            {"_id": assignment_id.value, "project_id": project_id.value}
        )

    async def delete_all_of(self, project_id: ProjectId, user_id: UserId) -> int:
        return await self._collection.delete_many(
            {"project_id": project_id.value, "user_id": user_id.value}
        )

    async def delete_all_in(self, project_id: ProjectId) -> int:
        return await self._collection.delete_many({"project_id": project_id.value})
