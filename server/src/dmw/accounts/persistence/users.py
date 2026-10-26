"""Users collection."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.credentials import PasswordHash
from dmw.accounts.domain.preferences import (
    UserPreferences,
    UserPreferencesChange,
    WorkflowGraphDensity,
)
from dmw.accounts.domain.users import (
    AccountRole,
    AccountState,
    MessageLocale,
    User,
    UserCredentials,
)
from dmw.accounts.domain.values import DisplayName, EmailAddress
from dmw.kernel.ids import UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.kernel.persistence.documents import DocumentCollection, InsertOutcome

USERS_COLLECTION_NAME: Final = "accounts_users"

USER_INDEXES: Final = (
    IndexDefinition(name="email_unique", keys=(("email", SortDirection.ASCENDING),), unique=True),
    IndexDefinition(
        # At most one user carries the flag, so the first administrator is set up once,
        # in one atomic insert.
        name="first_administrator_unique",
        keys=(("first_administrator", SortDirection.ASCENDING),),
        unique=True,
        partial_filter={"first_administrator": True},
    ),
)


class _PreferencesDocument(StoredDocument):
    """The user's own view settings; each one added later reads as its default."""

    workflow_graph_density: WorkflowGraphDensity = WorkflowGraphDensity.STANDARD

    def domain(self) -> UserPreferences:
        return UserPreferences(workflow_graph_density=self.workflow_graph_density)


class _UserDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    email: str
    display_name: str
    account_role: AccountRole
    state: AccountState
    password_hash: str
    first_administrator: bool
    created_at: datetime
    # Added with self-registration; older records have none and read as English.
    locale: MessageLocale = MessageLocale.ENGLISH
    notify_sign_ups: bool = False
    # Added with the Workflow graph's density; older records have none and read as defaults.
    preferences: _PreferencesDocument = _PreferencesDocument()


def _user_from(document: _UserDocument) -> User:
    return User(
        id=UserId(document.id),
        email=EmailAddress(document.email),
        display_name=DisplayName(document.display_name),
        account_role=document.account_role,
        state=document.state,
        created_at=document.created_at,
        locale=document.locale,
        notify_sign_ups=document.notify_sign_ups,
    )


class UserRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(
        self, user: User, password_hash: PasswordHash, *, first_administrator: bool
    ) -> InsertOutcome:
        """`DUPLICATE_KEY` if the email is taken, or if `first_administrator` is set and
        the first administrator already exists."""
        document = _UserDocument(
            id=user.id.value,
            email=user.email.normalised,
            display_name=user.display_name.text,
            account_role=user.account_role,
            state=user.state,
            password_hash=password_hash.encoded,
            first_administrator=first_administrator,
            created_at=user.created_at,
            locale=user.locale,
            notify_sign_ups=user.notify_sign_ups,
        )
        return await self._collection.insert_one(document.to_document())

    async def delete(self, user_id: UserId) -> bool:
        return await self._collection.delete_one({"_id": user_id.value})

    async def find_by_id(self, user_id: UserId) -> User | None:
        document = await self._collection.find_one({"_id": user_id.value})
        return _user_from(_UserDocument.from_document(document)) if document is not None else None

    async def find_by_email(self, email: EmailAddress) -> User | None:
        credentials = await self.find_credentials_by_email(email)
        return credentials.user if credentials is not None else None

    async def find_credentials_by_email(self, email: EmailAddress) -> UserCredentials | None:
        document = await self._collection.find_one({"email": email.normalised})
        if document is None:
            return None
        stored = _UserDocument.from_document(document)
        return UserCredentials(
            user=_user_from(stored), password_hash=PasswordHash(stored.password_hash)
        )

    async def find_by_ids(self, user_ids: Iterable[UserId]) -> dict[UserId, User]:
        documents = await self._collection.find_many(
            {"_id": {"$in": [user_id.value for user_id in user_ids]}}, sort=(), limit=None
        )
        users = (_user_from(_UserDocument.from_document(document)) for document in documents)
        return {user.id: user for user in users}

    async def list_all(self) -> list[User]:
        documents = await self._collection.find_many(
            {}, sort=(("email", SortDirection.ASCENDING),), limit=None
        )
        return [_user_from(_UserDocument.from_document(document)) for document in documents]

    async def first_administrator_exists(self) -> bool:
        return await self._collection.count({"first_administrator": True}) > 0

    async def replace_password_hash(
        self, user_id: UserId, *, expected: PasswordHash, replacement: PasswordHash
    ) -> bool:
        """Replace the hash only if it is still `expected`, so a concurrent change wins."""
        return await self._collection.update_one(
            {"_id": user_id.value, "password_hash": expected.encoded},
            {"$set": {"password_hash": replacement.encoded}},
        )

    async def find_credentials_by_id(self, user_id: UserId) -> UserCredentials | None:
        document = await self._collection.find_one({"_id": user_id.value})
        if document is None:
            return None
        stored = _UserDocument.from_document(document)
        return UserCredentials(
            user=_user_from(stored), password_hash=PasswordHash(stored.password_hash)
        )

    async def list_in_states(self, states: Iterable[AccountState]) -> list[User]:
        documents = await self._collection.find_many(
            {"state": {"$in": [state.value for state in states]}},
            sort=(("created_at", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_user_from(_UserDocument.from_document(document)) for document in documents]

    async def set_password_hash(self, user_id: UserId, password_hash: PasswordHash) -> bool:
        """Replace the hash whatever it is now: a password reset."""
        return await self._collection.update_one(
            {"_id": user_id.value}, {"$set": {"password_hash": password_hash.encoded}}
        )

    async def change_state(
        self, user_id: UserId, *, expected: AccountState, target: AccountState
    ) -> User | None:
        """Move from `expected` to `target`; None if the user is not in `expected` now."""
        document = await self._collection.find_one_and_update(
            {"_id": user_id.value, "state": expected.value},
            {"$set": {"state": target.value}},
        )
        return _user_from(_UserDocument.from_document(document)) if document is not None else None

    async def set_sign_up_notifications(self, user_id: UserId, *, enabled: bool) -> User:
        document = await self._collection.find_one_and_update(
            {"_id": user_id.value}, {"$set": {"notify_sign_ups": enabled}}
        )
        if document is None:
            message = "Authenticated administrator no longer exists"
            raise RuntimeError(message)
        return _user_from(_UserDocument.from_document(document))

    async def preferences_of(self, user_id: UserId) -> UserPreferences | None:
        """The user's view settings; None if there is no such user."""
        document = await self._collection.find_one({"_id": user_id.value})
        return _UserDocument.from_document(document).preferences.domain() if document else None

    async def change_preferences(
        self, user_id: UserId, change: UserPreferencesChange
    ) -> UserPreferences | None:
        """Set each setting `change` names, one field at a time, so that two changes of
        different settings never undo each other. None if there is no such user."""
        fields: dict[str, object] = {}
        if change.workflow_graph_density is not None:
            fields["preferences.workflow_graph_density"] = change.workflow_graph_density.value
        if not fields:
            return await self.preferences_of(user_id)
        document = await self._collection.find_one_and_update(
            {"_id": user_id.value}, {"$set": fields}
        )
        return _UserDocument.from_document(document).preferences.domain() if document else None
