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
"""

from __future__ import annotations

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
    UserCode,
    checked_device_text,
)
from dmw.accounts.domain.credentials import SecretToken, TokenPurpose
from dmw.accounts.domain.identifiers import DeviceAuthorizationId
from dmw.accounts.domain.users import AccountRole
from dmw.accounts.services.shared_lookups import ResourceKindName, lost_transition_error, not_found
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import ConnectorRevoked
from dmw.kernel.ids import ConnectorId

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from dmw.accounts.domain.connectors import DeviceDescription
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock, SignatureVerifier
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import UserId

_USER_CODE_ATTEMPTS: Final = 5


@dataclass(frozen=True, slots=True, kw_only=True)
class ConnectorPolicy:
    """Pairing and authentication settings (from `[threads.connector_hub]`)."""

    server_origin: str
    """The origin connectors sign; empty refuses pairing and connections."""
    authorization_lifetime: timedelta
    poll_interval: timedelta
    maximum_connectors_per_user: int
    challenge_lifetime: timedelta

    def require_server_origin(self) -> str:
        if not self.server_origin:
            raise DmwError(
                ErrorCode.CONFIGURATION_INVALID,
                "Connectors cannot pair or connect until threads.connector_hub.public_origin "
                "is set.",
                details={"setting": "threads.connector_hub.public_origin"},
            )
        return self.server_origin


@dataclass(frozen=True, slots=True, kw_only=True)
class StartedDeviceAuthorization:
    """Shown to the connector once: the device code is its secret for polling."""

    authorization: DeviceAuthorization
    device_code: SecretToken
    user_code: UserCode
    poll_interval: timedelta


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

    async def start(self, device: DeviceDescription) -> StartedDeviceAuthorization:
        self._policy.require_server_origin()
        if not self._signatures.is_valid_public_key(device.public_key.raw):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The public key is not an Ed25519 public key.",
                details={"field": "public_key", "rule": "ed25519"},
            )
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
        active = await self._storage.connector_devices.count_active_of_user(principal.user_id)
        if active >= self._policy.maximum_connectors_per_user:
            raise DmwError(
                ErrorCode.CONNECTOR_LIMIT_REACHED,
                f"An account has at most {self._policy.maximum_connectors_per_user} active "
                "connectors. Revoke one first.",
                details={"setting": "threads.connector_hub.maximum_connectors_per_user"},
            )
        connector_id = ConnectorId.generate()
        now = await self._decide(
            authorization, DeviceAuthorizationEvent.APPROVE, principal, connector_id
        )
        decided = await self._storage.device_authorizations.find_by_id(authorization.id)
        if decided is None:
            raise not_found(ResourceKindName.DEVICE_AUTHORIZATION, "The pairing disappeared.")
        return await self._ensure_device(decided, paired_at=now)

    async def deny(self, principal: Principal, user_code: UserCode) -> DeviceAuthorization:
        authorization = await self.look_up(user_code)
        await self._decide(authorization, DeviceAuthorizationEvent.DENY, principal, None)
        return await self.look_up(user_code)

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
        connector = await self.owned(principal, connector_id)
        given = None if name is None or name.strip() == "" else name.strip()
        if given is not None:
            checked_device_text(given, field_name="name", maximum_length=MAXIMUM_PC_NAME_LENGTH)
        if (
            connector.state is not ConnectorDeviceState.ACTIVE
            or not await self._storage.connector_devices.rename(connector_id, given)
        ):
            raise DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "A revoked PC can't be renamed.")
        renamed = await self._storage.connector_devices.find_by_id(connector_id)
        if renamed is None:
            raise not_found(ResourceKindName.CONNECTOR, "The connector disappeared.")
        return renamed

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
        revoked = await self._storage.connector_devices.find_by_id(connector_id)
        if revoked is None:
            raise not_found(ResourceKindName.CONNECTOR, "The connector disappeared.")
        await self._events.publish(
            ConnectorRevoked(connector_id=connector_id, user_id=connector.user_id)
        )
        return revoked

    async def revoke_all_of(self, user_id: UserId) -> int:
        """Revoke every active connector of the user, as after a password reset: one an
        attacker paired must not keep receiving turns (security review L-2)."""
        revoked = 0
        for connector in await self._storage.connector_devices.list_of_user(user_id):
            if connector.state is not ConnectorDeviceState.ACTIVE:
                continue
            if await self._storage.connector_devices.revoke(
                connector.id, revoked_by=user_id, now=self._clock.now()
            ):
                await self._events.publish(
                    ConnectorRevoked(connector_id=connector.id, user_id=user_id)
                )
                revoked += 1
        return revoked

    async def _decide(
        self,
        authorization: DeviceAuthorization,
        event: DeviceAuthorizationEvent,
        principal: Principal,
        connector_id: ConnectorId | None,
    ) -> datetime:
        now = self._clock.now()
        target = DEVICE_AUTHORIZATION_STATE_MACHINE.apply(authorization.observed_state(now), event)
        if await self._storage.device_authorizations.decide(
            authorization.id,
            target=target,
            decided_by=principal.user_id,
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
