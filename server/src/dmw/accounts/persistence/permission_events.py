"""Permission history collection: insert and read only. Nothing updates or deletes it."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.identifiers import CuratorAssignmentId, PermissionEventId
from dmw.accounts.domain.permission_history import (
    CurationGrant,
    MembershipGrant,
    PermissionChange,
    PermissionEvent,
)
from dmw.accounts.domain.project_settings import (
    ProjectSettingChange,
    ProjectSettingName,
    parse_setting_value,
)
from dmw.accounts.domain.projects import CurationScope, ProjectRole
from dmw.accounts.domain.users import AccountState
from dmw.accounts.domain.values import ItemKindName
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

PERMISSION_EVENTS_COLLECTION_NAME: Final = "accounts_permission_events"

PERMISSION_EVENT_INDEXES: Final = (
    IndexDefinition(
        name="project_order",
        keys=(("project_id", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)),
    ),
)


class _PermissionEventDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    change: PermissionChange
    user_id: uuid.UUID | None
    role: ProjectRole | None
    assignment_id: uuid.UUID | None
    item_kind: str | None
    item_id: uuid.UUID | None
    actor: uuid.UUID | None
    at: datetime
    reconstructed: bool
    # Rule changes (PS-1); absent from events recorded before rules existed.
    setting_name: ProjectSettingName | None = None
    setting_value: str | None = None
    reason: str | None = None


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
    setting = None
    if stored.setting_name is not None and stored.setting_value is not None:
        setting = ProjectSettingChange(
            name=stored.setting_name,
            value=parse_setting_value(stored.setting_name, stored.setting_value),
            reason=stored.reason or "",
        )
    return PermissionEvent(
        id=PermissionEventId(stored.id),
        project_id=ProjectId(stored.project_id),
        change=stored.change,
        user_id=UserId(stored.user_id) if stored.user_id is not None else None,
        membership=MembershipGrant(role=stored.role) if stored.role is not None else None,
        curation=curation,
        setting=setting,
        actor=UserId(stored.actor) if stored.actor is not None else None,
        at=stored.at,
        reconstructed=stored.reconstructed,
    )


class AccountPermissionEvent(StoredDocument):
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
        setting = event.setting
        document = _PermissionEventDocument(
            id=event.id.value,
            project_id=event.project_id.value,
            change=event.change,
            user_id=event.user_id.value if event.user_id is not None else None,
            role=event.membership.role if event.membership is not None else None,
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
            setting_name=setting.name if setting is not None else None,
            setting_value=setting.value.value if setting is not None else None,
            reason=setting.reason if setting is not None else None,
        )
        if await self._collection.insert_one(document.to_document()) is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new permission event ID is not unique.")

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

    async def setting_changes(self, project_id: ProjectId) -> list[PermissionEvent]:
        """The project's rule changes (PS-1) in recorded order."""
        documents = await self._collection.find_many(
            {
                "project_id": project_id.value,
                "change": PermissionChange.PROJECT_SETTING_CHANGED.value,
            },
            sort=(("_id", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_event_from(document) for document in documents]

    async def is_empty(self) -> bool:
        return await self._collection.count({}) == 0

    async def insert_account_event(self, event: AccountPermissionEvent) -> None:
        if await self._collection.insert_one(event.to_document()) is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new permission event ID is not unique.")

    async def account_history(self, *, limit: int) -> list[AccountPermissionEvent]:
        documents = await self._collection.find_many(
            {"change": "account_state_changed"},
            sort=(("_id", SortDirection.DESCENDING),),
            limit=limit,
        )
        return [AccountPermissionEvent.from_document(document) for document in reversed(documents)]

    async def email_verification_evidence(self) -> set[UserId]:
        """Old self-verification transitions, excluding admin approval without proof.

        Existing password resets of already active users recorded no transition. Those
        cannot be reconstructed. No account state alone is treated as email proof.
        """
        documents = await self._collection.find_many(
            {
                "change": "account_state_changed",
                "previous_state": AccountState.PENDING_VERIFICATION.value,
                "state": {"$in": [AccountState.PENDING_APPROVAL.value, AccountState.ACTIVE.value]},
            },
            sort=(),
            limit=None,
        )
        events = (AccountPermissionEvent.from_document(document) for document in documents)
        return {UserId(event.user_id) for event in events if event.user_id == event.actor}
