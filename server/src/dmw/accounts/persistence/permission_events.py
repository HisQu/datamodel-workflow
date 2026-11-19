"""Permission history collection: insert and read only. Nothing updates or deletes it."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.identifiers import (
    CuratorAssignmentId,
    GroupId,
    JoinLinkId,
    PermissionEventId,
)
from dmw.accounts.domain.installation_settings import InstallationSettingsRecord
from dmw.accounts.domain.permission_history import (
    GROUP_SET_CHANGES,
    LIFECYCLE_CHANGES,
    AccountStateChange,
    CurationGrant,
    GroupChangeRecord,
    GroupCurationRecord,
    GroupRoleRecord,
    MembershipGrant,
    PermissionChange,
    PermissionEvent,
)
from dmw.accounts.domain.permission_sets import Grant, Override
from dmw.accounts.domain.project_settings import (
    ProjectRuleName,
    ProjectSettings,
    ProjectSettingsChange,
)
from dmw.accounts.domain.projects import CurationScope, ProjectRole
from dmw.accounts.domain.users import AccountState
from dmw.accounts.domain.values import ItemKindName
from dmw.accounts.persistence.settings_documents import (
    INSTALLATION_SETTINGS_CHANGED,
    InstallationSettingsDocument,
    InstallationSettingsEvent,
    ProjectSettingsDocument,
    RetiredProjectRuleName,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.kernel.persistence.documents import Document, DocumentCollection

PERMISSION_EVENTS_COLLECTION_NAME: Final = "accounts_permission_events"

_NAMED: Final[Document] = {"group_name": {"$gt": ""}}
"""An event that recorded a group's name: a string, not empty (a missing or null one is none)."""

PERMISSION_EVENT_INDEXES: Final = (
    IndexDefinition(
        name="project_order",
        keys=(("project_id", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)),
    ),
    # A project's events of one kind in recorded order: its last rules record before another
    # reads one key (`settings_record_before`), however many other events lie between; its
    # groups' removals read only its removals (`removals`).
    IndexDefinition(
        name="project_change_order",
        keys=(
            ("project_id", SortDirection.ASCENDING),
            ("change", SortDirection.ASCENDING),
            ("_id", SortDirection.ASCENDING),
        ),
    ),
    # The events that recorded a group's name, by group in recorded order: a group's last name by
    # a record reads one key (`group_name_at`), however many events the group has. Events that
    # recorded no name are not in it, so they never stand between.
    IndexDefinition(
        name="project_group_named_order",
        keys=(
            ("project_id", SortDirection.ASCENDING),
            ("group_id", SortDirection.ASCENDING),
            ("_id", SortDirection.ASCENDING),
        ),
        partial_filter=_NAMED,
    ),
)


class _PermissionEventDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID | None
    """None for an installation group's own change (permissions revision 3)."""
    change: PermissionChange
    user_id: uuid.UUID | None
    role: ProjectRole | None
    assignment_id: uuid.UUID | None
    item_kind: str | None
    item_id: uuid.UUID | None
    actor: uuid.UUID | None
    at: datetime
    reconstructed: bool
    # Rule records (ST-1); absent from events recorded before rules existed.
    settings: ProjectSettingsDocument | None = None
    changed: list[ProjectRuleName | RetiredProjectRuleName] | None = None
    reason: str | None = None
    # Group events (F18); absent from every other event.
    group_id: uuid.UUID | None = None
    group_name: str | None = None
    # Group curation events (F133): the kinds the group curates afterwards.
    curated_kinds: list[str] | None = None
    # Group events of permissions revision 3: as the change has them, the parent, the set or
    # the project's overrides afterwards, or a scope's order.
    parent_id: uuid.UUID | None = None
    grants: list[str] | None = None
    overrides: dict[str, Override] | None = None
    group_ids: list[uuid.UUID] | None = None
    # Join link events (#192.2), and a member added through a link; absent from all others.
    join_link_id: uuid.UUID | None = None


class _RemovalDocument(StoredDocument):
    """A group's removal event: its ID and the group's alone."""

    id: uuid.UUID = Field(alias="_id")
    group_id: uuid.UUID


