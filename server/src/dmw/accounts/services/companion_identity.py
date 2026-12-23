"""Companion actor links: the pseudonymous subject each app knows an account by (ADR-0024).

It decides who may sign in to a companion app
and which DMW account an edit there belongs to.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.companion_links import (
    ACTOR_KEY_MAXIMUM_LENGTH,
    COMPANION_LINK_STATE_MACHINE,
    CompanionActorAlias,
    CompanionActorLink,
    CompanionAppId,
    CompanionLinkEvent,
    CompanionLinkState,
)
from dmw.accounts.domain.identifiers import CompanionLinkId
from dmw.accounts.domain.permissions import Action, InstallationResource
from dmw.accounts.domain.users import AccountState
from dmw.accounts.domain.values import checked_reason, invalid_value
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    existing_user,
    lost_transition_error,
    not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.users import User
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.kernel.config import CompanionIdentitySettings
    from dmw.kernel.ids import UserId

_SUBJECT_BYTES: Final = 24
_ALLOCATION_ATTEMPTS: Final = 3


@dataclass(frozen=True, slots=True)
class CompanionApp:
    """A registered companion application and what its sign-in may release."""

    app_id: CompanionAppId
    client_id: str
    scopes: tuple[str, ...]
    roles: tuple[str, ...]
    service_token_sha256: str
    """Empty: the app cannot submit proposals."""


@dataclass(frozen=True, slots=True)
class ResolvedCompanionActor:
    """The live DMW account behind a subject an app presented. Only a current, active
    account with a live link resolves; the caller then checks project membership."""

    link: CompanionActorLink
    user: User


def _unmapped() -> DmwError:
    # One answer for an unknown, retired, mismatched or disabled identity.
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "This identity is not linked to an active DMW account.",
        details={"reason": "companion_actor_not_linked"},
    )


def companion_apps(settings: CompanionIdentitySettings) -> tuple[CompanionApp, ...]:
    """The configured companion apps, as the service knows them."""
    return tuple(
        CompanionApp(
            app_id=CompanionAppId(app.app_id),
            client_id=app.client_id,
            scopes=app.scopes,
            roles=app.roles,
            service_token_sha256=app.service_token_sha256,
        )
        for app in settings.apps
    )


@final
class CompanionIdentityService:
    __slots__ = ("_access", "_apps", "_clock", "_issuer", "_storage")

    def __init__(
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        clock: Clock,
        issuer: str,
        apps: tuple[CompanionApp, ...],
    ) -> None:
        self._storage = storage
        self._access = access
        self._clock = clock
        self._issuer = issuer
        self._apps = apps

    @property
    def issuer(self) -> str:
        return self._issuer

    def app_of_client(self, client_id: str) -> CompanionApp | None:
        return next((app for app in self._apps if app.client_id == client_id), None)

    def app_named(self, app_id: CompanionAppId) -> CompanionApp:
        found = next((app for app in self._apps if app.app_id == app_id), None)
        if found is None:
            raise not_found(ResourceKindName.COMPANION_APP, "No companion app has this ID.")
        return found

    def authenticate_app(self, app_id: CompanionAppId, token: str) -> CompanionApp:
        """The app whose save gateway presented `token`, or `AUTHENTICATION_REQUIRED`. The
        token names no person: the actor is resolved separately (`resolve_actor`)."""
        app = next((app for app in self._apps if app.app_id == app_id), None)
        presented = hashlib.sha256(token.encode("utf-8")).hexdigest()
        if (
            app is None
            or not app.service_token_sha256
            or not hmac.compare_digest(presented, app.service_token_sha256)
        ):
            raise DmwError(
                ErrorCode.AUTHENTICATION_REQUIRED,
                "Send the companion app's service token as 'Authorization: Bearer <token>'.",
            )
        return app

    async def link_for_login(self, app_id: CompanionAppId, user: User) -> CompanionActorLink:
        """The account's live link in the app, made on its first sign-in. The account must
        be active now; a remembered engine login never stands in for that."""
        if user.state is not AccountState.ACTIVE:
            raise _unmapped()
        for _ in range(_ALLOCATION_ATTEMPTS):
            existing = await self._storage.companion_links.find_live(app_id, user.id)
            if existing is not None:
                return existing
            link = CompanionActorLink(
                id=CompanionLinkId.generate(),
                app_id=app_id,
                user_id=user.id,
                app_subject=secrets.token_urlsafe(_SUBJECT_BYTES),
                issuer=self._issuer,
                state=CompanionLinkState.LINKED,
                linked_at=self._clock.now(),
                aliases=(),
                tombstoned_at=None,
                tombstoned_by=None,
                tombstone_reason=None,
            )
            if await self._storage.companion_links.insert(link):
                return link
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A companion subject could not be allocated.")

    async def resolve_actor(
        self, app_id: CompanionAppId, *, issuer: str, subject: str
    ) -> ResolvedCompanionActor:
        """The active account for the exact issuer and subject, or `PERMISSION_DENIED`. A
        stale role claim or a cached tab does not matter: this reads the account now."""
        link = await self._storage.companion_links.find_by_subject(
            app_id, issuer=issuer, subject=subject
        )
        if link is None or link.state is not CompanionLinkState.LINKED:
            raise _unmapped()
        user = await self._storage.users.find_by_id(link.user_id)
        if user is None or user.state is not AccountState.ACTIVE:
            raise _unmapped()
        return ResolvedCompanionActor(link=link, user=user)

    async def historical_actor(
        self, app_id: CompanionAppId, *, actor_key: str
    ) -> CompanionActorLink | None:
        """The link an earlier actor key belongs to, even if it was tombstoned or the account
        is disabled now. For attribution of older proposals; it authorizes nothing."""
        if not 0 < len(actor_key) <= ACTOR_KEY_MAXIMUM_LENGTH:
            return None
        return await self._storage.companion_links.find_by_actor_key(app_id, actor_key)

    async def tombstone(
        self, principal: Principal, app_id: CompanionAppId, user_id: UserId, *, reason: str
    ) -> CompanionActorLink:
        """End the account's link in the app. Its subject keeps resolving for history."""
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        link = await self._storage.companion_links.find_live(app_id, user_id)
        if link is None:
            raise not_found(ResourceKindName.COMPANION_LINK, "The account has no live link.")
        COMPANION_LINK_STATE_MACHINE.apply(link.state, CompanionLinkEvent.TOMBSTONE)
        ended = await self._storage.companion_links.tombstone(
            link, by=principal.user_id, reason=checked_reason(reason), now=self._clock.now()
        )
        if ended is None:
            raise lost_transition_error(
                COMPANION_LINK_STATE_MACHINE,
                CompanionLinkState.TOMBSTONED,
                CompanionLinkEvent.TOMBSTONE,
            )
        return ended

    async def record_alias(
        self,
        principal: Principal,
        app_id: CompanionAppId,
        user_id: UserId,
        *,
        actor_key: str,
        reason: str,
    ) -> CompanionActorLink:
        """Record that an older local user of the app is this account, after an
        administrator proved both. A key already used by another link is refused: a
        duplicate goes to resolution, never to an automatic merge."""
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        await existing_user(self._storage.users, user_id)
        key = actor_key.strip()
        if not 0 < len(key) <= ACTOR_KEY_MAXIMUM_LENGTH:
            raise invalid_value(
                field="actor_key",
                rule="length",
                message=f"An actor key has 1 to {ACTOR_KEY_MAXIMUM_LENGTH} characters.",
            )
        link = await self._storage.companion_links.find_live(app_id, user_id)
        if link is None:
            raise not_found(ResourceKindName.COMPANION_LINK, "The account has no live link.")
        if await self._storage.companion_links.find_by_actor_key(app_id, key) is not None:
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "This actor key belongs to a link already.",
                details={"resource_kind": ResourceKindName.COMPANION_LINK.value},
            )
        return await self._storage.companion_links.add_alias(
            link,
            CompanionActorAlias(
                actor_key=key,
                recorded_by=principal.user_id,
                recorded_at=self._clock.now(),
                reason=checked_reason(reason),
            ),
        )
