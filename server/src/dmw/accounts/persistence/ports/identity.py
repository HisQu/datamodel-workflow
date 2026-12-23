"""Record ports of accounts and what proves who someone is: users, sessions, invitations,
join links, email and scoped tokens, and avatars."""

from __future__ import annotations

from enum import StrEnum, unique
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    from dmw.accounts.domain.avatars import AvatarPicture
    from dmw.accounts.domain.connector_setup_guide import (
        ConnectorSetupGuide,
        ConnectorSetupGuideState,
    )
    from dmw.accounts.domain.credentials import PasswordHash, TokenDigest
    from dmw.accounts.domain.email_tokens import EmailToken, EmailTokenPurpose
    from dmw.accounts.domain.identifiers import (
        EmailTokenId,
        InvitationId,
        JoinLinkId,
        ScopedTokenId,
        SessionId,
    )
    from dmw.accounts.domain.invitations import Invitation, InvitationState
    from dmw.accounts.domain.join_links import JoinLink
    from dmw.accounts.domain.member_suggestions import SuggestionQuery
    from dmw.accounts.domain.preferences import (
        AutoSettleAfter,
        UserPreferences,
        UserPreferencesChange,
    )
    from dmw.accounts.domain.scoped_tokens import ScopedToken, TokenScopeFilter
    from dmw.accounts.domain.sessions import Session, SessionState
    from dmw.accounts.domain.users import AccountRole, AccountState, User, UserCredentials
    from dmw.accounts.domain.values import DisplayName, EmailAddress
    from dmw.kernel.ids import ProjectId, UserId


@unique
class AccountInsert(StrEnum):
    """What storing a new account came to. Both refusals are kept by the store itself, so
    of two concurrent writers only one gets `INSERTED`."""

    INSERTED = "inserted"
    EMAIL_TAKEN = "email_taken"
    """Another account holds the email."""
    FIRST_ADMINISTRATOR_EXISTS = "first_administrator_exists"
    """The account was to be the first administrator, and there is one."""


class OwnAccountRecords(Protocol):
    """What a person changes in their own account, on the users collection."""

    async def change_display_name(self, user_id: UserId, name: DisplayName) -> bool:
        """Set the name and nothing else; false if there is no such account."""
        ...

    async def change_password(
        self, user_id: UserId, *, generation: int, password_hash: PasswordHash
    ) -> bool:
        """Set a new credential: the hash, and the next credential generation, only while the
        active account is still at `generation`; false otherwise."""
        ...


class UserRecords(Protocol):
    async def insert(
        self, user: User, password_hash: PasswordHash | None, *, first_administrator: bool
    ) -> AccountInsert: ...

    async def delete(self, user_id: UserId) -> bool: ...

    async def find_by_id(self, user_id: UserId) -> User | None: ...

    async def find_by_email(self, email: EmailAddress) -> User | None: ...

    async def find_credentials_by_email(self, email: EmailAddress) -> UserCredentials | None: ...

    async def find_by_ids(self, user_ids: Iterable[UserId]) -> dict[UserId, User]: ...

    async def find_joinable(self, user_id: UserId) -> User | None:
        """The account, if it may be added to a project: active, and not an invitation's or
        a seed's placeholder, nor the installation's."""
        ...

    async def list_joinable(self) -> list[User]:
        """Every account `find_joinable` finds, by email."""
        ...

    async def find_suggestions(
        self, query: SuggestionQuery, *, excluding: Iterable[UserId], limit: int
    ) -> list[User]:
        """Active accounts, by name, with a name word starting with the query or with the
        query as their whole email (`member_suggestions`)."""
        ...

    async def find_installation(self) -> User | None:
        """The installation's own account, if made (ADR-0037 D1)."""
        ...

    async def list_all(self) -> list[User]:
        """People's accounts, by email; the installation's is no one to manage."""
        ...

    async def first_administrator_exists(self) -> bool: ...

    async def replace_password_hash(
        self, user_id: UserId, *, expected: PasswordHash, replacement: PasswordHash
    ) -> bool:
        """Replace the hash only if it is still `expected`, so a concurrent change wins.
        A rehash of the same password; it sets no new credential."""
        ...

    async def find_credentials_by_id(self, user_id: UserId) -> UserCredentials | None: ...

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
        ...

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
        ...

    async def list_in_states(self, states: Iterable[AccountState]) -> list[User]: ...

    async def count_persons_in_states(self, states: Iterable[AccountState]) -> int:
        """People's accounts in `states`; the installation's own is no one's."""
        ...

    async def change_account_role(
        self, user_id: UserId, *, expected: AccountRole, target: AccountRole
    ) -> User | None:
        """Move from `expected` to `target`; None if the account's role is not `expected` now."""
        ...

    async def change_state(
        self, user_id: UserId, *, expected: AccountState, target: AccountState
    ) -> User | None:
        """Move from `expected` to `target`; None if the user is not in `expected` now."""
        ...

    async def set_sign_up_notifications(self, user_id: UserId, *, enabled: bool) -> User: ...

    async def preferences_of(self, user_id: UserId) -> UserPreferences | None:
        """The user's view settings; None if there is no such user."""
        ...

    async def change_preferences(
        self, user_id: UserId, change: UserPreferencesChange
    ) -> UserPreferences | None:
        """Set each setting `change` names, one field at a time, so that two changes of
        different settings never undo each other. None if there is no such user."""
        ...

    async def auto_settling(self) -> list[tuple[UserId, AutoSettleAfter]]:
        """Active users whose Threads settle themselves, with after how long (F69)."""
        ...

    async def connector_setup_guide_of(self, user_id: UserId) -> ConnectorSetupGuide | None:
        """The guide's stored state; None if there is no such user."""
        ...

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
        ...


