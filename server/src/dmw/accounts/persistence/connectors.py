"""Device authorizations, pairing tickets and connector devices. Codes and tickets are
stored as SHA-256 digests; devices hold their public key only."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.connectors import (
    ConnectorDevice,
    ConnectorDeviceState,
    DeviceAuthorization,
    DeviceAuthorizationState,
    DeviceDescription,
    DevicePublicKey,
    PairingTicket,
    PairingTicketState,
    SwitchedOffTool,
    ToolApprovalMode,
)
from dmw.accounts.domain.identifiers import DeviceAuthorizationId, PairingTicketId, SessionId
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, ItemId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.accounts.domain.credentials import TokenDigest
    from dmw.kernel.persistence.documents import Document, DocumentCollection

DEVICE_AUTHORIZATIONS_COLLECTION_NAME: Final = "accounts_device_authorizations"
PAIRING_TICKETS_COLLECTION_NAME: Final = "accounts_pairing_tickets"
CONNECTOR_DEVICES_COLLECTION_NAME: Final = "accounts_connector_devices"
_HOUSEKEEPING_DELAY_SECONDS: Final = 86_400
_PENDING_TICKET_ATTEMPTS: Final = 5

DEVICE_AUTHORIZATION_INDEXES: Final = (
    IndexDefinition(
        name="device_code_digest_unique",
        keys=(("device_code_digest", SortDirection.ASCENDING),),
        unique=True,
    ),
    IndexDefinition(
        name="user_code_digest_unique",
        keys=(("user_code_digest", SortDirection.ASCENDING),),
        unique=True,
    ),
    IndexDefinition(
        # Housekeeping only, a day after expiry; expiry is decided by `observed_state`.
        name="expires_at_ttl",
        keys=(("expires_at", SortDirection.ASCENDING),),
        expire_after_seconds=_HOUSEKEEPING_DELAY_SECONDS,
    ),
)
PAIRING_TICKET_INDEXES: Final = (
    IndexDefinition(
        name="ticket_digest_unique",
        keys=(("ticket_digest", SortDirection.ASCENDING),),
        unique=True,
    ),
    IndexDefinition(
        # At most one stored-pending ticket per account: only the newest counts (F122).
        name="pending_user_unique",
        keys=(("user_id", SortDirection.ASCENDING),),
        unique=True,
        partial_filter={"stored_state": PairingTicketState.PENDING.value},
    ),
    IndexDefinition(
        # Housekeeping only, a day after expiry; expiry is decided by `observed_state`.
        name="expires_at_ttl",
        keys=(("expires_at", SortDirection.ASCENDING),),
        expire_after_seconds=_HOUSEKEEPING_DELAY_SECONDS,
    ),
)
CONNECTOR_DEVICE_INDEXES: Final = (
    IndexDefinition(
        name="user_state",
        keys=(("user_id", SortDirection.ASCENDING), ("state", SortDirection.ASCENDING)),
    ),
)


class _DeviceFields(StoredDocument):
    public_key: str
    label: str
    platform_os: str
    platform_arch: str
    connector_version: str


def _device_fields(device: DeviceDescription) -> dict[str, str]:
    return {
        "public_key": device.public_key.text,
        "label": device.label,
        "platform_os": device.platform_os,
        "platform_arch": device.platform_arch,
        "connector_version": device.connector_version,
    }


def _device_of(stored: _DeviceFields) -> DeviceDescription:
    return DeviceDescription(
        public_key=DevicePublicKey.parse(stored.public_key),
        label=stored.label,
        platform_os=stored.platform_os,
        platform_arch=stored.platform_arch,
        connector_version=stored.connector_version,
    )


class _DeviceAuthorizationDocument(_DeviceFields):
    id: uuid.UUID = Field(alias="_id")
    device_code_digest: str
    user_code_digest: str
    stored_state: DeviceAuthorizationState
    created_at: datetime
    expires_at: datetime
    last_polled_at: datetime | None
    decided_by: uuid.UUID | None
    decided_at: datetime | None
    connector_id: uuid.UUID | None


def _authorization_from(document: Document) -> DeviceAuthorization:
    stored = _DeviceAuthorizationDocument.from_document(document)
    return DeviceAuthorization(
        id=DeviceAuthorizationId(stored.id),
        device=_device_of(stored),
        stored_state=stored.stored_state,
        created_at=stored.created_at,
        expires_at=stored.expires_at,
        last_polled_at=stored.last_polled_at,
        decided_by=UserId(stored.decided_by) if stored.decided_by is not None else None,
        decided_at=stored.decided_at,
        connector_id=ConnectorId(stored.connector_id) if stored.connector_id is not None else None,
    )


class DeviceAuthorizationRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(
        self,
        authorization: DeviceAuthorization,
        *,
        device_code_digest: TokenDigest,
        user_code_digest: TokenDigest,
    ) -> bool:
        """True if written; false if the user code is taken, and the caller draws another."""
        document = _DeviceAuthorizationDocument(
            id=authorization.id.value,
            device_code_digest=device_code_digest.hexadecimal,
            user_code_digest=user_code_digest.hexadecimal,
            stored_state=authorization.stored_state,
            created_at=authorization.created_at,
            expires_at=authorization.expires_at,
            last_polled_at=None,
            decided_by=None,
            decided_at=None,
            connector_id=None,
            **_device_fields(authorization.device),
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def find_by_device_code(self, digest: TokenDigest) -> DeviceAuthorization | None:
        document = await self._collection.find_one({"device_code_digest": digest.hexadecimal})
        return _authorization_from(document) if document is not None else None

    async def find_by_user_code(self, digest: TokenDigest) -> DeviceAuthorization | None:
        document = await self._collection.find_one({"user_code_digest": digest.hexadecimal})
        return _authorization_from(document) if document is not None else None

    async def find_by_id(
        self, authorization_id: DeviceAuthorizationId
    ) -> DeviceAuthorization | None:
        document = await self._collection.find_one({"_id": authorization_id.value})
        return _authorization_from(document) if document is not None else None

    async def record_poll(self, authorization_id: DeviceAuthorizationId, now: datetime) -> None:
        await self._collection.update_one(
            {"_id": authorization_id.value}, {"$set": {"last_polled_at": now}}
        )

    async def decide(
        self,
        authorization_id: DeviceAuthorizationId,
        *,
        target: DeviceAuthorizationState,
        decided_by: UserId,
        now: datetime,
        connector_id: ConnectorId | None,
    ) -> bool:
        """Store an approval or denial, conditional on the authorization being pending and
        unexpired. Of concurrent decisions, at most one succeeds."""
        return await self._collection.update_one(
            {
                "_id": authorization_id.value,
                "stored_state": DeviceAuthorizationState.PENDING.value,
                "expires_at": {"$gt": now},
            },
            {
                "$set": {
                    "stored_state": target.value,
                    "decided_by": decided_by.value,
                    "decided_at": now,
                    "connector_id": connector_id.value if connector_id is not None else None,
                }
            },
        )


class _PairingTicketDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    ticket_digest: str
    user_id: uuid.UUID
    stored_state: PairingTicketState
    issued_at: datetime
    expires_at: datetime
    finished_at: datetime | None
    session_id: uuid.UUID
    connector_id: uuid.UUID | None


def _ticket_from(document: Document) -> PairingTicket:
    stored = _PairingTicketDocument.from_document(document)
    return PairingTicket(
        id=PairingTicketId(stored.id),
        user_id=UserId(stored.user_id),
        stored_state=stored.stored_state,
        issued_at=stored.issued_at,
        expires_at=stored.expires_at,
        finished_at=stored.finished_at,
        session_id=SessionId(stored.session_id),
        connector_id=ConnectorId(stored.connector_id) if stored.connector_id is not None else None,
    )


class PairingTicketRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def replace_pending(
        self, ticket: PairingTicket, ticket_digest: TokenDigest, *, now: datetime
    ) -> None:
        """Store the account's new pending ticket and end its older ones. The unique index on
        pending tickets keeps it at one, also when two are made at once: the later insert
        ends the earlier one and tries again."""
        document = _PairingTicketDocument(
            id=ticket.id.value,
            ticket_digest=ticket_digest.hexadecimal,
            user_id=ticket.user_id.value,
            stored_state=ticket.stored_state,
            issued_at=ticket.issued_at,
            expires_at=ticket.expires_at,
            finished_at=ticket.finished_at,
            session_id=ticket.session_id.value,
            connector_id=None,
        ).to_document()
        for _ in range(_PENDING_TICKET_ATTEMPTS):
            await self._collection.update_many(
                {"user_id": ticket.user_id.value, "stored_state": PairingTicketState.PENDING.value},
                {"$set": {"stored_state": PairingTicketState.SUPERSEDED.value, "finished_at": now}},
            )
            if await self._collection.insert_one(document) is InsertOutcome.INSERTED:
                return
        raise DmwError(ErrorCode.INTERNAL_ERROR, "No pairing ticket could be made; try again.")

    async def find_by_digest(self, ticket_digest: TokenDigest) -> PairingTicket | None:
        document = await self._collection.find_one({"ticket_digest": ticket_digest.hexadecimal})
        return _ticket_from(document) if document is not None else None

    async def find_by_id(self, ticket_id: PairingTicketId) -> PairingTicket | None:
        document = await self._collection.find_one({"_id": ticket_id.value})
        return _ticket_from(document) if document is not None else None

    async def use(
        self, ticket_id: PairingTicketId, *, connector_id: ConnectorId, now: datetime
    ) -> bool:
        """Mark the ticket used for the connector it pairs, conditional on it being pending
        and unexpired. Of concurrent uses, at most one succeeds."""
        return await self._collection.update_one(
            {
                "_id": ticket_id.value,
                "stored_state": PairingTicketState.PENDING.value,
                "expires_at": {"$gt": now},
            },
            {
                "$set": {
                    "stored_state": PairingTicketState.USED.value,
                    "finished_at": now,
                    "connector_id": connector_id.value,
                }
            },
        )


class _SwitchedOffToolDocument(StoredDocument):
    item_id: uuid.UUID
    name: str


class _ConnectorDeviceDocument(_DeviceFields):
    id: uuid.UUID = Field(alias="_id")
    user_id: uuid.UUID
    authorization_id: uuid.UUID
    state: ConnectorDeviceState
    paired_at: datetime
    revoked_at: datetime | None
    revoked_by: uuid.UUID | None
    given_name: str | None = None
    tool_approval: ToolApprovalMode = ToolApprovalMode.AUTOMATIC
    """Absent in devices stored before the setting: the default, Automatic."""
    switched_off_tools: list[_SwitchedOffToolDocument] = Field(default_factory=list)
    """Absent in devices stored before the setting: nothing switched off (Johannes, 14 Dec
    13:35: "ok")."""


def _switched_off_documents(
    tools: Sequence[SwitchedOffTool],
) -> list[_SwitchedOffToolDocument]:
    return [_SwitchedOffToolDocument(item_id=tool.item_id.value, name=tool.name) for tool in tools]


def _connector_from(document: Document) -> ConnectorDevice:
    stored = _ConnectorDeviceDocument.from_document(document)
    return ConnectorDevice(
        id=ConnectorId(stored.id),
        user_id=UserId(stored.user_id),
        device=_device_of(stored),
        authorization_id=DeviceAuthorizationId(stored.authorization_id),
        state=stored.state,
        paired_at=stored.paired_at,
        revoked_at=stored.revoked_at,
        revoked_by=UserId(stored.revoked_by) if stored.revoked_by is not None else None,
        given_name=stored.given_name,
        tool_approval=stored.tool_approval,
        switched_off_tools=tuple(
            SwitchedOffTool(item_id=ItemId(tool.item_id), name=tool.name)
            for tool in stored.switched_off_tools
        ),
    )


class ConnectorDeviceRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, connector: ConnectorDevice) -> bool:
        """True if written; false if a device with this ID exists already."""
        document = _ConnectorDeviceDocument(
            id=connector.id.value,
            user_id=connector.user_id.value,
            authorization_id=connector.authorization_id.value,
            state=connector.state,
            paired_at=connector.paired_at,
            revoked_at=connector.revoked_at,
            revoked_by=connector.revoked_by.value if connector.revoked_by is not None else None,
            given_name=connector.given_name,
            tool_approval=connector.tool_approval,
            switched_off_tools=_switched_off_documents(connector.switched_off_tools),
            **_device_fields(connector.device),
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def find_by_id(self, connector_id: ConnectorId) -> ConnectorDevice | None:
        document = await self._collection.find_one({"_id": connector_id.value})
        return _connector_from(document) if document is not None else None

    async def list_of_user(self, user_id: UserId) -> list[ConnectorDevice]:
        """The user's devices, newest pairing first."""
        documents = await self._collection.find_many(
            {"user_id": user_id.value}, sort=(("paired_at", SortDirection.DESCENDING),), limit=None
        )
        return [_connector_from(document) for document in documents]

    async def count_active_of_user(self, user_id: UserId) -> int:
        return await self._collection.count(
            {"user_id": user_id.value, "state": ConnectorDeviceState.ACTIVE.value}
        )

    async def rename(self, connector_id: ConnectorId, given_name: str | None) -> bool:
        """Set or clear the name its owner gave an active device; False if it is not active now."""
        return await self._collection.update_one(
            {"_id": connector_id.value, "state": ConnectorDeviceState.ACTIVE.value},
            {"$set": {"given_name": given_name}},
        )

    async def set_tool_approval(self, connector_id: ConnectorId, mode: ToolApprovalMode) -> bool:
        """Set an active device's tool approval setting; False if it is not active now."""
        return await self._collection.update_one(
            {"_id": connector_id.value, "state": ConnectorDeviceState.ACTIVE.value},
            {"$set": {"tool_approval": mode.value}},
        )

    async def set_switched_off_tools(
        self, connector_id: ConnectorId, tools: Sequence[SwitchedOffTool]
    ) -> bool:
        """Set the tools switched off on an active device; False if it is not active now."""
        documents = _switched_off_documents(tools)
        return await self._collection.update_one(
            {"_id": connector_id.value, "state": ConnectorDeviceState.ACTIVE.value},
            {"$set": {"switched_off_tools": [document.to_document() for document in documents]}},
        )

    async def revoke(self, connector_id: ConnectorId, *, revoked_by: UserId, now: datetime) -> bool:
        """Revoke an active device; False if it is not active now."""
        return await self._collection.update_one(
            {"_id": connector_id.value, "state": ConnectorDeviceState.ACTIVE.value},
            {
                "$set": {
                    "state": ConnectorDeviceState.REVOKED.value,
                    "revoked_at": now,
                    "revoked_by": revoked_by.value,
                }
            },
        )