class _GroupNameDocument(StoredDocument):
    """A group event's recorded name alone (and its ID, which every read returns)."""

    id: uuid.UUID = Field(alias="_id")
    group_name: str


def _group_records(
    stored: _PermissionEventDocument,
) -> tuple[GroupRoleRecord | None, GroupCurationRecord | None]:
    """A group event's role record, or its curation record; neither for other events."""
    if stored.group_id is None or stored.change in GROUP_SET_CHANGES:
        return None, None
    group_id = GroupId(stored.group_id)
    name = stored.group_name or ""
    if stored.change is PermissionChange.GROUP_CURATION_CHANGED:
        kinds = frozenset(ItemKindName(kind) for kind in stored.curated_kinds or ())
        return None, GroupCurationRecord(group_id=group_id, group_name=name, kinds=kinds)
    return GroupRoleRecord(group_id=group_id, group_name=name, role=stored.role), None


def _event_from(document: Document) -> PermissionEvent:
    stored = _PermissionEventDocument.from_document(document)
    curation = None
    if stored.assignment_id is not None and stored.item_kind is not None:
        curation = CurationGrant(
            assignment_id=CuratorAssignmentId(stored.assignment_id),
            scope=CurationScope(
                item_kind=ItemKindName(stored.item_kind),
                item_id=ItemId(stored.item_id) if stored.item_id is not None else None,
            ),
        )
    settings = None
    if stored.settings is not None:
        settings = ProjectSettingsChange(
            settings=stored.settings.domain(),
            changed=frozenset(
                name for name in stored.changed or () if isinstance(name, ProjectRuleName)
            ),
            reason=stored.reason or "",
        )
    group, group_curation = _group_records(stored)
    return PermissionEvent(
        id=PermissionEventId(stored.id),
        project_id=ProjectId(stored.project_id) if stored.project_id is not None else None,
        change=stored.change,
        user_id=UserId(stored.user_id) if stored.user_id is not None else None,
        membership=MembershipGrant(role=stored.role)
        if stored.role is not None and group is None
        else None,
        curation=curation,
        settings=settings,
        actor=UserId(stored.actor) if stored.actor is not None else None,
        at=stored.at,
        reconstructed=stored.reconstructed,
        group=group,
        group_curation=group_curation,
        group_change=_group_change(stored),
        order=tuple(GroupId(value) for value in stored.group_ids)
        if stored.group_ids is not None
        else None,
    )


def _group_change(stored: _PermissionEventDocument) -> GroupChangeRecord | None:
    if stored.change not in GROUP_SET_CHANGES or stored.group_id is None:
        return None
    return GroupChangeRecord(
        group_id=GroupId(stored.group_id),
        group_name=stored.group_name or "",
        parent_id=GroupId(stored.parent_id) if stored.parent_id is not None else None,
        grants=frozenset(Grant.parse(text) for text in stored.grants)
        if stored.grants is not None
        else None,
        overrides={Grant.parse(text): value for text, value in stored.overrides.items()}
        if stored.overrides is not None
        else None,
        reason=stored.reason,
        join_link_id=JoinLinkId(stored.join_link_id) if stored.join_link_id is not None else None,
    )


class _AccountStateDocument(StoredDocument):
    """An installation permission transition in the same append-only history."""

    id: uuid.UUID = Field(alias="_id")
    user_id: uuid.UUID
    actor: uuid.UUID
    at: datetime
    previous_state: AccountState | None
    state: AccountState
    change: str = "account_state_changed"


class PermissionEventRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, event: PermissionEvent) -> None:
        curation = event.curation
        settings = event.settings
        group = event.group or event.group_curation or event.group_change
        change = event.group_change
        document = _PermissionEventDocument(
            id=event.id.value,
            project_id=event.project_id.value if event.project_id is not None else None,
            change=event.change,
            user_id=event.user_id.value if event.user_id is not None else None,
            role=event.membership.role
            if event.membership is not None
            else (event.group.role if event.group is not None else None),
            assignment_id=curation.assignment_id.value if curation is not None else None,
            item_kind=curation.scope.item_kind.name if curation is not None else None,
            item_id=(
                curation.scope.item_id.value
                if curation is not None and curation.scope.item_id is not None
                else None
            ),
            actor=event.actor.value if event.actor is not None else None,
            at=event.at,
            reconstructed=event.reconstructed,
            settings=(
                ProjectSettingsDocument.of(settings.settings) if settings is not None else None
            ),
            changed=sorted(settings.changed) if settings is not None else None,
            reason=settings.reason if settings is not None else (change.reason if change else None),
            group_id=group.group_id.value if group is not None else None,
            group_name=group.group_name if group is not None else None,
            curated_kinds=sorted(kind.name for kind in event.group_curation.kinds)
            if event.group_curation is not None
            else None,
            parent_id=change.parent_id.value
            if change is not None and change.parent_id is not None
            else None,
            grants=sorted(str(grant) for grant in change.grants)
            if change is not None and change.grants is not None
            else None,
            overrides={str(grant): value for grant, value in change.overrides.items()}
            if change is not None and change.overrides is not None
            else None,
            group_ids=[group_id.value for group_id in event.order]
            if event.order is not None
            else None,
            join_link_id=change.join_link_id.value
            if change is not None and change.join_link_id is not None
            else None,
        )
        stored = document.to_document()
        if stored["join_link_id"] is None:
            # Only an event that came through a join link names it; others keep their shape.
            del stored["join_link_id"]
        if await self._collection.insert_one(stored) is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new permission event ID is not unique.")

    async def insert_once(self, event: PermissionEvent) -> bool:
        """Insert an event with an identifier derived from what it records; False if it is
        recorded already (a move to groups run again after it stopped part way)."""
        try:
            await self.insert(event)
        except DmwError:
            return False
        return True

    async def installation_group_events(self) -> list[PermissionEvent]:
        """The changes of installation groups themselves, which every project sees."""
        documents = await self._collection.find_many(
            {"project_id": None, "change": {"$in": sorted(GROUP_SET_CHANGES)}},
            sort=(("_id", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_event_from(document) for document in documents]

    async def list_for(self, project_id: ProjectId, *, limit: int | None) -> list[PermissionEvent]:
        """The project's events in recorded order; with `limit`, the newest that many."""
        if limit is None:
            documents = await self._collection.find_many(
                {"project_id": project_id.value},
                sort=(("_id", SortDirection.ASCENDING),),
                limit=None,
            )
            return [_event_from(document) for document in documents]
        documents = await self._collection.find_many(
            {"project_id": project_id.value}, sort=(("_id", SortDirection.DESCENDING),), limit=limit
        )
        return [_event_from(document) for document in reversed(documents)]

    async def lifecycle_records(self, project_id: ProjectId) -> list[PermissionEvent]:
        """The project's deletions, restores and purges (F121) in recorded order."""
        documents = await self._collection.find_many(
            {
                "project_id": project_id.value,
                "change": {"$in": [change.value for change in LIFECYCLE_CHANGES]},
            },
            sort=(("_id", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_event_from(document) for document in documents]

    async def settings_records(self, project_id: ProjectId) -> list[PermissionEvent]:
        """The project's rule records (ST-1) in recorded order."""
        documents = await self._collection.find_many(
            {
                "project_id": project_id.value,
                "change": PermissionChange.PROJECT_SETTINGS_CHANGED.value,
            },
            sort=(("_id", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_event_from(document) for document in documents]

    async def settings_record_before(
        self, project_id: ProjectId, before: PermissionEventId
    ) -> PermissionEvent | None:
        documents = await self._collection.find_many(
            {
                "project_id": project_id.value,
                "change": PermissionChange.PROJECT_SETTINGS_CHANGED.value,
                "_id": {"$lt": before.value},
            },
            sort=(("_id", SortDirection.DESCENDING),),
            limit=1,
        )
        return _event_from(documents[0]) if documents else None

    async def group_name_at(
        self, project_id: ProjectId, group_id: GroupId, *, through: PermissionEventId
    ) -> str | None:
        documents = await self._collection.find_many(
            {
                "project_id": project_id.value,
                "group_id": group_id.value,
                "_id": {"$lte": through.value},
                **_NAMED,
            },
            sort=(("_id", SortDirection.DESCENDING),),
            limit=1,
            fields=("group_name",),
        )
        return _GroupNameDocument.from_document(documents[0]).group_name if documents else None

    async def removals(
        self, project_id: ProjectId | None, group_ids: Collection[GroupId]
    ) -> dict[GroupId, PermissionEventId]:
        if not group_ids:
            return {}
        documents = await self._collection.find_many(
            {
                "project_id": None if project_id is None else project_id.value,
                "change": PermissionChange.GROUP_REMOVED.value,
                "group_id": {"$in": [group_id.value for group_id in group_ids]},
            },
            sort=(("_id", SortDirection.ASCENDING),),
            limit=None,
            fields=("group_id",),
        )
        removals: dict[GroupId, PermissionEventId] = {}
        for document in documents:
            removal = _RemovalDocument.from_document(document)
            removals.setdefault(GroupId(removal.group_id), PermissionEventId(removal.id))
        return removals

    async def settings_in_force(
        self, project_id: ProjectId, at: datetime
    ) -> ProjectSettings | None:
        documents = await self._collection.find_many(
            {
                "project_id": project_id.value,
                "change": PermissionChange.PROJECT_SETTINGS_CHANGED.value,
                "at": {"$lte": at},
                "settings": {"$ne": None},
            },
            sort=(("_id", SortDirection.DESCENDING),),
            limit=1,
        )
        stored = _PermissionEventDocument.from_document(documents[0]) if documents else None
        return (
            stored.settings.domain() if stored is not None and stored.settings is not None else None
        )

    async def insert_installation_settings(self, record: InstallationSettingsRecord) -> None:
        event = InstallationSettingsEvent(
            id=PermissionEventId.generate().value,
            actor=record.actor.value if record.actor is not None else None,
            at=record.at,
            settings=InstallationSettingsDocument.of(record.settings),
            changed=sorted(record.changed),
            reason=record.reason,
        )
        if await self._collection.insert_one(event.to_document()) is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new permission event ID is not unique.")

    async def installation_settings_records(
        self, *, limit: int | None
    ) -> list[InstallationSettingsRecord]:
        """The installation's settings records, oldest first; with `limit`, the newest."""
        documents = await self._collection.find_many(
            {"change": INSTALLATION_SETTINGS_CHANGED},
            sort=(("_id", SortDirection.DESCENDING),),
            limit=limit,
        )
        return [
            _installation_record(InstallationSettingsEvent.from_document(document))
            for document in reversed(documents)
        ]

    async def insert_account_event(self, change: AccountStateChange) -> None:
        document = _AccountStateDocument(
            id=change.id.value,
            user_id=change.user_id.value,
            actor=change.actor.value,
            at=change.at,
            previous_state=change.previous_state,
            state=change.state,
        )
        if await self._collection.insert_one(document.to_document()) is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new permission event ID is not unique.")

    async def account_history(self, *, limit: int) -> list[AccountStateChange]:
        documents = await self._collection.find_many(
            {"change": "account_state_changed"},
            sort=(("_id", SortDirection.DESCENDING),),
            limit=limit,
        )
        return [
            _account_change(_AccountStateDocument.from_document(document))
            for document in reversed(documents)
        ]


def _installation_record(event: InstallationSettingsEvent) -> InstallationSettingsRecord:
    return InstallationSettingsRecord(
        settings=event.settings.domain(),
        changed=event.changed_settings(),
        reason=event.reason,
        actor=UserId(event.actor) if event.actor is not None else None,
        at=event.at,
    )


def _account_change(document: _AccountStateDocument) -> AccountStateChange:
    return AccountStateChange(
        id=PermissionEventId(document.id),
        user_id=UserId(document.user_id),
        actor=UserId(document.actor),
        at=document.at,
        previous_state=document.previous_state,
        state=document.state,
    )
