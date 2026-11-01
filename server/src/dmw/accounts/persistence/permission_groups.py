"""Groups as permission sets (permissions revision 3): each group's grants and system role,
the installation groups projects include, each scope's order, and the record of the migration
that made them (R3-6). The groups themselves and their members stay in `groups.py`."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.identifiers import GroupId
from dmw.accounts.domain.permission_mapping import derived_id
from dmw.accounts.domain.permission_migration import MigrationReport
from dmw.accounts.domain.permission_sets import Grant, Override, SystemGroup
from dmw.accounts.domain.permission_state import GroupInclusion, GroupOrder, GroupPermissions
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.accounts.domain.permission_sets import GrantSet
    from dmw.kernel.persistence.documents import Document, DocumentCollection

GROUP_PERMISSIONS_COLLECTION_NAME: Final = "accounts_group_permissions"
GROUP_INCLUSIONS_COLLECTION_NAME: Final = "accounts_group_inclusions"
GROUP_ORDERS_COLLECTION_NAME: Final = "accounts_group_orders"
PERMISSION_MIGRATIONS_COLLECTION_NAME: Final = "accounts_permission_migrations"

GROUP_PERMISSIONS_INDEXES: Final = (
    IndexDefinition(
        # One of each of DMW's own groups per scope; people's own groups have none.
        name="scope_system_unique",
        keys=(("project_id", SortDirection.ASCENDING), ("system", SortDirection.ASCENDING)),
        unique=True,
        partial_filter={"system": {"$type": "string"}},
    ),
)
GROUP_INCLUSION_INDEXES: Final = (
    IndexDefinition(
        name="project_group_unique",
        keys=(("project_id", SortDirection.ASCENDING), ("group_id", SortDirection.ASCENDING)),
        unique=True,
    ),
)
GROUP_ORDER_INDEXES: Final[tuple[IndexDefinition, ...]] = ()
PERMISSION_MIGRATION_INDEXES: Final[tuple[IndexDefinition, ...]] = ()
_INSTALLATION_SCOPE: Final = "installation"


class _GroupPermissionsDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID | None
    system: SystemGroup | None
    grants: list[str]
    changed_by: uuid.UUID
    changed_at: datetime


class _GroupInclusionDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    group_id: uuid.UUID
    overrides: dict[str, Override]
    included_by: uuid.UUID
    included_at: datetime


class _GroupOrderDocument(StoredDocument):
    id: str = Field(alias="_id")
    """`installation`, or the project's identifier."""
    group_ids: list[uuid.UUID]
    revision: int


class _PermissionMigrationDocument(StoredDocument):
    id: str = Field(alias="_id")
    applied_at: datetime
    projects: int
    release_snapshots: list[uuid.UUID]
    renamed_groups: list[uuid.UUID]


class GroupPermissionsRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, permissions: GroupPermissions) -> bool:
        """True if written; false if the group has its record already."""
        document = _GroupPermissionsDocument(
            id=permissions.group_id.value,
            project_id=None if permissions.project_id is None else permissions.project_id.value,
            system=permissions.system,
            grants=sorted(str(grant) for grant in permissions.grants),
            changed_by=permissions.changed_by.value,
            changed_at=permissions.changed_at,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def set_grants(
        self, group_id: GroupId, grants: GrantSet, *, changed_by: UserId, changed_at: datetime
    ) -> bool:
        """Store the group's new set; False if it has no record."""
        return await self._collection.update_one(
            {"_id": group_id.value},
            {
                "$set": {
                    "grants": sorted(str(grant) for grant in grants),
                    "changed_by": changed_by.value,
                    "changed_at": changed_at,
                }
            },
        )

    async def list_all(self) -> list[GroupPermissions]:
        return await self._list({})

    async def list_for(self, group_ids: Iterable[GroupId]) -> list[GroupPermissions]:
        return await self._list({"_id": {"$in": [group_id.value for group_id in group_ids]}})

    async def delete(self, group_id: GroupId) -> bool:
        return await self._collection.delete_one({"_id": group_id.value})

    async def delete_all_in(self, project_id: ProjectId) -> int:
        return await self._collection.delete_many({"project_id": project_id.value})

    async def _list(self, query: Document) -> list[GroupPermissions]:
        documents = await self._collection.find_many(
            query, sort=(("_id", SortDirection.ASCENDING),), limit=None
        )
        return [
            _permissions_from(_GroupPermissionsDocument.from_document(document))
            for document in documents
        ]


class GroupInclusionRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, inclusion: GroupInclusion) -> bool:
        """True if written; false if the project includes the group already."""
        document = _GroupInclusionDocument(
            id=_inclusion_id(inclusion.project_id, inclusion.group_id),
            project_id=inclusion.project_id.value,
            group_id=inclusion.group_id.value,
            overrides={str(grant): override for grant, override in inclusion.overrides.items()},
            included_by=inclusion.included_by.value,
            included_at=inclusion.included_at,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def set_overrides(
        self, project_id: ProjectId, group_id: GroupId, overrides: Mapping[Grant, Override]
    ) -> bool:
        """Store the project's overrides of the group; False if it doesn't include it."""
        return await self._collection.update_one(
            {"_id": _inclusion_id(project_id, group_id)},
            {"$set": {"overrides": {str(grant): value for grant, value in overrides.items()}}},
        )

    async def list_all(self) -> list[GroupInclusion]:
        return await self._list({})

    async def list_for_project(self, project_id: ProjectId) -> list[GroupInclusion]:
        return await self._list({"project_id": project_id.value})

    async def list_for_groups(
        self, project_id: ProjectId, group_ids: Iterable[GroupId]
    ) -> list[GroupInclusion]:
        """The project's inclusions of these groups."""
        return await self._list(
            {
                "project_id": project_id.value,
                "group_id": {"$in": [group_id.value for group_id in group_ids]},
            }
        )

    async def list_of_groups(self, group_ids: Iterable[GroupId]) -> list[GroupInclusion]:
        """Every project's inclusions of these groups."""
        return await self._list({"group_id": {"$in": [group_id.value for group_id in group_ids]}})

    async def delete(self, project_id: ProjectId, group_id: GroupId) -> bool:
        return await self._collection.delete_one({"_id": _inclusion_id(project_id, group_id)})

    async def delete_all_of(self, group_id: GroupId) -> int:
        """Every project's inclusion of the group, when it is removed."""
        return await self._collection.delete_many({"group_id": group_id.value})

    async def delete_all_in(self, project_id: ProjectId) -> int:
        return await self._collection.delete_many({"project_id": project_id.value})

    async def _list(self, query: Document) -> list[GroupInclusion]:
        documents = await self._collection.find_many(
            query, sort=(("_id", SortDirection.ASCENDING),), limit=None
        )
        return [
            _inclusion_from(_GroupInclusionDocument.from_document(document))
            for document in documents
        ]


class GroupOrderRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, order: GroupOrder) -> bool:
        """True if written; false if the scope has its order already."""
        document = _GroupOrderDocument(
            id=_scope_key(order.project_id),
            group_ids=[group_id.value for group_id in order.group_ids],
            revision=order.revision,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def replace(self, order: GroupOrder) -> bool:
        """Store the scope's new list if it is still at the revision before `order`'s; False
        if someone reordered it meanwhile, so two reorders never interleave (GS-3)."""
        return await self._collection.update_one(
            {"_id": _scope_key(order.project_id), "revision": order.revision - 1},
            {
                "$set": {
                    "group_ids": [group_id.value for group_id in order.group_ids],
                    "revision": order.revision,
                }
            },
        )

    async def find(self, project_id: ProjectId | None) -> GroupOrder | None:
        document = await self._collection.find_one({"_id": _scope_key(project_id)})
        return (
            None if document is None else _order_from(_GroupOrderDocument.from_document(document))
        )

    async def list_all(self) -> list[GroupOrder]:
        documents = await self._collection.find_many(
            {}, sort=(("_id", SortDirection.ASCENDING),), limit=None
        )
        return [_order_from(_GroupOrderDocument.from_document(document)) for document in documents]

    async def delete(self, project_id: ProjectId) -> bool:
        return await self._collection.delete_one({"_id": _scope_key(project_id)})


class PermissionMigrationRecords:
    """Whether a migration ran to its end, and what it reported."""

    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def applied(self, name: str) -> MigrationReport | None:
        document = await self._collection.find_one({"_id": name})
        if document is None:
            return None
        stored = _PermissionMigrationDocument.from_document(document)
        return MigrationReport(
            projects=stored.projects,
            release_snapshots=tuple(ProjectId(value) for value in stored.release_snapshots),
            renamed_groups=tuple(GroupId(value) for value in stored.renamed_groups),
        )

    async def applied_at(self, name: str) -> datetime | None:
        """When the migration ran to its end; None if it hasn't."""
        document = await self._collection.find_one({"_id": name})
        if document is None:
            return None
        return _PermissionMigrationDocument.from_document(document).applied_at

    async def mark_applied(self, name: str, report: MigrationReport, *, at: datetime) -> bool:
        """True if this run marked it; false if one did before."""
        document = _PermissionMigrationDocument(
            id=name,
            applied_at=at,
            projects=report.projects,
            release_snapshots=[project_id.value for project_id in report.release_snapshots],
            renamed_groups=[group_id.value for group_id in report.renamed_groups],
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED


def _permissions_from(stored: _GroupPermissionsDocument) -> GroupPermissions:
    return GroupPermissions(
        group_id=GroupId(stored.id),
        project_id=None if stored.project_id is None else ProjectId(stored.project_id),
        system=stored.system,
        grants=frozenset(Grant.parse(text) for text in stored.grants),
        changed_by=UserId(stored.changed_by),
        changed_at=stored.changed_at,
    )


def _inclusion_from(stored: _GroupInclusionDocument) -> GroupInclusion:
    return GroupInclusion(
        project_id=ProjectId(stored.project_id),
        group_id=GroupId(stored.group_id),
        overrides={Grant.parse(text): override for text, override in stored.overrides.items()},
        included_by=UserId(stored.included_by),
        included_at=stored.included_at,
    )


def _order_from(stored: _GroupOrderDocument) -> GroupOrder:
    return GroupOrder(
        project_id=None if stored.id == _INSTALLATION_SCOPE else ProjectId.parse(stored.id),
        group_ids=tuple(GroupId(value) for value in stored.group_ids),
        revision=stored.revision,
    )


def _scope_key(project_id: ProjectId | None) -> str:
    return _INSTALLATION_SCOPE if project_id is None else str(project_id)


def _inclusion_id(project_id: ProjectId, group_id: GroupId) -> uuid.UUID:
    return derived_id(GroupId, f"inclusion/{project_id}/{group_id}").value
