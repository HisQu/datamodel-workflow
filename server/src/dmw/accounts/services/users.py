"""Administrators list, approve, reject, disable and enable accounts. Disabling ends every
session; approving a registration tells its owner by mail and puts the account into its
groups (F133)."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.group_management import may_manage_person
from dmw.accounts.domain.permissions import Action, InstallationResource, Principal
from dmw.accounts.domain.users import (
    ACCOUNT_STATE_MACHINE,
    PENDING_ACCOUNT_STATES,
    AccountEvent,
    AccountKind,
    AccountRole,
    AccountState,
)
from dmw.accounts.email.messages import EmailTemplate
from dmw.accounts.services.email_links import SIGN_IN_PAGE
from dmw.accounts.services.permission_groups.guard import outranked
from dmw.accounts.services.registration import account_email
from dmw.accounts.services.shared_lookups import apply_account_event, existing_user
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.events import ProjectAccessChanged

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable

    from dmw.accounts.domain.users import User
    from dmw.accounts.email.outbox import EmailOutbox
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.email_links import WebAppLinks
    from dmw.accounts.services.onboarding import AccountOnboarding
    from dmw.accounts.services.permission_groups.guard import GroupGuard
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.accounts.services.sessions import SessionService
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import UserId


def _awaiting_approval(user: User) -> bool:
    """Only claimed registrations in a pending state await an administrator decision."""
    return user.state in PENDING_ACCOUNT_STATES and not user.invited


def _check(user: User, event: AccountEvent) -> None:
    """Refuse what an administrator may not do to this account, before anything is written."""
    if user.kind is AccountKind.INSTALLATION:
        # The installation owns the DMW project and its library (ADR-0037 D1).
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "The installation's own account is not managed here.",
            details={"action": Action.MANAGE_ACCOUNTS.value, "reason": "installation"},
        )
    if event in (
        AccountEvent.APPROVE,
        AccountEvent.APPROVE_UNVERIFIED,
        AccountEvent.REJECT,
    ) and not _awaiting_approval(user):
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "This account is not awaiting an administrator decision.",
            details={"state": user.state.value, "event": event.value},
        )
    ACCOUNT_STATE_MACHINE.apply(user.state, event)


@final
class UserAdministrationService:
    __slots__ = (
        "_access",
        "_clock",
        "_companion_revoker",
        "_events",
        "_guard",
        "_history",
        "_links",
        "_onboarding",
        "_outbox",
        "_reader",
        "_sessions",
        "_users",
    )

    def __init__(  # noqa: PLR0913 - collaborators injected by keyword
        self,
        *,
        users: UserRecords,
        sessions: SessionService,
        access: AccessControl,
        outbox: EmailOutbox,
        links: WebAppLinks,
        history: PermissionHistoryService,
        onboarding: AccountOnboarding,
        events: EventBus,
        clock: Clock,
        reader: PermissionReader,
        guard: GroupGuard,
        companion_revoker: Callable[[UserId], Awaitable[None]] | None = None,
    ) -> None:
        self._onboarding = onboarding
        self._events = events
        self._reader = reader
        self._guard = guard
        self._clock = clock
        self._companion_revoker = companion_revoker
        self._history = history
        self._users = users
        self._sessions = sessions
        self._access = access
        self._outbox = outbox
        self._links = links

    async def display_names(self, user_ids: Iterable[UserId]) -> dict[UserId, str]:
        """Display names of existing users, for showing who wrote what in a Thread. The
        caller has checked that the asking user may read the context they appear in."""
        found = await self._users.find_by_ids(user_ids)
        return {user_id: user.display_name.text for user_id, user in found.items()}

    async def active_principal(self, user_id: UserId) -> Principal | None:
        """Current identity for server work acting on behalf of a stored user ID."""
        user = await self._users.find_by_id(user_id)
        if user is None or user.state is not AccountState.ACTIVE:
            return None
        return Principal(user_id=user.id, account_role=user.account_role)

    async def list_users(self, principal: Principal) -> list[User]:
        await self._require_administrator(principal)
        return await self._users.list_all()

    async def list_pending(self, principal: Principal) -> list[User]:
        """Pending registrations, oldest first, excluding unclaimed seed actors.
        Approval needs a verified email, unless the server sends no mail.
        """
        await self._require_administrator(principal)
        return [
            user
            for user in await self._users.list_in_states(PENDING_ACCOUNT_STATES)
            if _awaiting_approval(user)
        ]

    async def approve(self, principal: Principal, user_id: UserId) -> User:
        """Approve a verified registration. Where the server sends no mail, an account
        whose email is still unverified can be approved too (it never could verify);
        with mail configured it must verify first and this raises the transition error.
        Built provisionally, awaiting acceptance: it decides who may activate accounts."""
        await self._require_administrator(principal)
        user = await existing_user(self._users, user_id)
        unverified_without_mail = (
            user.state is AccountState.PENDING_VERIFICATION and not self._outbox.delivers
        )
        event = AccountEvent.APPROVE_UNVERIFIED if unverified_without_mail else AccountEvent.APPROVE
        _check(user, event)
        # Its groups first: a failure leaves it waiting, and approving again completes it.
        await self._onboarding.join_groups(user, actor=principal.user_id)
        approved = await self._apply(principal, user, event)
        self._outbox.submit(
            account_email(approved, EmailTemplate.ACCOUNT_APPROVED, self._links.page(SIGN_IN_PAGE))
        )
        return approved

    async def reject(self, principal: Principal, user_id: UserId) -> User:
        await self._require_administrator(principal)
        rejected = await self._apply_to_user_id(principal, user_id, AccountEvent.REJECT)
        await self._access_ended(user_id)
        self._outbox.submit(
            account_email(rejected, EmailTemplate.ACCOUNT_REJECTED, self._links.page(SIGN_IN_PAGE))
        )
        return rejected

    async def disable(self, principal: Principal, user_id: UserId) -> User:
        await self._require_administrator(principal)
        if user_id == principal.user_id:
            # Keeps the last administrator from locking everyone out.
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "You may not disable your own account.",
                details={"action": Action.MANAGE_ACCOUNTS.value, "reason": "own_account"},
            )
        state = await self._reader.whole()
        if not may_manage_person(
            state,
            user_id,
            project_id=None,
            actor=principal.user_id,
            administrator=principal.account_role is AccountRole.ADMINISTRATOR,
        ):
            raise outranked()
        await self._guard.keep_on_leaving_everywhere(state, user_id)
        disabled = await self._apply_to_user_id(principal, user_id, AccountEvent.DISABLE)
        await self._access_ended(user_id)
        await self._sessions.revoke_all_of(user_id)
        if self._companion_revoker is not None:
            # Ends the account's sign-ins to companion apps; a failure is recorded and retried.
            await self._companion_revoker(user_id)
        return disabled

    async def enable(self, principal: Principal, user_id: UserId) -> User:
        await self._require_administrator(principal)
        return await self._apply_to_user_id(principal, user_id, AccountEvent.ENABLE)

    async def _require_administrator(self, principal: Principal) -> None:
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())

    async def _apply_to_user_id(
        self, principal: Principal, user_id: UserId, event: AccountEvent
    ) -> User:
        return await self._apply(principal, await existing_user(self._users, user_id), event)

    async def _apply(self, principal: Principal, user: User, event: AccountEvent) -> User:
        _check(user, event)
        changed = await apply_account_event(self._users, user, event)
        await self._history.account_changed(changed, user.state, actor=principal.user_id)
        return changed

    async def _access_ended(self, user_id: UserId) -> None:
        """Whatever the account could do anywhere ends with it (SOT-01c)."""
        await self._events.publish(
            ProjectAccessChanged(
                user_ids=frozenset({user_id}), project_ids=None, at=self._clock.now()
            )
        )

    async def notification_preference(self, principal: Principal) -> bool:
        await self._require_administrator(principal)
        return (await existing_user(self._users, principal.user_id)).notify_sign_ups

    async def set_notification_preference(self, principal: Principal, *, enabled: bool) -> bool:
        await self._require_administrator(principal)
        user = await self._users.set_sign_up_notifications(principal.user_id, enabled=enabled)
        return user.notify_sign_ups
