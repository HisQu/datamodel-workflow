"""Every user reads and moves their own connector setup guide, and nobody else's."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.connector_setup_guide import CONNECTOR_SETUP_GUIDE_STATE_MACHINE

if TYPE_CHECKING:
    from dmw.accounts.domain.connector_setup_guide import (
        ConnectorSetupGuide,
        ConnectorSetupGuideEvent,
    )
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.ports import Clock


@final
class ConnectorSetupGuideService:
    __slots__ = ("_clock", "_users")

    def __init__(self, *, users: UserRecords, clock: Clock) -> None:
        self._users = users
        self._clock = clock

    async def read(self, principal: Principal) -> ConnectorSetupGuide:
        return _found(await self._users.connector_setup_guide_of(principal.user_id))

    async def apply(
        self, principal: Principal, event: ConnectorSetupGuideEvent
    ) -> ConnectorSetupGuide:
        """Apply `event` to the guide as stored now, in one conditional write. A write
        that lost a race is checked again against the state that won, so the second of
        two `dismiss` calls is an illegal transition, not a silent second write."""
        while True:
            current = await self.read(principal)
            target = CONNECTOR_SETUP_GUIDE_STATE_MACHINE.apply(current.state, event)
            changed = await self._users.change_connector_setup_guide(
                principal.user_id, expected=current.state, target=target, at=self._clock.now()
            )
            if changed is not None:
                return changed


def _found(guide: ConnectorSetupGuide | None) -> ConnectorSetupGuide:
    if guide is None:
        # A principal is an active user a session or token proved a moment ago.
        message = "Authenticated user no longer exists"
        raise RuntimeError(message)
    return guide