class SessionRecords(Protocol):
    async def insert(self, session: Session, token_digest: TokenDigest) -> None: ...

    async def find_by_token_digest(self, token_digest: TokenDigest) -> Session | None: ...

    async def find_by_id(self, session_id: SessionId) -> Session | None: ...

    async def finish(
        self, session_id: SessionId, *, target: SessionState, now: datetime
    ) -> Session | None:
        """Move an active, unexpired session to `target`; None if it is not one now."""
        ...

    async def finish_all_of_user(
        self, user_id: UserId, *, target: SessionState, now: datetime
    ) -> int: ...

    async def finish_others_of_user(
        self, user_id: UserId, *, keep: SessionId, target: SessionState, now: datetime
    ) -> int:
        """`finish_all_of_user` for every session but `keep`."""
        ...


class InvitationRecords(Protocol):
    async def insert(self, invitation: Invitation, token_digest: TokenDigest) -> bool:
        """True if written; false if a stored-pending invitation for the email exists."""
        ...

    async def find_by_token_digest(self, token_digest: TokenDigest) -> Invitation | None: ...

    async def find_by_id(self, invitation_id: InvitationId) -> Invitation | None: ...

    async def find_accepted_by(self, user_id: UserId) -> Invitation | None:
        """The invitation whose acceptance made this account, if one did."""
        ...

    async def find_stored_pending_for(self, email: EmailAddress) -> Invitation | None: ...

    async def list_for(self, project_id: ProjectId | None) -> list[Invitation]:
        """The invitations into `project_id`, newest first; all invitations if None."""
        ...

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
        ...

    async def delete_all_in(self, project_id: ProjectId) -> int:
        """The invitations into the project, at its purge (F121)."""
        ...


class JoinLinkRecords(Protocol):
    async def insert(self, link: JoinLink, token_digest: TokenDigest) -> None: ...

    async def find_by_token_digest(self, token_digest: TokenDigest) -> JoinLink | None: ...

    async def find_by_id(self, link_id: JoinLinkId) -> JoinLink | None: ...

    async def list_for(self, project_id: ProjectId) -> list[JoinLink]:
        """The project's links, newest first."""
        ...

    async def join(self, link: JoinLink, user_id: UserId, *, now: datetime) -> bool:
        """Add the account and count its use, only while the link is unrevoked, unexpired at
        `now`, below its limit and the account has not joined through it: one conditional
        write, the join's commit point, ordered against revoking on the link."""
        ...

    async def give_back(self, link_id: JoinLinkId, user_id: UserId) -> bool:
        """Take the account out and give its use back; false if it has not joined."""
        ...

    async def revoke(self, link_id: JoinLinkId, *, by: UserId, now: datetime) -> bool:
        """False if it is revoked already."""
        ...

    async def delete_all_in(self, project_id: ProjectId) -> int:
        """The project's links, at its purge (F121)."""
        ...


class EmailTokenRecords(Protocol):
    async def supersede_pending(
        self, user_id: UserId, purpose: EmailTokenPurpose, *, now: datetime
    ) -> int:
        """Mark the user's pending tokens of `purpose` superseded; only the next one counts."""
        ...

    async def insert(self, token: EmailToken, token_digest: TokenDigest) -> None: ...

    async def finish_pending(self, token_id: EmailTokenId, *, now: datetime) -> None:
        """Mark the token used if it is still pending; otherwise leave it as it is."""
        ...

    async def find_by_digest(self, token_digest: TokenDigest) -> EmailToken | None: ...


class ScopedTokenRecords(Protocol):
    async def insert(self, token: ScopedToken, token_digest: TokenDigest) -> None: ...

    async def find_by_digest(self, token_digest: TokenDigest) -> ScopedToken | None: ...

    async def revoke_matching(self, scope_filter: TokenScopeFilter, *, now: datetime) -> int:
        """Revoke every active token whose scope matches; return how many."""
        ...

    async def revoke(self, token_id: ScopedTokenId, *, now: datetime) -> bool:
        """Revoke one token if it is active; False if it was not."""
        ...

    async def revoke_all_of_user(self, user_id: UserId, *, now: datetime) -> int:
        """Revoke every active token of the user, whatever its scope; return how many."""
        ...

    async def delete_all_in(self, project_id: ProjectId) -> int:
        """The tokens bound to the project, at its purge (F121)."""
        ...


class AvatarRecords(Protocol):
    async def replace(self, picture: AvatarPicture) -> None:
        """Store `picture` as the account's one picture, replacing any before it."""
        ...

    async def find(self, user_id: UserId) -> AvatarPicture | None: ...

    async def remove(self, user_id: UserId) -> bool:
        """False if the account had no picture."""
        ...
