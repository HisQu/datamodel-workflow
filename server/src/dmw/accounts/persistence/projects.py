"""Projects and memberships collections."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.identifiers import MembershipId
from dmw.accounts.domain.projects import Membership, Project, ProjectRole
from dmw.accounts.domain.values import ProjectName
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.kernel.persistence.documents import Document, DocumentCollection

PROJECTS_COLLECTION_NAME: Final = "accounts_projects"
MEMBERSHIPS_COLLECTION_NAME: Final = "accounts_memberships"

PROJECT_INDEXES: Final = (
    IndexDefinition(name="created_at", keys=(("created_at", SortDirection.ASCENDING),)),
    IndexDefinition(name="created_by", keys=(("created_by", SortDirection.ASCENDING),)),
    IndexDefinition(
        # At most one project is the installation's own (ADR-0037 D5).
        name="installation_owned_unique",
        keys=(("installation_owned", SortDirection.ASCENDING),),
        unique=True,
        partial_filter={"installation_owned": True},
    ),
)
MEMBERSHIP_INDEXES: Final = (
    IndexDefinition(
        name="project_user_unique",
        keys=(("project_id", SortDirection.ASCENDING), ("user_id", SortDirection.ASCENDING)),
        unique=True,
    ),
    IndexDefinition(name="user", keys=(("user_id", SortDirection.ASCENDING),)),
)


class _ProjectDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    name: str
    created_by: uuid.UUID
    created_at: datetime
    # Added with the DMW project; older records are no installation's.
    installation_owned: bool = False
    # Added with the creator's choice; older projects were made with the start.
    starts_with_dmw_library: bool = True


class _MembershipDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    user_id: uuid.UUID
    role: ProjectRole
    added_by: uuid.UUID
    added_at: datetime


def _project_from(document: Document) -> Project:
    stored = _ProjectDocument.from_document(document)
    return Project(
        id=ProjectId(stored.id),
        name=ProjectName(stored.name),
        created_by=UserId(stored.created_by),
        created_at=stored.created_at,
        installation_owned=stored.installation_owned,
        starts_with_dmw_library=stored.starts_with_dmw_library,
    )


def _membership_from(document: Document) -> Membership:
    stored = _MembershipDocument.from_document(document)
    return Membership(
        project_id=ProjectId(stored.project_id),
        user_id=UserId(stored.user_id),
        role=stored.role,
        added_by=UserId(stored.added_by),
        added_at=stored.added_at,
    )


class ProjectRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, project: Project) -> bool:
        document = _ProjectDocument(
            id=project.id.value,
            name=project.name.text,
            created_by=project.created_by.value,
            created_at=project.created_at,
            installation_owned=project.installation_owned,
            starts_with_dmw_library=project.starts_with_dmw_library,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def find_by_id(self, project_id: ProjectId) -> Project | None:
        document = await self._collection.find_one({"_id": project_id.value})
        return _project_from(document) if document is not None else None

    async def list_by_ids(self, project_ids: Iterable[ProjectId] | None) -> list[Project]:
        """Projects in creation order: those in `project_ids`, or all if None."""
        query: Document = (
            {}
            if project_ids is None
            else {"_id": {"$in": [project_id.value for project_id in project_ids]}}
        )
        documents = await self._collection.find_many(
            query, sort=(("created_at", SortDirection.ASCENDING),), limit=None
        )
        return [_project_from(document) for document in documents]

    async def find_installation_owned(self) -> Project | None:
        """The installation's own project, "DMW", if it has one (ADR-0037 D5)."""
        document = await self._collection.find_one({"installation_owned": True})
        return _project_from(document) if document is not None else None

    async def adopt(self, project_id: ProjectId, name: ProjectName) -> bool:
        """Make the project the installation's own under `name`; who created it stays.
        False if it does not exist; `DUPLICATE_KEY` from the index if another one is."""
        return await self._collection.update_one(
            {"_id": project_id.value},
            {"$set": {"installation_owned": True, "name": name.text}},
        )

    async def count_created_by(self, user_id: UserId) -> int:
        return await self._collection.count({"created_by": user_id.value})


class MembershipRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, membership: Membership) -> bool:
        """True if written; false if the user is a member already."""
        document = _MembershipDocument(
            id=MembershipId.generate().value,
            project_id=membership.project_id.value,
            user_id=membership.user_id.value,
            role=membership.role,
            added_by=membership.added_by.value,
            added_at=membership.added_at,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def find(self, project_id: ProjectId, user_id: UserId) -> Membership | None:
        document = await self._collection.find_one(
            {"project_id": project_id.value, "user_id": user_id.value}
        )
        return _membership_from(document) if document is not None else None

    async def list_for_project(self, project_id: ProjectId) -> list[Membership]:
        documents = await self._collection.find_many(
            {"project_id": project_id.value},
            sort=(("added_at", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_membership_from(document) for document in documents]

    async def project_ids_of(self, user_id: UserId) -> list[ProjectId]:
        documents = await self._collection.find_many(
            {"user_id": user_id.value}, sort=(), limit=None
        )
        return [_membership_from(document).project_id for document in documents]

    async def count_with_role(self, project_id: ProjectId, role: ProjectRole) -> int:
        return await self._collection.count({"project_id": project_id.value, "role": role.value})

    async def change_role(
        self, project_id: ProjectId, user_id: UserId, role: ProjectRole
    ) -> Membership | None:
        document = await self._collection.find_one_and_update(
            {"project_id": project_id.value, "user_id": user_id.value},
            {"$set": {"role": role.value}},
        )
        return _membership_from(document) if document is not None else None

    async def delete(self, project_id: ProjectId, user_id: UserId) -> bool:
        return await self._collection.delete_one(
            {"project_id": project_id.value, "user_id": user_id.value}
        )
