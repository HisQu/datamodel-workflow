"""Invitations collection. It stores the SHA-256 of each acceptance token, never the
token."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.identifiers import GroupId, InvitationId
from dmw.accounts.domain.invitations import Invitation, InvitationState, InvitedMembership
from dmw.accounts.domain.projects import ProjectRole
from dmw.accounts.domain.users import AccountRole
from dmw.accounts.domain.values import EmailAddress
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.accounts.domain.credentials import TokenDigest
    from dmw.kernel.persistence.documents import Document, DocumentCollection

INVITATIONS_COLLECTION_NAME: Final = "accounts_invitations"

INVITATION_INDEXES: Final = (
    IndexDefinition(
        name="token_digest_unique",
        keys=(("token_digest", SortDirection.ASCENDING),),
        unique=True,
    ),
    IndexDefinition(
        # At most one stored-pending invitation per email.
        name="pending_email_unique",
        keys=(("email", SortDirection.ASCENDING),),
        unique=True,
        partial_filter={"stored_state": InvitationState.PENDING.value},
    ),
    IndexDefinition(
        name="project_invited_at",
        keys=(("project_id", SortDirection.ASCENDING), ("invited_at", SortDirection.DESCENDING)),
    ),
)


class _InvitationDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    token_digest: str
    email: str
    account_role: AccountRole
    project_id: uuid.UUID | None
    project_role: ProjectRole | None
    stored_state: InvitationState
    invited_by: uuid.UUID
    invited_at: datetime
    expires_at: datetime
    finished_at: datetime | None
    accepted_user_id: uuid.UUID | None
    group_ids: list[uuid.UUID] = Field(default_factory=list)
    """Absent from invitations made before they carried groups: none (F133)."""
    approves_account: bool = False
    """Absent from invitations made before they could approve: they don't (M-7)."""


def _invitation_from(document: Document) -> Invitation:
    stored = _InvitationDocument.from_document(document)
    membership = (
        InvitedMembership(ProjectId(stored.project_id), stored.project_role)
        if stored.project_id is not None and stored.project_role is not None
        else None
    )
    return Invitation(
        id=InvitationId(stored.id),
        email=EmailAddress(stored.email),
        account_role=stored.account_role,
        membership=membership,
        group_ids=frozenset(GroupId(group) for group in stored.group_ids),
        approves_account=stored.approves_account,
        stored_state=stored.stored_state,
        invited_by=UserId(stored.invited_by),
        invited_at=stored.invited_at,
        expires_at=stored.expires_at,
        finished_at=stored.finished_at,
        accepted_user_id=(
            UserId(stored.accepted_user_id) if stored.accepted_user_id is not None else None
        ),
    )


class InvitationRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, invitation: Invitation, token_digest: TokenDigest) -> bool:
        """True if written; false if a stored-pending invitation for the email exists."""
        membership = invitation.membership
        document = _InvitationDocument(
            id=invitation.id.value,
            token_digest=token_digest.hexadecimal,
            email=invitation.email.normalised,
            account_role=invitation.account_role,
            project_id=membership.project_id.value if membership is not None else None,
            project_role=membership.role if membership is not None else None,
            stored_state=invitation.stored_state,
            invited_by=invitation.invited_by.value,
            invited_at=invitation.invited_at,
            expires_at=invitation.expires_at,
            finished_at=invitation.finished_at,
            accepted_user_id=(
                invitation.accepted_user_id.value
                if invitation.accepted_user_id is not None
                else None
            ),
            group_ids=sorted(group.value for group in invitation.group_ids),
            approves_account=invitation.approves_account,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def find_by_token_digest(self, token_digest: TokenDigest) -> Invitation | None:
        document = await self._collection.find_one({"token_digest": token_digest.hexadecimal})
        return _invitation_from(document) if document is not None else None

    async def find_by_id(self, invitation_id: InvitationId) -> Invitation | None:
        document = await self._collection.find_one({"_id": invitation_id.value})
        return _invitation_from(document) if document is not None else None

    async def find_accepted_by(self, user_id: UserId) -> Invitation | None:
        """The invitation whose acceptance made this account, if one did."""
        document = await self._collection.find_one(
            {"accepted_user_id": user_id.value, "stored_state": InvitationState.ACCEPTED.value}
        )
        return _invitation_from(document) if document is not None else None

    async def find_stored_pending_for(self, email: EmailAddress) -> Invitation | None:
        document = await self._collection.find_one(
            {"email": email.normalised, "stored_state": InvitationState.PENDING.value}
        )
        return _invitation_from(document) if document is not None else None

    async def list_for(self, project_id: ProjectId | None) -> list[Invitation]:
        """The invitations into `project_id`, newest first; all invitations if None."""
        query: Document = {} if project_id is None else {"project_id": project_id.value}
        documents = await self._collection.find_many(
            query, sort=(("invited_at", SortDirection.DESCENDING),), limit=None
        )
        return [_invitation_from(document) for document in documents]

    async def delete_all_in(self, project_id: ProjectId) -> int:
        return await self._collection.delete_many({"project_id": project_id.value})

    async def finish_pending(
        self,
        invitation_id: InvitationId,
        *,
        target: InvitationState,
        now: datetime,
        accepted_user_id: UserId | None,
    ) -> bool:
        """Store a transition out of pending, computed by the state machine. Conditional on
        the stored state being pending and on the observed state agreeing: unexpired, unless
        the target is expired. Of concurrent calls, at most one succeeds."""
        expiry_condition = {"$lte": now} if target is InvitationState.EXPIRED else {"$gt": now}
        return await self._collection.update_one(
            {
                "_id": invitation_id.value,
                "stored_state": InvitationState.PENDING.value,
                "expires_at": expiry_condition,
            },
            {
                "$set": {
                    "stored_state": target.value,
                    "finished_at": now,
                    "accepted_user_id": (
                        accepted_user_id.value if accepted_user_id is not None else None
                    ),
                }
            },
        )
