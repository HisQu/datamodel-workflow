"""Records of hosting: agent sessions (T-5), host offers (T-9) and the latest capability
report of each connector (connector.md CN-4)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.domain.lifecycles import (
    AGENT_SESSION_STATE_MACHINE,
    HOST_OFFER_STATE_MACHINE,
    OPEN_HOST_OFFER_STATES,
    AgentSessionEvent,
    AgentSessionState,
    HostOfferEvent,
    HostOfferState,
)
from dmw.threads.domain.settings import ThreadSettings
from dmw.threads.protocol.capabilities import CapabilityReport
from dmw.threads.protocol.turns import AgentSetupKind

if TYPE_CHECKING:
    from dmw.kernel.ids import AgentSessionKey, ConnectorId, HostOfferId, ThreadId, UserId
    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

SESSIONS_COLLECTION_NAME: Final = "threads_agent_sessions"
OFFERS_COLLECTION_NAME: Final = "threads_host_offers"
REPORTS_COLLECTION_NAME: Final = "threads_connector_reports"


class StoredAgentSession(StoredDocument):
    """The server's view of one agent session on a connector: a cache, never the truth."""

    session_key: uuid.UUID = Field(alias="_id")
    thread_id: uuid.UUID
    project_id: uuid.UUID
    connector_id: uuid.UUID
    route: dict[str, JsonValue]
    permission_profile: str
    skill_servers: tuple[str, ...]
    agent_setup: AgentSetupKind = AgentSetupKind.EXTEND
    """The setup the session opened with (agent-profiles.md AP-6); a turn needing another
    one gets a new session."""
    isolated: bool
    state: AgentSessionState
    opened_at: datetime
    token_expires_at: datetime
    closed_at: datetime | None
    close_reason: str | None
    close_delivered: bool
    """The connector acknowledged `agent_session.close`, or never had the session."""


