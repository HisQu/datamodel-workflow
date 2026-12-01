"""What the Thread services share, wired once by the module."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Protocol, Self

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable
    from contextlib import AbstractAsyncContextManager
    from datetime import datetime

    from dmw.content import ContentModule
    from dmw.kernel.config import ThreadsSettings
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ConnectorId, ProjectId, ThreadId, TurnId
    from dmw.threads.connector_hub.pc_requests import PcRequestUnanswered
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import RemovedProjects, RunPermissions
    from dmw.threads.protocol.draft_messages import DraftText, DraftUnavailable
    from dmw.threads.protocol.server_messages import AgentSessionCloseReason
    from dmw.threads.screening import SecretScreening
    from dmw.threads.services.thread_log.log import ThreadLog
    from dmw.threads.services.turns.outlines import OutlineReader
    from dmw.threads.services.turns.presence import ConnectorPresence
    from dmw.threads.services.turns.runner import Runner
    from dmw.threads.services.turns.turn_results import TurnResults
    from dmw.threads.services.turns.wakes import RunnerWakes


class HubControl(Protocol):
    """What the services ask of the connector hub."""

    async def dispatch_thread(self, thread_id: ThreadId) -> None: ...

    async def accept_turn(self, turn: TurnRecord) -> TurnRecord | None:
        """Move a `dispatched` turn to `running`, as `turn.accepted` does; `None` if its
        record did not move it."""
        ...

    async def send_cancel(self, connector_id: ConnectorId, turn_id: TurnId) -> None:
        """Send `turn.cancel` to the connector a turn was sent to."""
        ...

    async def read_draft(
        self, connector_id: ConnectorId, turn_id: str
    ) -> DraftText | DraftUnavailable | PcRequestUnanswered:
        """The draft file of a turn running on that connector (threads.md T-3b)."""
        ...

    def keeps_run_boxes(self, connector_id: ConnectorId) -> bool:
        """Whether that connector is connected and fetches a turn's skills into its Run's box
        (threads.md T-3c)."""
        ...

    def lane(self, turn_id: TurnId) -> AbstractAsyncContextManager[None]:
        """The turn's delivery lane: hold it from a record write through its frame."""
        ...

    async def close_thread_sessions(
        self,
        thread_id: ThreadId,
        reason: AgentSessionCloseReason,
        *,
        on: ConnectorId | None = None,
    ) -> None:
        """Close the Thread's agent sessions on its connectors, or on `on` alone, and revoke
        their tokens."""
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadsPolicy:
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
    wakes: RunnerWakes
    """Wake it after an append; never await the runner's advance from a request (F162)."""
    results: TurnResults
    outlines: OutlineReader
    content: ContentModule
    screening: SecretScreening
    presence: ConnectorPresence
    policy: ThreadsPolicy
    events: EventBus
    now: Callable[[], datetime]
    hub: HubControl | None = None
    """Connected after the hub is built."""
    removed_projects: RemovedProjects | None = None
    """Module A's deleted projects (F121); without it, no project counts as deleted."""
    run_permissions: RunPermissions | None = None
    """Module A's decision on what a Run's Workflow needs; without it, a Run that needs anything
    is refused (`RunAdmission`)."""

    async def project_removed(self, project_id: ProjectId) -> bool:
        """Whether work nobody asked for, such as a batch's next round, skips the project."""
        return self.removed_projects is not None and await self.removed_projects.is_removed(
            project_id
        )

    def require_hub(self) -> HubControl:
        if self.hub is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "The connector hub is not connected yet.")
        return self.hub
