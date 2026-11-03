"""Users collection."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.connector_setup_guide import (
    ConnectorSetupGuide,
    ConnectorSetupGuideState,
)
from dmw.accounts.domain.credentials import PasswordHash
from dmw.accounts.domain.preferences import (
    AutoSettleAfter,
    PersonalMemoryPolicy,
    StarredLlm,
    StarredRouteKind,
    UserPreferences,
    UserPreferencesChange,
    WorkflowGraphDensity,
    WorkflowGraphLayout,
)
from dmw.accounts.domain.users import (
    INITIAL_CREDENTIAL_GENERATION,
    AccountKind,
    AccountRole,
    AccountState,
    MessageLocale,
    User,
    UserCredentials,
)
from dmw.accounts.domain.values import DisplayName, EmailAddress
from dmw.accounts.persistence.ports.identity import AccountInsert
from dmw.accounts.persistence.settings_documents import (
    ReasoningLevelDocument,
    reasoning_levels_of,
)
from dmw.kernel.ids import UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.member_suggestions import SuggestionQuery
    from dmw.kernel.persistence.documents import Document, DocumentCollection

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
    IndexDefinition(
        # One installation account (ADR-0037 D1), made at most once even if starts race.
        name="installation_unique",
        keys=(("kind", SortDirection.ASCENDING),),
        unique=True,
        partial_filter={"kind": AccountKind.INSTALLATION.value},
    ),
)


class _StarredLlmDocument(StoredDocument):
    route_kind: StarredRouteKind
    route: str
    model_id: str


class _PreferencesDocument(StoredDocument):
    """The user's own view settings; each one added later reads as its default."""

    workflow_graph_density: WorkflowGraphDensity = WorkflowGraphDensity.STANDARD
    personal_memory_policy: PersonalMemoryPolicy = PersonalMemoryPolicy.OFF
    workflow_graph_layout: WorkflowGraphLayout = WorkflowGraphLayout.HORIZONTAL
    open_help_in_new_tab: bool = True
    auto_settle_after: AutoSettleAfter = AutoSettleAfter.OFF
    favourite_workflows: list[str] = Field(default_factory=list)
    starred_llms: list[_StarredLlmDocument] = Field(default_factory=list)
    reasoning_levels: list[ReasoningLevelDocument] = Field(default_factory=list)

    def domain(self) -> UserPreferences:
        return UserPreferences(
            workflow_graph_density=self.workflow_graph_density,
            personal_memory_policy=self.personal_memory_policy,
            workflow_graph_layout=self.workflow_graph_layout,
            open_help_in_new_tab=self.open_help_in_new_tab,
            auto_settle_after=self.auto_settle_after,
            favourite_workflows=frozenset(self.favourite_workflows),
            starred_llms=tuple(
                StarredLlm(route_kind=star.route_kind, route=star.route, model_id=star.model_id)
                for star in self.starred_llms
            ),
            # The last entry of an agent wins: two devices that set one agent at once may
            # leave two, and its next change pulls both.
            reasoning_levels=reasoning_levels_of(self.reasoning_levels),
        )


class _ConnectorSetupGuideDocument(StoredDocument):
    """The guided connector setup's stored state (onboarding.md OB-2)."""

    state: ConnectorSetupGuideState = ConnectorSetupGuideState.NOT_INTRODUCED
    changed_at: datetime | None = None

    def domain(self) -> ConnectorSetupGuide:
        return ConnectorSetupGuide(state=self.state, changed_at=self.changed_at)


class _UserDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    email: str
    display_name: str
    account_role: AccountRole
    state: AccountState
    password_hash: str | None
    first_administrator: bool
    created_at: datetime
    # Added with self-registration; older records have none and read as English.
    locale: MessageLocale = MessageLocale.ENGLISH
    notify_sign_ups: bool = False
    email_verified: bool = False
    invited: bool = False
    credential_generation: int = INITIAL_CREDENTIAL_GENERATION
    # Added with the Workflow graph's density; older records have none and read as defaults.
    preferences: _PreferencesDocument = _PreferencesDocument()
    # PK-10: new accounts and later explicit choices must not be reset on restart.
    personal_memory_policy_reset: bool = True
    # Added with the guided connector setup; older records have not met it.
    connector_setup_guide: _ConnectorSetupGuideDocument = _ConnectorSetupGuideDocument()
    # Added with the installation's own account; older records are persons'.
    kind: AccountKind = AccountKind.PERSON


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
        email_verified=document.email_verified,
        invited=document.invited,
        credential_generation=document.credential_generation,
        kind=document.kind,
    )