@final
class AgentSessionRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            SESSIONS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="thread_state",
                    keys=(
                        ("thread_id", SortDirection.ASCENDING),
                        ("state", SortDirection.ASCENDING),
                    ),
                ),
                IndexDefinition(
                    name="connector_state",
                    keys=(
                        ("connector_id", SortDirection.ASCENDING),
                        ("state", SortDirection.ASCENDING),
                    ),
                ),
            ]
        )

    async def insert(self, session: StoredAgentSession) -> None:
        await self._collection.insert_one(session.to_document())

    async def find(self, key: AgentSessionKey) -> StoredAgentSession | None:
        found = await self._collection.find_one({"_id": key.value})
        return StoredAgentSession.from_document(found) if found is not None else None

    async def active_of_thread(self, thread_id: ThreadId) -> list[StoredAgentSession]:
        found = await self._collection.find_many(
            {"thread_id": thread_id.value, "state": AgentSessionState.ACTIVE.value},
            sort=[("opened_at", SortDirection.DESCENDING)],
            limit=None,
        )
        return [StoredAgentSession.from_document(document) for document in found]

    async def active_of_connector(self, connector_id: ConnectorId) -> list[StoredAgentSession]:
        found = await self._collection.find_many(
            {"connector_id": connector_id.value, "state": AgentSessionState.ACTIVE.value},
            sort=[("opened_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [StoredAgentSession.from_document(document) for document in found]

    async def close(
        self, key: AgentSessionKey, *, reason: str, now: datetime, delivered: bool
    ) -> bool:
        """Close an active session; False if it was closed already."""
        AGENT_SESSION_STATE_MACHINE.apply(AgentSessionState.ACTIVE, AgentSessionEvent.CLOSE)
        return await self._collection.update_one(
            {"_id": key.value, "state": AgentSessionState.ACTIVE.value},
            {
                "$set": {
                    "state": AgentSessionState.CLOSED.value,
                    "closed_at": now,
                    "close_reason": reason,
                    "close_delivered": delivered,
                }
            },
        )

    async def extend_token(self, key: AgentSessionKey, expires_at: datetime) -> None:
        """A re-sent `turn.start` carried a new token for the same session."""
        await self._collection.update_one(
            {"_id": key.value}, {"$set": {"token_expires_at": expires_at}}
        )

    async def undelivered_closes(self, connector_id: ConnectorId) -> list[StoredAgentSession]:
        found = await self._collection.find_many(
            {
                "connector_id": connector_id.value,
                "state": AgentSessionState.CLOSED.value,
                "close_delivered": False,
            },
            sort=[("closed_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [StoredAgentSession.from_document(document) for document in found]

    async def mark_close_delivered(self, key: AgentSessionKey) -> None:
        await self._collection.update_one({"_id": key.value}, {"$set": {"close_delivered": True}})


class StoredHostOffer(StoredDocument):
    offer_id: uuid.UUID = Field(alias="_id")
    thread_id: uuid.UUID
    from_user: uuid.UUID
    to_user: uuid.UUID
    stored_state: HostOfferState
    created_at: datetime
    expires_at: datetime
    decided_at: datetime | None
    connector_id: uuid.UUID | None
    settings: ThreadSettings | None = None
    """A request's settings to run with once approved: the asker's route and profile (F55)."""

    def observed_state(self, now: datetime) -> HostOfferState:
        if self.stored_state in OPEN_HOST_OFFER_STATES and now >= self.expires_at:
            return HOST_OFFER_STATE_MACHINE.apply(self.stored_state, HostOfferEvent.EXPIRE)
        return self.stored_state


@final
class HostOfferRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            OFFERS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(name="thread", keys=(("thread_id", SortDirection.ASCENDING),)),
                IndexDefinition(
                    name="recipient_pending",
                    keys=(
                        ("to_user", SortDirection.ASCENDING),
                        ("stored_state", SortDirection.ASCENDING),
                        ("expires_at", SortDirection.ASCENDING),
                    ),
                ),
                IndexDefinition(
                    name="host_requested",
                    keys=(
                        ("from_user", SortDirection.ASCENDING),
                        ("stored_state", SortDirection.ASCENDING),
                        ("expires_at", SortDirection.ASCENDING),
                    ),
                ),
            ]
        )

    async def insert(self, offer: StoredHostOffer) -> None:
        await self._collection.insert_one(offer.to_document())

    async def find(self, offer_id: HostOfferId) -> StoredHostOffer | None:
        found = await self._collection.find_one({"_id": offer_id.value})
        return StoredHostOffer.from_document(found) if found is not None else None

    async def decide(
        self,
        offer_id: HostOfferId,
        *,
        source: HostOfferState,
        target: HostOfferState,
        now: datetime,
        connector_id: ConnectorId | None,
    ) -> bool:
        """Decide an open, unexpired offer or request still in `source`; False if it was
        decided or expired first."""
        return await self._collection.update_one(
            {
                "_id": offer_id.value,
                "stored_state": source.value,
                "expires_at": {"$gt": now},
            },
            {
                "$set": {
                    "stored_state": target.value,
                    "decided_at": now,
                    "connector_id": connector_id.value if connector_id is not None else None,
                }
            },
        )

    async def pending_to(self, to_user: UserId, now: datetime) -> list[StoredHostOffer]:
        """Offers made to `to_user` that can still be accepted, oldest first."""
        found = await self._collection.find_many(
            {
                "to_user": to_user.value,
                "stored_state": HostOfferState.PENDING.value,
                "expires_at": {"$gt": now},
            },
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [StoredHostOffer.from_document(document) for document in found]

    async def reopen(
        self, offer_id: HostOfferId, *, decided: HostOfferState, source: HostOfferState
    ) -> bool:
        """Undo a decision whose hand-off could not be written, so it can be decided again."""
        return await self._collection.update_one(
            {"_id": offer_id.value, "stored_state": decided.value},
            {"$set": {"stored_state": source.value, "decided_at": None}},
        )

    async def requested_from(self, host: UserId, now: datetime) -> list[StoredHostOffer]:
        """Requests for `host`'s role that they can still approve, oldest first."""
        found = await self._collection.find_many(
            {
                "from_user": host.value,
                "stored_state": HostOfferState.REQUESTED.value,
                "expires_at": {"$gt": now},
            },
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [StoredHostOffer.from_document(document) for document in found]

    async def open_of_thread(self, thread_id: ThreadId, now: datetime) -> list[StoredHostOffer]:
        """The Thread's open, unexpired offers and requests, oldest first."""
        found = await self._collection.find_many(
            {
                "thread_id": thread_id.value,
                "stored_state": {"$in": [state.value for state in OPEN_HOST_OFFER_STATES]},
                "expires_at": {"$gt": now},
            },
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [StoredHostOffer.from_document(document) for document in found]


class StoredConnectorReport(StoredDocument):
    connector_id: uuid.UUID = Field(alias="_id")
    user_id: uuid.UUID
    report: dict[str, JsonValue]
    received_at: datetime
    last_seen_at: datetime
    """When the connector last sent a message, as of its last report or disconnect (Q-57)."""

    def capability_report(self) -> CapabilityReport:
        return CapabilityReport.model_validate(self.report)


@final
class ConnectorReportRepository:
    """The latest capability report per connector: the latest report wins."""

    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            REPORTS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(name="user", keys=(("user_id", SortDirection.ASCENDING),)),
            ]
        )

    async def store(
        self,
        connector_id: ConnectorId,
        user_id: UserId,
        report: CapabilityReport,
        now: datetime,
    ) -> None:
        stored = StoredConnectorReport(
            connector_id=connector_id.value,
            user_id=user_id.value,
            report=report.model_dump(mode="json"),
            received_at=now,
            last_seen_at=now,
        )
        if await self._collection.insert_one(stored.to_document()) is InsertOutcome.DUPLICATE_KEY:
            await self._collection.update_one(
                {"_id": connector_id.value},
                {
                    "$set": {"report": stored.report, "received_at": now},
                    "$max": {"last_seen_at": now},
                },
            )

    async def mark_seen(self, connector_id: ConnectorId, at: datetime) -> None:
        """Keep when the connector was last heard from, for when it is offline; a
        connector that never reported has no record and stays unseen."""
        await self._collection.update_one(
            {"_id": connector_id.value}, {"$max": {"last_seen_at": at}}
        )

    async def find(self, connector_id: ConnectorId) -> StoredConnectorReport | None:
        found = await self._collection.find_one({"_id": connector_id.value})
        return StoredConnectorReport.from_document(found) if found is not None else None
