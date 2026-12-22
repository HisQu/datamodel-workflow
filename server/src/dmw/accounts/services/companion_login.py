"""Login and consent for companion apps, and revoking their engine sessions (ADR-0024).

The engine (Hydra) runs the OIDC protocol. This service answers its two questions, "who is
this?" and "may this app have these claims?", from DMW's own accounts, and nothing else
decides them. A browser never supplies the subject: it comes from the DMW session the bridge
route validated, or from the engine's own record of the login it accepted.

Who may sign in and how the subject is established are ADR-0024's (steps 2, 4 and 5).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.users import AccountState
from dmw.accounts.services.sessions import SessionLapse, lapsed_while_granting, session_standing
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock, OidcEngine
    from dmw.accounts.services.companion_identity import CompanionApp, CompanionIdentityService
    from dmw.accounts.services.sessions import AuthenticatedSession
    from dmw.kernel.ids import UserId

_LOGGER: Final = logging.getLogger(__name__)
_OPENID_SCOPE: Final = "openid"
PREFERRED_USERNAME_CLAIM: Final = "preferred_username"
ROLES_CLAIM: Final = "roles"


@final
class CompanionLoginService:
    __slots__ = ("_clock", "_engine", "_identity", "_storage")

    def __init__(
        self,
        *,
        engine: OidcEngine,
        identity: CompanionIdentityService,
        storage: AccountRecords,
        clock: Clock,
    ) -> None:
        self._engine = engine
        self._identity = identity
        self._storage = storage
        self._clock = clock

    async def complete_login(self, challenge: str, signed_in: AuthenticatedSession) -> str:
        """Accept the engine's login request for the DMW account behind a validated session,
        or reject it. Returns where to send the browser. The account is checked now, so a
        remembered engine login can never let a disabled account in; none is remembered.
        Once accepted, the session is read again: if a change, reset or disable ended it
        meanwhile, the account's app sign-ins are ended and the browser is not sent on, so
        the login never completes; the request answers `authentication_required` (PRV-179)."""
        user = signed_in.user
        request = await self._engine.login_request(challenge)
        app = self._identity.app_of_client(request.client_id)
        if app is None:
            return await self._engine.reject_login(challenge, reason="unknown_client")
        if user.state is not AccountState.ACTIVE or _OPENID_SCOPE not in request.requested_scopes:
            return await self._engine.reject_login(challenge, reason="account_not_active")
        link = await self._identity.link_for_login(app.app_id, user)
        accepted = await self._engine.accept_login(challenge, subject=link.app_subject)
        held = await session_standing(
            self._storage.sessions, self._storage.users, signed_in.session.id, now=self._clock.now()
        )
        if isinstance(held, SessionLapse):
            await self.end_sign_ins(user.id)
            raise lapsed_while_granting(held)
        return accepted

    async def refuse_login(self, challenge: str, *, reason: str) -> str:
        """For a browser without an active DMW session that gave up."""
        return await self._engine.reject_login(challenge, reason=reason)

    async def complete_consent(self, challenge: str) -> str:
        """Release `openid` plus the app's other permitted scopes, and one claim,
        `preferred_username` = the app's pseudonymous subject, for a first-party app, and the
        app's fixed `roles` in the access token (ResearchSpace reads roles there). No name
        and no email are released. Account state and the app are checked again."""
        request = await self._engine.consent_request(challenge)
        app = self._identity.app_of_client(request.client_id)
        if app is None:
            return await self._engine.reject_consent(challenge, reason="unknown_client")
        try:
            actor = await self._identity.resolve_actor(
                app.app_id, issuer=self._identity.issuer, subject=request.subject
            )
        except DmwError:
            return await self._engine.reject_consent(challenge, reason="account_not_active")
        link = actor.link
        if _OPENID_SCOPE not in request.requested_scopes:
            return await self._engine.reject_consent(challenge, reason="account_not_active")
        return await self._engine.accept_consent(
            challenge,
            scopes=_granted(app, request.requested_scopes),
            id_token_claims={PREFERRED_USERNAME_CLAIM: link.local_actor_key},
            access_token_claims={ROLES_CLAIM: list(app.roles)},
        )

    async def complete_logout(self, challenge: str) -> str:
        """Confirm an app-initiated logout at the engine. It ends the engine's sessions of
        that user only; the DMW session and other apps stay (local logout, not single logout)."""
        return await self._engine.accept_logout(challenge)

    async def end_sign_ins(self, user_id: UserId) -> None:
        """Record that the account's engine sessions must end, and try at once. A failure
        stays recorded and `retry_due_revocations` tries again."""
        await self._storage.companion_revocations.request(user_id, now=self._clock.now())
        await self._revoke(user_id)

    async def retry_due_revocations(self) -> int:
        """Try every recorded revocation again; return how many succeeded."""
        succeeded = 0
        for user_id in await self._storage.companion_revocations.due():
            succeeded += await self._revoke(user_id)
        return succeeded

    async def _revoke(self, user_id: UserId) -> int:
        try:
            # The engine knows the account only by its pseudonyms, one per app and link.
            for link in await self._storage.companion_links.list_of_user(user_id):
                await self._engine.revoke_subject(link.app_subject)
        except DmwError as error:
            if error.code is not ErrorCode.DEPENDENCY_UNAVAILABLE:
                raise
            _LOGGER.warning("Revoking engine sessions failed; it stays recorded for a retry.")
            return 0
        await self._storage.companion_revocations.complete(user_id)
        return 1


def _granted(app: CompanionApp, requested: tuple[str, ...]) -> tuple[str, ...]:
    permitted = {_OPENID_SCOPE, *app.scopes}
    return tuple(scope for scope in requested if scope in permitted)