def _persons() -> Document:
    """People's accounts: not the installation's own (ADR-0037 D1). Records older than the
    kind are persons'."""
    return {"kind": {"$ne": AccountKind.INSTALLATION.value}}


def _may_join_projects() -> Document:
    """Accounts that may be added to a project: active, and not an invitation's or a
    seed's placeholder, nor the installation's. Suggesting and adding members both ask this
    one filter."""
    return {"state": AccountState.ACTIVE.value, "invited": {"$ne": True}, **_persons()}


def _at_generation(generation: int) -> Document:
    """The filter for an account still at credential `generation`. Records written before
    generations existed have none: they are at the initial one."""
    if generation == INITIAL_CREDENTIAL_GENERATION:
        return {"credential_generation": {"$in": [INITIAL_CREDENTIAL_GENERATION, None]}}
    return {"credential_generation": generation}


def _in_guide_state(state: ConnectorSetupGuideState) -> Document:
    """The filter for a user whose guide is in `state`. Records written before the guide
    existed have none: they have not met it."""
    if state is ConnectorSetupGuideState.NOT_INTRODUCED:
        return {"connector_setup_guide.state": {"$in": [state.value, None]}}
    return {"connector_setup_guide.state": state.value}


def _next_generation() -> Document:
    """The update that starts the next credential generation."""
    return {"$inc": {"credential_generation": 1}}


class UserRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(
        self, user: User, password_hash: PasswordHash | None, *, first_administrator: bool
    ) -> AccountInsert:
        document = _UserDocument(
            id=user.id.value,
            email=user.email.normalised,
            display_name=user.display_name.text,
            account_role=user.account_role,
            state=user.state,
            password_hash=None if password_hash is None else password_hash.encoded,
            first_administrator=first_administrator,
            created_at=user.created_at,
            locale=user.locale,
            notify_sign_ups=user.notify_sign_ups,
            email_verified=user.email_verified,
            invited=user.invited,
            credential_generation=user.credential_generation,
            kind=user.kind,
        )
        if await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED:
            return AccountInsert.INSERTED
        if first_administrator and await self.first_administrator_exists():
            return AccountInsert.FIRST_ADMINISTRATOR_EXISTS
        return AccountInsert.EMAIL_TAKEN

    async def delete(self, user_id: UserId) -> bool:
        return await self._collection.delete_one({"_id": user_id.value})

    async def find_by_id(self, user_id: UserId) -> User | None:
        document = await self._collection.find_one({"_id": user_id.value})
        return _user_from(_UserDocument.from_document(document)) if document is not None else None

    async def find_by_email(self, email: EmailAddress) -> User | None:
        document = await self._collection.find_one({"email": email.normalised})
        return _user_from(_UserDocument.from_document(document)) if document is not None else None

    async def find_credentials_by_email(self, email: EmailAddress) -> UserCredentials | None:
        document = await self._collection.find_one({"email": email.normalised})
        if document is None:
            return None
        stored = _UserDocument.from_document(document)
        if stored.password_hash is None:
            return None
        return UserCredentials(
            user=_user_from(stored), password_hash=PasswordHash(stored.password_hash)
        )

    async def find_by_ids(self, user_ids: Iterable[UserId]) -> dict[UserId, User]:
        documents = await self._collection.find_many(
            {"_id": {"$in": [user_id.value for user_id in user_ids]}}, sort=(), limit=None
        )
        users = (_user_from(_UserDocument.from_document(document)) for document in documents)
        return {user.id: user for user in users}

    async def find_joinable(self, user_id: UserId) -> User | None:
        """The account, if it may be added to a project (`_may_join_projects`)."""
        document = await self._collection.find_one({"_id": user_id.value, **_may_join_projects()})
        return _user_from(_UserDocument.from_document(document)) if document is not None else None

    async def list_joinable(self) -> list[User]:
        """Every account that may be added to a project (`_may_join_projects`), by email."""
        documents = await self._collection.find_many(
            _may_join_projects(), sort=(("email", SortDirection.ASCENDING),), limit=None
        )
        return [_user_from(_UserDocument.from_document(document)) for document in documents]

    async def find_suggestions(
        self, query: SuggestionQuery, *, excluding: Iterable[UserId], limit: int
    ) -> list[User]:
        """Active accounts, by name, with a name word starting with the query or with the
        query as their whole email (`member_suggestions`)."""
        matches: list[Document] = [
            {"display_name": {"$regex": query.name_word_pattern, "$options": "i"}}
        ]
        if (email := query.whole_email) is not None:
            matches.append({"email": email.normalised})
        documents = await self._collection.find_many(
            {
                "$or": matches,
                **_may_join_projects(),
                "_id": {"$nin": [user_id.value for user_id in excluding]},
            },
            sort=(("display_name", SortDirection.ASCENDING),),
            limit=limit,
        )
        return [_user_from(_UserDocument.from_document(document)) for document in documents]

    async def find_installation(self) -> User | None:
        """The installation's own account, if made (ADR-0037 D1)."""
        document = await self._collection.find_one({"kind": AccountKind.INSTALLATION.value})
        return _user_from(_UserDocument.from_document(document)) if document is not None else None

    async def list_all(self) -> list[User]:
        """People's accounts, by email; the installation's is no one to manage."""
        documents = await self._collection.find_many(
            _persons(), sort=(("email", SortDirection.ASCENDING),), limit=None
        )
        return [_user_from(_UserDocument.from_document(document)) for document in documents]

    async def first_administrator_exists(self) -> bool:
        return await self._collection.count({"first_administrator": True}) > 0

    async def replace_password_hash(
        self, user_id: UserId, *, expected: PasswordHash, replacement: PasswordHash
    ) -> bool:
        """Replace the hash only if it is still `expected`, so a concurrent change wins.
        A rehash of the same password; it sets no new credential."""
        return await self._collection.update_one(
            {"_id": user_id.value, "password_hash": expected.encoded},
            {"$set": {"password_hash": replacement.encoded}},
        )

    async def find_credentials_by_id(self, user_id: UserId) -> UserCredentials | None:
        document = await self._collection.find_one({"_id": user_id.value})
        if document is None:
            return None
        stored = _UserDocument.from_document(document)
        if stored.password_hash is None:
            return None
        return UserCredentials(
            user=_user_from(stored), password_hash=PasswordHash(stored.password_hash)
        )

    async def mark_email_verified(
        self,
        user: User,
        *,
        target: AccountState,
        generation: int,
        password_hash: PasswordHash | None = None,
    ) -> User | None:
        """Record the email proof and move the account from `user.state` to `target`, in one
        conditional write that also requires credential `generation`, the one the proof was
        issued at. With `password_hash` (a reset) the same write sets it, ends a placeholder
        and starts the next generation. None if the state or the generation changed."""
        values: Document = {"email_verified": True, "state": target.value}
        update: Document = {"$set": values}
        if password_hash is not None:
            values.update({"password_hash": password_hash.encoded, "invited": False})
            update.update(_next_generation())
        document = await self._collection.find_one_and_update(
            {"_id": user.id.value, "state": user.state.value, **_at_generation(generation)},
            update,
        )
        return _user_from(_UserDocument.from_document(document)) if document is not None else None

    async def claim_invited(
        self,
        user_id: UserId,
        *,
        password_hash: PasswordHash,
        display_name: DisplayName,
        account_role: AccountRole | None = None,
    ) -> User | None:
        """Invitation acceptance supplies the first credential, retaining the ID, and starts
        the next credential generation, so no link issued for the placeholder proves the
        claim. Only an unverified pending placeholder: the account still has to verify."""
        values: Document = {
            "password_hash": password_hash.encoded,
            "display_name": display_name.text,
            "invited": False,
        }
        if account_role is not None:
            values["account_role"] = account_role.value
        document = await self._collection.find_one_and_update(
            {
                "_id": user_id.value,
                "invited": True,
                "password_hash": None,
                "state": AccountState.PENDING_VERIFICATION.value,
                "email_verified": {"$ne": True},
            },
            {"$set": values, **_next_generation()},
        )
        return None if document is None else _user_from(_UserDocument.from_document(document))

    async def list_in_states(self, states: Iterable[AccountState]) -> list[User]:
        documents = await self._collection.find_many(
            {"state": {"$in": [state.value for state in states]}},
            sort=(("created_at", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_user_from(_UserDocument.from_document(document)) for document in documents]

    async def change_state(
        self, user_id: UserId, *, expected: AccountState, target: AccountState
    ) -> User | None:
        """Move from `expected` to `target`; None if the user is not in `expected` now."""
        document = await self._collection.find_one_and_update(
            {"_id": user_id.value, "state": expected.value},
            {"$set": {"state": target.value}},
        )
        return _user_from(_UserDocument.from_document(document)) if document is not None else None

    async def change_account_role(
        self, user_id: UserId, *, expected: AccountRole, target: AccountRole
    ) -> User | None:
        """Move from `expected` to `target`; None if the account's role is not `expected` now."""
        document = await self._collection.find_one_and_update(
            {"_id": user_id.value, "account_role": expected.value},
            {"$set": {"account_role": target.value}},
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
        different settings never undo each other; a star is added or removed by itself. None
        if there is no such user."""
        fields: dict[str, object] = {}
        if change.workflow_graph_density is not None:
            fields["preferences.workflow_graph_density"] = change.workflow_graph_density.value
        if change.personal_memory_policy is not None:
            fields["preferences.personal_memory_policy"] = change.personal_memory_policy.value
            fields["personal_memory_policy_reset"] = True
        if change.workflow_graph_layout is not None:
            fields["preferences.workflow_graph_layout"] = change.workflow_graph_layout.value
        if change.open_help_in_new_tab is not None:
            fields["preferences.open_help_in_new_tab"] = change.open_help_in_new_tab
        if change.auto_settle_after is not None:
            fields["preferences.auto_settle_after"] = change.auto_settle_after.value
        added: dict[str, object] = {}
        pulled: dict[str, object] = {}
        if change.favourite_workflow is not None:
            stars = added if change.favourite_workflow.favourite else pulled
            stars["preferences.favourite_workflows"] = str(change.favourite_workflow.workflow)
        if change.starred_llm is not None:
            star = change.starred_llm.llm
            stars = added if change.starred_llm.starred else pulled
            stars["preferences.starred_llms"] = {
                "route_kind": star.route_kind.value,
                "route": star.route,
                "model_id": star.model_id,
            }
        level = change.reasoning_level
        if level is not None:
            # Pulled here, pushed below: MongoDB takes no pull and push of one field at once.
            pulled["preferences.reasoning_levels"] = {"agent_id": level.agent_id}
        update: dict[str, object] = {
            operator: changed
            for operator, changed in (("$set", fields), ("$addToSet", added), ("$pull", pulled))
            if changed
        }
        if not update:
            return await self.preferences_of(user_id)
        document = await self._collection.find_one_and_update({"_id": user_id.value}, update)
        if document is not None and level is not None and level.effort_id is not None:
            entry = {"agent_id": level.agent_id, "effort_id": level.effort_id}
            document = await self._collection.find_one_and_update(
                {"_id": user_id.value}, {"$push": {"preferences.reasoning_levels": entry}}
            )
        return _UserDocument.from_document(document).preferences.domain() if document else None

    async def auto_settling(self) -> list[tuple[UserId, AutoSettleAfter]]:
        """Active users whose Threads settle themselves, with after how long."""
        documents = await self._collection.find_many(
            {
                "state": AccountState.ACTIVE.value,
                # A missing setting reads as off, and `$ne` alone would match it.
                "preferences.auto_settle_after": {
                    "$exists": True,
                    "$ne": AutoSettleAfter.OFF.value,
                },
            },
            sort=(("_id", SortDirection.ASCENDING),),
            limit=None,
        )
        found = [_UserDocument.from_document(document) for document in documents]
        return [(UserId(user.id), user.preferences.auto_settle_after) for user in found]

    async def connector_setup_guide_of(self, user_id: UserId) -> ConnectorSetupGuide | None:
        """The guide's stored state; None if there is no such user."""
        document = await self._collection.find_one({"_id": user_id.value})
        if document is None:
            return None
        return _UserDocument.from_document(document).connector_setup_guide.domain()

    async def change_connector_setup_guide(
        self,
        user_id: UserId,
        *,
        expected: ConnectorSetupGuideState,
        target: ConnectorSetupGuideState,
        at: datetime,
    ) -> ConnectorSetupGuide | None:
        """Move the guide from `expected` to `target` in one conditional write; None if the
        user's guide is not in `expected` now, or there is no such user."""
        document = await self._collection.find_one_and_update(
            {"_id": user_id.value, **_in_guide_state(expected)},
            {"$set": {"connector_setup_guide": {"state": target.value, "changed_at": at}}},
        )
        if document is None:
            return None
        return _UserDocument.from_document(document).connector_setup_guide.domain()
