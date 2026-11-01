"""Permission groups (F18): the groups, who is in each, and the roles and curation projects
give them (F133)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.groups import Group, GroupCuration, GroupGrant, GroupMember, GroupName
from dmw.accounts.domain.identifiers import (
    GroupCurationId,
    GroupGrantId,
    GroupId,
    GroupMembershipId,
)
from dmw.accounts.domain.projects import ProjectRole
from dmw.accounts.domain.values import ItemKindName
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.kernel.persistence.documents import Document, DocumentCollection

GROUPS_COLLECTION_NAME: Final = "accounts_groups"
GROUP_MEMBERS_COLLECTION_NAME: Final = "accounts_group_members"
GROUP_GRANTS_COLLECTION_NAME: Final = "accounts_group_grants"
GROUP_CURATIONS_COLLECTION_NAME: Final = "accounts_group_curations"

GROUP_INDEXES: Final = (
    IndexDefinition(
        # A missing project is indexed as null: installation groups share one scope.
        name="scope_name_unique",
        keys=(("project_id", SortDirection.ASCENDING), ("name_key", SortDirection.ASCENDING)),
        unique=True,
    ),
)
GROUP_MEMBER_INDEXES: Final = (
    IndexDefinition(
        name="group_user_unique",
        keys=(("group_id", SortDirection.ASCENDING), ("user_id", SortDirection.ASCENDING)),
        unique=True,
    ),
    IndexDefinition(name="user", keys=(("user_id", SortDirection.ASCENDING),)),
)
GROUP_GRANT_INDEXES: Final = (
    IndexDefinition(
        name="project_group_unique",
        keys=(("project_id", SortDirection.ASCENDING), ("group_id", SortDirection.ASCENDING)),
        unique=True,
    ),
    IndexDefinition(name="group", keys=(("group_id", SortDirection.ASCENDING),)),
)
GROUP_CURATION_INDEXES: Final = GROUP_GRANT_INDEXES
"""The same shape as the grants: one record per project and group, found by group too."""


class _GroupDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    name: str
    name_key: str
    project_id: uuid.UUID | None
    parent_id: uuid.UUID | None
    created_by: uuid.UUID
    created_at: datetime

    def domain(self) -> Group:
        return Group(
            id=GroupId(self.id),
            name=GroupName(self.name),
            project_id=None if self.project_id is None else ProjectId(self.project_id),
            parent_id=None if self.parent_id is None else GroupId(self.parent_id),
            created_by=UserId(self.created_by),
            created_at=self.created_at,
        )


class _GroupMemberDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    group_id: uuid.UUID
    user_id: uuid.UUID
    added_by: uuid.UUID
    added_at: datetime


class _GroupGrantDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    group_id: uuid.UUID
    role: ProjectRole
    granted_by: uuid.UUID
    granted_at: datetime


class _GroupCurationDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    group_id: uuid.UUID
    kinds: list[str]
    granted_by: uuid.UUID
    granted_at: datetime


def _group_document(group: Group) -> _GroupDocument:
    return _GroupDocument(
        id=group.id.value,
        name=group.name.text,
        name_key=group.name.key,
        project_id=None if group.project_id is None else group.project_id.value,
        parent_id=None if group.parent_id is None else group.parent_id.value,
        created_by=group.created_by.value,
        created_at=group.created_at,
    )


class GroupRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, group: Group) -> bool:
        """True if written; false if its scope has a group of that name."""
        return (
            await self._collection.insert_one(_group_document(group).to_document())
            is InsertOutcome.INSERTED
        )

    async def replace(self, group: Group) -> bool:
        """Store a changed name or parent; False if the group is gone. The caller checks
        the name is free in its scope; the name index refuses a concurrent clash."""
        stored = _group_document(group)
        changed = {"name": stored.name, "name_key": stored.name_key, "parent_id": stored.parent_id}
        return await self._collection.update_one({"_id": group.id.value}, {"$set": changed})

    async def find(self, group_id: GroupId) -> Group | None:
        document = await self._collection.find_one({"_id": group_id.value})
        return None if document is None else _GroupDocument.from_document(document).domain()

    async def list_all(self) -> list[Group]:
        return await self._list({})

    async def list_installation_groups(self) -> list[Group]:
        return await self._list({"project_id": None})

    async def list_project_groups(self, project_id: ProjectId) -> list[Group]:
        return await self._list({"project_id": project_id.value})

    async def list_by_ids(self, group_ids: Iterable[GroupId]) -> list[Group]:
        return await self._list({"_id": {"$in": [group_id.value for group_id in group_ids]}})

    async def count_inside(self, group_id: GroupId) -> int:
        return await self._collection.count({"parent_id": group_id.value})

    async def delete(self, group_id: GroupId) -> bool:
        return await self._collection.delete_one({"_id": group_id.value})

    async def _list(self, query: Document) -> list[Group]:
        documents = await self._collection.find_many(
            query, sort=(("name_key", SortDirection.ASCENDING),), limit=None
        )
        return [_GroupDocument.from_document(document).domain() for document in documents]


class GroupMemberRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, member: GroupMember) -> bool:
        """True if written; false if the person is in the group already."""
        document = _GroupMemberDocument(
            id=GroupMembershipId.generate().value,
            group_id=member.group_id.value,
            user_id=member.user_id.value,
            added_by=member.added_by.value,
            added_at=member.added_at,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def groups_of(self, user_id: UserId) -> list[GroupId]:
        """The groups the person was put into themselves, not those around them."""
        documents = await self._collection.find_many(
            {"user_id": user_id.value}, sort=(("group_id", SortDirection.ASCENDING),), limit=None
        )
        return [GroupId(_GroupMemberDocument.from_document(item).group_id) for item in documents]

    async def list_for(self, group_ids: Iterable[GroupId]) -> list[GroupMember]:
        documents = await self._collection.find_many(
            {"group_id": {"$in": [group_id.value for group_id in group_ids]}},
            sort=(("added_at", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_member_from(document) for document in documents]

    async def delete(self, group_id: GroupId, user_id: UserId) -> bool:
        return await self._collection.delete_one(
            {"group_id": group_id.value, "user_id": user_id.value}
        )

    async def delete_all_in(self, group_id: GroupId) -> int:
        return await self._collection.delete_many({"group_id": group_id.value})


def _member_from(document: Document) -> GroupMember:
    stored = _GroupMemberDocument.from_document(document)
    return GroupMember(
        group_id=GroupId(stored.group_id),
        user_id=UserId(stored.user_id),
        added_by=UserId(stored.added_by),
        added_at=stored.added_at,
    )


class GroupGrantRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, grant: GroupGrant) -> bool:
        """True if written; false if the project gives the group a role already."""
        document = _GroupGrantDocument(
            id=GroupGrantId.generate().value,
            project_id=grant.project_id.value,
            group_id=grant.group_id.value,
            role=grant.role,
            granted_by=grant.granted_by.value,
            granted_at=grant.granted_at,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def change_role(
        self, project_id: ProjectId, group_id: GroupId, role: ProjectRole
    ) -> bool:
        return await self._collection.update_one(
            {"project_id": project_id.value, "group_id": group_id.value},
            {"$set": {"role": role.value}},
        )

    async def list_for_project(self, project_id: ProjectId) -> list[GroupGrant]:
        return await self._list({"project_id": project_id.value})

    async def list_for_groups(self, group_ids: Iterable[GroupId]) -> list[GroupGrant]:
        return await self._list({"group_id": {"$in": [group_id.value for group_id in group_ids]}})

    async def delete(self, project_id: ProjectId, group_id: GroupId) -> bool:
        return await self._collection.delete_one(
            {"project_id": project_id.value, "group_id": group_id.value}
        )

    async def delete_all_in(self, project_id: ProjectId) -> int:
        return await self._collection.delete_many({"project_id": project_id.value})

    async def _list(self, query: Document) -> list[GroupGrant]:
        documents = await self._collection.find_many(
            query, sort=(("granted_at", SortDirection.ASCENDING),), limit=None
        )
        return [_grant_from(document) for document in documents]


def _grant_from(document: Document) -> GroupGrant:
    stored = _GroupGrantDocument.from_document(document)
    return GroupGrant(
        project_id=ProjectId(stored.project_id),
        group_id=GroupId(stored.group_id),
        role=stored.role,
        granted_by=UserId(stored.granted_by),
        granted_at=stored.granted_at,
    )


class GroupCurationRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def put(self, curation: GroupCuration) -> None:
        """Write the kinds the group curates in the project, replacing any it had."""
        kinds = sorted(kind.name for kind in curation.kinds)
        if await self._collection.update_one(
            {"project_id": curation.project_id.value, "group_id": curation.group_id.value},
            {"$set": {"kinds": kinds}},
        ):
            return
        document = _GroupCurationDocument(
            id=GroupCurationId.generate().value,
            project_id=curation.project_id.value,
            group_id=curation.group_id.value,
            kinds=kinds,
            granted_by=curation.granted_by.value,
            granted_at=curation.granted_at,
        )
        if await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED:
            return
        # Another request wrote the first record in between: this change replaces its kinds.
        await self._collection.update_one(
            {"project_id": curation.project_id.value, "group_id": curation.group_id.value},
            {"$set": {"kinds": kinds}},
        )

    async def find(self, project_id: ProjectId, group_id: GroupId) -> GroupCuration | None:
        document = await self._collection.find_one(
            {"project_id": project_id.value, "group_id": group_id.value}
        )
        return None if document is None else _curation_from(document)

    async def list_for_project(self, project_id: ProjectId) -> list[GroupCuration]:
        return await self._list({"project_id": project_id.value})

    async def list_for_groups(self, group_ids: Iterable[GroupId]) -> list[GroupCuration]:
        return await self._list({"group_id": {"$in": [group_id.value for group_id in group_ids]}})

    async def delete(self, project_id: ProjectId, group_id: GroupId) -> bool:
        return await self._collection.delete_one(
            {"project_id": project_id.value, "group_id": group_id.value}
        )

    async def delete_all_in(self, project_id: ProjectId) -> int:
        return await self._collection.delete_many({"project_id": project_id.value})

    async def _list(self, query: Document) -> list[GroupCuration]:
        documents = await self._collection.find_many(
            query, sort=(("granted_at", SortDirection.ASCENDING),), limit=None
        )
        return [_curation_from(document) for document in documents]


def _curation_from(document: Document) -> GroupCuration:
    stored = _GroupCurationDocument.from_document(document)
    return GroupCuration(
        project_id=ProjectId(stored.project_id),
        group_id=GroupId(stored.group_id),
        kinds=frozenset(ItemKindName(kind) for kind in stored.kinds),
        granted_by=UserId(stored.granted_by),
        granted_at=stored.granted_at,
    )
