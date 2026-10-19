"""Threads (module C). Spec: docs/components/threads.md.

Owns Threads, their ordered entry log, turns, agent sessions, hosts, forks, usage and the
search index. Starts a Thread from a Workflow version, appends messages, decides when the
agent acts, hands each turn to the host's connector exactly once, records results, forks,
hands off and searches. Holds the connector hub (connector-protocol.md) and the browser
live hub (T-15).

May import project content (B), knowledge data (D) and the kernel. Other modules and the
API use only what this package exports; module A reaches it through the ports in
`ports.py`, filled in by the composition root.
"""

from dmw.threads.connector_hub.protocol.capabilities import CapabilityReport
from dmw.threads.connector_hub.protocol.schema_export import write_connector_protocol_schemas
from dmw.threads.connector_hub.protocol.turns import (
    AgentRoute,
    ApiKeyRoute,
    TurnKind,
    TurnTools,
)
from dmw.threads.connector_hub.protocol.values import WEBSOCKET_SUBPROTOCOL
from dmw.threads.connector_hub.transport import (
    BinaryFrame,
    CloseCode,
    ConnectorSocket,
    ReceivedFrame,
    SocketClosed,
    TextFrame,
)
from dmw.threads.domain.entries import (
    AgentMention,
    EntryMention,
    Mention,
    ThreadEntry,
    UserMention,
    WorkflowEventKind,
)
from dmw.threads.domain.lifecycles import (
    HostOfferState,
    StepProgressState,
    ThreadState,
    TurnState,
)
from dmw.threads.domain.settings import AnsweringPolicy, ThreadBindings, ThreadSettings
from dmw.threads.domain.turn_entries import AnnotationSet, ChangeSetResult, StructuredOutput
from dmw.threads.live.hub import BrowserSocket, LiveConnection
from dmw.threads.live.messages import (
    BrowserToServerMessage,
    LiveErrorMessage,
    ServerToBrowserMessage,
    Subscribe,
    Unsubscribe,
)
from dmw.threads.live.schema_export import write_thread_live_schemas
from dmw.threads.module import ThreadsModule, build_threads_module
from dmw.threads.persistence.hosting import StoredHostOffer
from dmw.threads.persistence.threads import ThreadRecord
from dmw.threads.persistence.turns import TurnRecord
from dmw.threads.ports import (
    AuthenticatedConnectorIdentity,
    ConnectorIdentity,
    IssuedSessionToken,
    ParticipantDirectory,
    SessionTokens,
)
from dmw.threads.preparation.catalogue import DMW_TOOLS, ThreadsStepCatalogue
from dmw.threads.service.presence import ConnectorPresence, OnlineConnector
from dmw.threads.service.reads import (
    ConnectorStatus,
    SearchHit,
    ThreadOverview,
    TurnProvenance,
)
from dmw.threads.service.runner import LoadedThread
from dmw.threads.service.tool_support import ActiveTurn, AnnotationDraft, ToolCallRecord

__all__ = [
    "DMW_TOOLS",
    "WEBSOCKET_SUBPROTOCOL",
    "ActiveTurn",
    "AgentMention",
    "AgentRoute",
    "AnnotationDraft",
    "AnnotationSet",
    "AnsweringPolicy",
    "ApiKeyRoute",
    "AuthenticatedConnectorIdentity",
    "BinaryFrame",
    "BrowserSocket",
    "BrowserToServerMessage",
    "CapabilityReport",
    "ChangeSetResult",
    "CloseCode",
    "ConnectorIdentity",
    "ConnectorPresence",
    "ConnectorSocket",
    "ConnectorStatus",
    "EntryMention",
    "HostOfferState",
    "IssuedSessionToken",
    "LiveConnection",
    "LiveErrorMessage",
    "LoadedThread",
    "Mention",
    "OnlineConnector",
    "ParticipantDirectory",
    "ReceivedFrame",
    "SearchHit",
    "ServerToBrowserMessage",
    "SessionTokens",
    "SocketClosed",
    "StepProgressState",
    "StoredHostOffer",
    "StructuredOutput",
    "Subscribe",
    "TextFrame",
    "ThreadBindings",
    "ThreadEntry",
    "ThreadOverview",
    "ThreadRecord",
    "ThreadSettings",
    "ThreadState",
    "ThreadsModule",
    "ThreadsStepCatalogue",
    "ToolCallRecord",
    "TurnKind",
    "TurnProvenance",
    "TurnRecord",
    "TurnState",
    "TurnTools",
    "Unsubscribe",
    "UserMention",
    "WorkflowEventKind",
    "build_threads_module",
    "write_connector_protocol_schemas",
    "write_thread_live_schemas",
]
