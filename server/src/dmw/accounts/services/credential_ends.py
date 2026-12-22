"""`CredentialEnds`: what ends when an account's credentials end (PRV-179).

| Event | Sessions | Paired PCs | Scoped tokens | Companion sign-ins |
|---|---|---|---|---|
| Own password change | every other one | every one | every one | every one |
| Password reset | every one | every one | every one | every one |
| Disable | every one | refused while off | every one | every one |
| Enable, before its write | every one | (refused until active) | every one | every one |

A change and a reset start a new credential generation: whoever held the old credential
loses everything it gave out (security review L-2). A disable ends what the account gave out,
so that an enable revives no token (ADR-0024); its PCs are only refused while it is off
(accounts.md invariant 8). The enable ends them again first, so whatever a disable left
behind half-way never comes back.

The steps run in the table's order. The sessions end first, so no new token is asked for
through one; the PCs before the tokens, so none is issued to a PC still connected (a
workspace's Git token is issued while the account is still active).

A change, a reset and a disable write first (the new password, the account's state), then
end; an enable ends first, then writes, so a failed end leaves the account off. Every step
runs, whatever the steps before it did: a later grant must not outlive an earlier step's
failure, and nothing retries a change or a reset. Then the first failure is raised and every
failure is logged; a cancellation is not caught and ends the rest. A caller that wrote first
answers with the failure while its write stands. A second attempt ends everything again,
each step being idempotent: the change made again with the new password as the current one,
or a new reset link. A disable cannot be repeated; while the account is off, every grant it
left is refused on use, and the enable ends them before the account is active again.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.accounts.domain.identifiers import SessionId
    from dmw.accounts.services.companion_login import CompanionLoginService
    from dmw.accounts.services.connector_pairing import ConnectorPairingService
    from dmw.accounts.services.scoped_tokens import ScopedTokenService
    from dmw.accounts.services.sessions import SessionService
    from dmw.kernel.ids import UserId

    type _Step = tuple[str, Callable[[], Awaitable[object]]]

_logger: Final = logging.getLogger(__name__)


@final
class CredentialEnds:
    __slots__ = ("_companion", "_connectors", "_sessions", "_tokens")

    def __init__(
        self,
        *,
        sessions: SessionService,
        tokens: ScopedTokenService,
        connectors: ConnectorPairingService,
        companion: CompanionLoginService | None,
    ) -> None:
        self._sessions = sessions
        self._tokens = tokens
        self._connectors = connectors
        self._companion = companion

    async def credentials_replaced(self, user_id: UserId, *, keep: SessionId | None) -> None:
        """A change (`keep`: the session that made it) or a reset (`keep` None)."""
        sessions = self._sessions
        await self._each(
            user_id,
            (
                (
                    "sessions",
                    lambda: (
                        sessions.revoke_all_of(user_id)
                        if keep is None
                        else sessions.revoke_others_of(user_id, keep=keep)
                    ),
                ),
                ("connectors", lambda: self._connectors.revoke_all_of(user_id)),
                ("scoped_tokens", lambda: self._tokens.revoke_all_of(user_id)),
                *self._companion_step(user_id),
            ),
        )

    async def account_closed(self, user_id: UserId) -> None:
        """A disable, after its write; an enable, before its write."""
        await self._each(
            user_id,
            (
                ("sessions", lambda: self._sessions.revoke_all_of(user_id)),
                ("scoped_tokens", lambda: self._tokens.revoke_all_of(user_id)),
                *self._companion_step(user_id),
            ),
        )

    def _companion_step(self, user_id: UserId) -> tuple[_Step, ...]:
        companion = self._companion
        if companion is None:
            return ()
        # Recorded first: an engine that is down is tried again by the retry task.
        return (("companion_sign_ins", lambda: companion.end_sign_ins(user_id)),)

    async def _each(self, user_id: UserId, steps: Sequence[_Step]) -> None:
        failures: list[Exception] = []
        for name, step in steps:
            try:
                await step()
            except Exception as error:
                # The later steps run all the same; the first failure is raised below.
                failures.append(error)
                _logger.exception(
                    "Ending an account's credentials failed at one step; the others run",
                    extra=log_fields(step=name, user=str(user_id)),
                )
        if failures:
            raise failures[0]
