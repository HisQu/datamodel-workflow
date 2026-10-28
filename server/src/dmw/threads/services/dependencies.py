"""What the Thread services share, wired once by the module."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Protocol, Self

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.settings import AnsweringPolicy

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.content import ContentModule
    from dmw.kernel.config import ThreadsSettings
    from dmw.kernel.ids import ThreadId
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.protocol.server_messages import AgentSessionCloseReason
    from dmw.threads.screening import SecretScreening
    from dmw.threads.services.thread_log.log import ThreadLog
    from dmw.threads.services.turns.outlines import OutlineReader
    from dmw.threads.services.turns.presence import ConnectorPresence
    from dmw.threads.services.turns.runner import Runner
    from dmw.threads.services.turns.turn_results import TurnResults


class HubControl(Protocol):
    """What the services ask of the connector hub."""

    async def dispatch_thread(self, thread_id: ThreadId) -> None: ...

    async def accept_turn(self, turn: TurnRecord) -> TurnRecord | None:
        """Move a `dispatched` turn to `running`, as `turn.accepted` does; `None` if
        another task moved it first."""
        ...

    async def cancel_turn(self, turn: TurnRecord) -> None: ...

    async def close_thread_sessions(
        self, thread_id: ThreadId, reason: AgentSessionCloseReason
    ) -> None:
        """Close the Thread's agent sessions on its connectors and revoke their tokens."""
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadsPolicy:
    agent_mention: str
    default_answering_policy: AnsweringPolicy
    default_history_preamble: str
    maximum_message_characters: int
    maximum_entries_per_page: int
    host_offer_lifetime: timedelta
    host_request_lifetime: timedelta
    default_reply_tools: tuple[str, ...]
    """The DMW tools a new Thread's reply turns may call (memory.md MEM-3)."""

    @classmethod
    def of(cls, settings: ThreadsSettings, *, default_reply_tools: tuple[str, ...]) -> Self:
        """The `[threads]` settings as the services read them."""
        return cls(
            agent_mention=settings.agent_mention,
            default_answering_policy=AnsweringPolicy(settings.default_answering_policy),
            default_history_preamble=settings.default_history_preamble,
            maximum_message_characters=settings.maximum_message_characters,
            maximum_entries_per_page=settings.maximum_entries_per_page,
            host_offer_lifetime=timedelta(hours=settings.host_offer_lifetime_hours),
            host_request_lifetime=timedelta(minutes=settings.host_request_lifetime_minutes),
            default_reply_tools=default_reply_tools,
        )


@dataclass(slots=True, kw_only=True)
class ServiceContext:
    storage: ThreadsStorage
    log: ThreadLog
    runner: Runner
    results: TurnResults
    outlines: OutlineReader
    content: ContentModule
    screening: SecretScreening
    presence: ConnectorPresence
    policy: ThreadsPolicy
    now: Callable[[], datetime]
    hub: HubControl | None = None
    """Connected after the hub is built."""

    def require_hub(self) -> HubControl:
        if self.hub is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "The connector hub is not connected yet.")
        return self.hub
