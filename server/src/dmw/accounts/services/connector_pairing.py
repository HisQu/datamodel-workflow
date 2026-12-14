"""Pairing connectors by device authorization (RFC 8628, ADR-0009), and managing them.

1. The connector starts an authorization with its public key and description; it gets a
   device code (its secret for polling) and a user code (for the person).
2. The user, logged in in the browser, looks the code up, sees the device, and approves
   or denies it. Approving creates the connector device for that user.
3. The connector polls with its device code until approved, denied or expired.

An authorization is decided at most once (a conditional write on pending and unexpired).
Approving first stores the decision with the new connector's ID (the commit point), then
creates the device; a poll after approval creates it if the server stopped in between.
A revoked device keeps its record, so a late poll never brings it back. Revoking publishes
`ConnectorRevoked`, on which module C closes the connection and revokes its tokens.

A pairing ticket (F122; built provisionally, awaiting acceptance) moves step 2 ahead: the
user, logged in, makes one in the page whose "Connect this PC" link hands it to the
connector app on that PC. The app shows the server and the ticket's account, the person
connects, and the connector starts its authorization with the ticket, which approves it for
that account at once. A ticket is used at most once, like a decision.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.connectors import (
    CONNECTOR_DEVICE_STATE_MACHINE,
    DEVICE_AUTHORIZATION_STATE_MACHINE,
    MAXIMUM_PC_NAME_LENGTH,
    ConnectorDevice,
    ConnectorDeviceEvent,
    ConnectorDeviceState,
    DeviceAuthorization,
    DeviceAuthorizationEvent,
    DeviceAuthorizationState,
    DevicePollStatus,
    PairingTicket,
    PairingTicketState,
    SwitchedOffTool,
    TicketRefusal,
    ToolApprovalMode,
    UserCode,
    checked_device_text,
    checked_switched_off_tools,
)
from dmw.accounts.domain.credentials import SecretToken, TokenPurpose
from dmw.accounts.domain.identifiers import DeviceAuthorizationId, PairingTicketId
from dmw.accounts.domain.sessions import SessionState
from dmw.accounts.domain.users import AccountRole, AccountState
from dmw.accounts.services.shared_lookups import ResourceKindName, lost_transition_error, not_found
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import ConnectorRevoked
from dmw.kernel.ids import ConnectorId
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence
    from datetime import datetime, timedelta

    from pydantic import JsonValue

    from dmw.accounts.domain.connectors import DeviceDescription
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.users import User
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock, SignatureVerifier
    from dmw.accounts.services.connector_policy import ConnectorPolicy
    from dmw.accounts.services.sessions import AuthenticatedSession
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import UserId

_USER_CODE_ATTEMPTS: Final = 5
_logger: Final = logging.getLogger(__name__)


def _ticket_not_valid(
    refusal: TicketRefusal, ticket: PairingTicket | None, **facts: JsonValue
) -> DmwError:
    _logger.info(
        "A pairing ticket was refused",
        extra=log_fields(
            reason=refusal.value,
            pairing_ticket_id=str(ticket.id) if ticket is not None else None,
            **facts,
        ),
    )
    return not_found(ResourceKindName.PAIRING_TICKET, "This pairing link is no longer valid.")


@dataclass(frozen=True, slots=True, kw_only=True)
class StartedDeviceAuthorization:
    """Shown to the connector once: the device code is its secret for polling."""

    authorization: DeviceAuthorization
    device_code: SecretToken
    user_code: UserCode
    poll_interval: timedelta


@dataclass(frozen=True, slots=True, kw_only=True)
class IssuedPairingTicket:
    """Shown to the browser that made it once: the secret goes into its link."""

    ticket: PairingTicket
    secret: SecretToken


@dataclass(frozen=True, slots=True, kw_only=True)
class PairingTicketHolder:
    """The account a ticket pairs with, which the connector app shows before connecting."""

    user: User
    expires_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class DevicePollResult:
    status: DevicePollStatus
    connector_id: ConnectorId | None
    """Set once approved."""
    poll_interval: timedelta


@final
class ConnectorPairingService:
    __slots__ = ("_clock", "_events", "_policy", "_signatures", "_storage")

    def __init__(
        self,
        *,
        storage: AccountRecords,
        signatures: SignatureVerifier,
        clock: Clock,
        policy: ConnectorPolicy,
        events: EventBus,
    ) -> None:
        self._storage = storage
        self._signatures = signatures
        self._clock = clock
        self._policy = policy
        self._events = events

    async def start(
        self, device: DeviceDescription, pairing_ticket: SecretToken | None = None
    ) -> StartedDeviceAuthorization:
        """Start an authorization; with a valid pairing ticket, it is approved for the
        ticket's account at once (F122). An invalid ticket starts nothing."""
        self._policy.require_server_origin()
        if not self._signatures.is_valid_public_key(device.public_key.raw):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The public key is not an Ed25519 public key.",
                details={"field": "public_key", "rule": "ed25519"},
            )
        ticket = None if pairing_ticket is None else (await self._valid_ticket(pairing_ticket))[0]
        started = await self._insert_authorization(device)
        if ticket is not None:
            await self._approve_with_ticket(started.authorization, ticket)
        return started

    async def _insert_authorization(self, device: DeviceDescription) -> StartedDeviceAuthorization:
        now = self._clock.now()
        device_code = SecretToken.issue(TokenPurpose.DEVICE_CODE)
        authorization = DeviceAuthorization(
            id=DeviceAuthorizationId.generate(),
            device=device,
            stored_state=DeviceAuthorizationState.PENDING,
            created_at=now,
            expires_at=now + self._policy.authorization_lifetime,
            last_polled_at=None,
            decided_by=None,
            decided_at=None,
            connector_id=None,
        )
        for _ in range(_USER_CODE_ATTEMPTS):
            user_code = UserCode.generate()
            if await self._storage.device_authorizations.insert(
                authorization,
                device_code_digest=device_code.digest(),
                user_code_digest=user_code.digest(),
            ):
                return StartedDeviceAuthorization(
                    authorization=authorization,
                    device_code=device_code,
                    user_code=user_code,
                    poll_interval=self._policy.poll_interval,
                )
        raise DmwError(ErrorCode.INTERNAL_ERROR, "No free user code was found; try again.")

    async def look_up(self, user_code: UserCode) -> DeviceAuthorization:
        """The authorization behind a code, for its page in the browser."""
        authorization = await self._storage.device_authorizations.find_by_user_code(
            user_code.digest()
        )
        if authorization is None:
            raise not_found(ResourceKindName.DEVICE_AUTHORIZATION, "No pairing has this code.")
        return authorization

    async def approve(self, principal: Principal, user_code: UserCode) -> ConnectorDevice:
        """Pair the device with the principal's account."""
        authorization = await self.look_up(user_code)
        await self._require_room_for_a_connector(principal.user_id)
        return await self._approve(authorization, principal.user_id, ConnectorId.generate())

    async def deny(self, principal: Principal, user_code: UserCode) -> DeviceAuthorization:
        authorization = await self.look_up(user_code)
        await self._decide(authorization, DeviceAuthorizationEvent.DENY, principal.user_id, None)
        return await self.look_up(user_code)

    async def issue_ticket(self, signed_in: AuthenticatedSession) -> IssuedPairingTicket:
        """A new pairing ticket for this signed-in browser's "Connect this PC" link (F122); the
        account's older pending ones end. It lives as long as an authorization waits for a
        person, and no longer than the session that made it."""
        self._policy.require_server_origin()
        now = self._clock.now()
        secret = SecretToken.issue(TokenPurpose.PAIRING_TICKET)
        ticket = PairingTicket(
            id=PairingTicketId.generate(),
            user_id=signed_in.user.id,
            stored_state=PairingTicketState.PENDING,
            issued_at=now,
            expires_at=now + self._policy.authorization_lifetime,
            finished_at=None,
            session_id=signed_in.session.id,
            connector_id=None,
        )
        await self._storage.pairing_tickets.replace_pending(ticket, secret.digest(), now=now)
        _logger.info(
            "A pairing ticket was made", extra=log_fields(pairing_ticket_id=str(ticket.id))
        )
        return IssuedPairingTicket(ticket=ticket, secret=secret)

    async def look_up_ticket(self, secret: SecretToken) -> PairingTicketHolder:
        """The account a valid ticket pairs with, for the connector app's dialog."""
        ticket, user = await self._valid_ticket(secret)
        return PairingTicketHolder(user=user, expires_at=ticket.expires_at)

    async def own_ticket(self, principal: Principal, ticket_id: PairingTicketId) -> PairingTicket:
        """The principal's own ticket, so the browser that made it learns the PC it paired."""
        ticket = await self._storage.pairing_tickets.find_by_id(ticket_id)
        if ticket is None or ticket.user_id != principal.user_id:
            raise not_found(
                ResourceKindName.PAIRING_TICKET, "No pairing ticket of yours has this ID."
            )
        return ticket

    async def poll(self, device_code: SecretToken) -> DevicePollResult:
        """The authorization's status for the connector that started it."""
        authorization = await self._storage.device_authorizations.find_by_device_code(
            device_code.digest()
        )
        if authorization is None or not device_code.has_purpose(TokenPurpose.DEVICE_CODE):
            raise not_found(ResourceKindName.DEVICE_AUTHORIZATION, "No pairing has this code.")
        now = self._clock.now()
        state = authorization.observed_state(now)
        connector_id: ConnectorId | None = None
        if state is DeviceAuthorizationState.APPROVED:
            connector_id = (await self._ensure_device(authorization, paired_at=now)).id
            status = DevicePollStatus.APPROVED
        elif state is DeviceAuthorizationState.PENDING:
            too_early = (
                authorization.last_polled_at is not None
                and now - authorization.last_polled_at < self._policy.poll_interval
            )
            await self._storage.device_authorizations.record_poll(authorization.id, now)
            status = DevicePollStatus.SLOW_DOWN if too_early else DevicePollStatus.PENDING
        else:
            status = DevicePollStatus(state.value)
        return DevicePollResult(
            status=status, connector_id=connector_id, poll_interval=self._policy.poll_interval
        )

    async def list_connectors(self, principal: Principal) -> list[ConnectorDevice]:
        """The principal's own connectors, newest pairing first."""
        return await self._storage.connector_devices.list_of_user(principal.user_id)

    async def owned(self, principal: Principal, connector_id: ConnectorId) -> ConnectorDevice:
        """The principal's own connector; `resource_not_found` for anyone else's."""
        connector = await self._storage.connector_devices.find_by_id(connector_id)
        if connector is None or connector.user_id != principal.user_id:
            raise not_found(ResourceKindName.CONNECTOR, "No connector of yours has this ID.")
        return connector

    async def rename(
        self, principal: Principal, connector_id: ConnectorId, name: str | None
    ) -> ConnectorDevice:
        """Name one of the principal's own active PCs (F78); `None` goes back to the
        computer's own name. Only its owner may: an administrator manages, not names, it."""
        given = None if name is None or name.strip() == "" else name.strip()
        if given is not None:
            checked_device_text(given, field_name="name", maximum_length=MAXIMUM_PC_NAME_LENGTH)
        devices = self._storage.connector_devices
        return await self._change_active(
            principal, connector_id, lambda: devices.rename(connector_id, given)
        )

    async def set_tool_approval(
        self, principal: Principal, connector_id: ConnectorId, mode: ToolApprovalMode
    ) -> ConnectorDevice:
        """Set whether new tool and SDK versions run on one of the principal's own active PCs
        without asking (Johannes, 3 Nov 18:47; built provisionally, awaiting acceptance). Only its
        owner may, as for its name."""
        devices = self._storage.connector_devices
        return await self._change_active(
            principal, connector_id, lambda: devices.set_tool_approval(connector_id, mode)
        )

    async def set_switched_off_tools(
        self, principal: Principal, connector_id: ConnectorId, tools: Sequence[SwitchedOffTool]
    ) -> ConnectorDevice:
        """Set the tools that never run on one of the principal's own active PCs, any version
        (Johannes, 14 Dec 13:20). Only its owner may, as for its name."""
        checked = checked_switched_off_tools(tools)
        devices = self._storage.connector_devices
        return await self._change_active(
            principal, connector_id, lambda: devices.set_switched_off_tools(connector_id, checked)
        )

    async def _change_active(
        self, principal: Principal, connector_id: ConnectorId, write: Callable[[], Awaitable[bool]]
    ) -> ConnectorDevice:
        """`write` to one of the principal's own PCs while it is active, then its record."""
        connector = await self.owned(principal, connector_id)
        if connector.state is not ConnectorDeviceState.ACTIVE or not await write():
            raise DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "A revoked PC can't be changed.")
        return await self._written(connector_id)

    async def _written(self, connector_id: ConnectorId) -> ConnectorDevice:
        """The PC's record as just written."""
        written = await self._storage.connector_devices.find_by_id(connector_id)
        if written is None:
            raise not_found(ResourceKindName.CONNECTOR, "The connector disappeared.")
        return written

    async def revoke(self, principal: Principal, connector_id: ConnectorId) -> ConnectorDevice:
        """Revoke a connector: by its owner, or by an administrator."""
        connector = await self._storage.connector_devices.find_by_id(connector_id)
        if connector is None or (
            connector.user_id != principal.user_id
            and principal.account_role is not AccountRole.ADMINISTRATOR
        ):
            raise not_found(ResourceKindName.CONNECTOR, "No connector of yours has this ID.")
        CONNECTOR_DEVICE_STATE_MACHINE.apply(connector.state, ConnectorDeviceEvent.REVOKE)
        if not await self._storage.connector_devices.revoke(
            connector_id, revoked_by=principal.user_id, now=self._clock.now()
        ):
            current = await self._storage.connector_devices.find_by_id(connector_id)
            state = current.state if current is not None else ConnectorDeviceState.REVOKED
            raise lost_transition_error(
                CONNECTOR_DEVICE_STATE_MACHINE, state, ConnectorDeviceEvent.REVOKE
            )
        revoked = await self._written(connector_id)
        await self._events.publish(
            ConnectorRevoked(connector_id=connector_id, user_id=connector.user_id)
        )
        return revoked

    async def revoke_all_of(self, user_id: UserId) -> int:
        """Revoke every active connector of the user, as after a password reset: one an
        attacker paired must not keep receiving turns (security review L-2)."""
        revoked = 0
        for connector in await self._storage.connector_devices.list_of_user(user_id):
            if connector.state is ConnectorDeviceState.ACTIVE and await self._revoke_device(
                connector.id, user_id
            ):
                revoked += 1
        return revoked

    async def _revoke_device(self, connector_id: ConnectorId, user_id: UserId) -> bool:
        """Revoke an active device of the user, as the user; False if it is not active now."""
        if not await self._storage.connector_devices.revoke(
            connector_id, revoked_by=user_id, now=self._clock.now()
        ):
            return False
        await self._events.publish(ConnectorRevoked(connector_id=connector_id, user_id=user_id))
        return True

    async def _valid_ticket(self, secret: SecretToken) -> tuple[PairingTicket, User]:
        """The pending ticket and its signed-in account; one answer for every other case, so a
        guess learns nothing."""
        if not secret.has_purpose(TokenPurpose.PAIRING_TICKET):
            raise _ticket_not_valid(
                TicketRefusal.NOT_A_TICKET, None, presented_length=len(secret.value)
            )
        ticket = await self._storage.pairing_tickets.find_by_digest(secret.digest())
        if ticket is None:
            raise _ticket_not_valid(TicketRefusal.UNKNOWN, None, presented_length=len(secret.value))
        state = ticket.observed_state(self._clock.now())
        if state is not PairingTicketState.PENDING:
            raise _ticket_not_valid(TicketRefusal(state.value), ticket)
        user = await self._signed_in_user(ticket)
        if isinstance(user, TicketRefusal):
            raise _ticket_not_valid(user, ticket)
        return ticket, user

    async def _signed_in_user(self, ticket: PairingTicket) -> User | TicketRefusal:
        """The ticket's account while the session that made it still counts: a sign-out, a
        password reset or a disable ends that session for good, and the ticket with it."""
        session = await self._storage.sessions.find_by_id(ticket.session_id)
        if session is None or session.observed_state(self._clock.now()) is not (
            SessionState.ACTIVE
        ):
            return TicketRefusal.SESSION_ENDED
        user = await self._storage.users.find_by_id(ticket.user_id)
        if user is None or user.state is not AccountState.ACTIVE:
            return TicketRefusal.ACCOUNT_INACTIVE
        return user

    async def _approve_with_ticket(
        self, authorization: DeviceAuthorization, ticket: PairingTicket
    ) -> ConnectorDevice:
        """Use the ticket for the new connector (its commit point), then approve."""
        await self._require_room_for_a_connector(ticket.user_id)
        connector_id = ConnectorId.generate()
        if not await self._storage.pairing_tickets.use(
            ticket.id, connector_id=connector_id, now=self._clock.now()
        ):
            raise _ticket_not_valid(TicketRefusal.USED, ticket)
        connector = await self._approve(authorization, ticket.user_id, connector_id)
        # A reset or a disable writes the account, then ends its sessions (and a reset its
        # connectors). Read the ticket's session again now that the device exists: either
        # that revocation finds this device, or this read finds the session ended and the
        # device ends here, as a session started meanwhile does (`SessionService.start`).
        ended = await self._signed_in_user(ticket)
        if isinstance(ended, TicketRefusal):
            await self._revoke_device(connector.id, ticket.user_id)
            raise _ticket_not_valid(ended, ticket, while_pairing=True)
        return connector

    async def _require_room_for_a_connector(self, user_id: UserId) -> None:
        active = await self._storage.connector_devices.count_active_of_user(user_id)
        if active >= self._policy.maximum_connectors_per_user:
            raise DmwError(
                ErrorCode.CONNECTOR_LIMIT_REACHED,
                f"An account has at most {self._policy.maximum_connectors_per_user} active "
                "connectors. Revoke one first.",
                details={"setting": "threads.connector_hub.maximum_connectors_per_user"},
            )

    async def _approve(
        self, authorization: DeviceAuthorization, user_id: UserId, connector_id: ConnectorId
    ) -> ConnectorDevice:
        now = await self._decide(
            authorization, DeviceAuthorizationEvent.APPROVE, user_id, connector_id
        )
        decided = await self._storage.device_authorizations.find_by_id(authorization.id)
        if decided is None:
            raise not_found(ResourceKindName.DEVICE_AUTHORIZATION, "The pairing disappeared.")
        return await self._ensure_device(decided, paired_at=now)

    async def _decide(
        self,
        authorization: DeviceAuthorization,
        event: DeviceAuthorizationEvent,
        decided_by: UserId,
        connector_id: ConnectorId | None,
    ) -> datetime:
        now = self._clock.now()
        target = DEVICE_AUTHORIZATION_STATE_MACHINE.apply(authorization.observed_state(now), event)
        if await self._storage.device_authorizations.decide(
            authorization.id,
            target=target,
            decided_by=decided_by,
            now=now,
            connector_id=connector_id,
        ):
            return now
        current = await self._storage.device_authorizations.find_by_id(authorization.id)
        if current is None:
            raise not_found(ResourceKindName.DEVICE_AUTHORIZATION, "The pairing disappeared.")
        raise lost_transition_error(
            DEVICE_AUTHORIZATION_STATE_MACHINE, current.observed_state(now), event
        )

    async def _ensure_device(
        self, authorization: DeviceAuthorization, *, paired_at: datetime
    ) -> ConnectorDevice:
        """The approved authorization's device, created if it does not exist yet."""
        if authorization.connector_id is None or authorization.decided_by is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "An approved pairing names no connector.")
        existing = await self._storage.connector_devices.find_by_id(authorization.connector_id)
        if existing is not None:
            return existing
        connector = ConnectorDevice(
            id=authorization.connector_id,
            user_id=authorization.decided_by,
            device=authorization.device,
            authorization_id=authorization.id,
            state=ConnectorDeviceState.ACTIVE,
            paired_at=paired_at,
            revoked_at=None,
            revoked_by=None,
        )
        if not await self._storage.connector_devices.insert(connector):
            stored = await self._storage.connector_devices.find_by_id(connector.id)
            if stored is not None:
                return stored
        return connector
