"""The in-process event bus: modules tell each other what happened without importing each
other (architecture §4.1, the kernel's "events").

A publisher awaits every handler in subscription order. A failing handler is logged and
does not stop the others or the publisher: the publisher's own write has already
happened, and each subscriber is responsible for its own reaction (for example, module C
re-reads the log at startup). Events are facts in the past tense, immutable dataclasses.

The MVP runs one server process, so the bus is in memory. Several processes later need a
shared transport (MongoDB change streams) behind the same interface (threads.md T-15).

Events that cross modules live here, so that publisher and subscriber share the type
without importing each other. Events a module publishes only to itself live in it.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from dmw.kernel.ids import ChangeSetId, ConnectorId, ProjectId, UserId

_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """Base of every event."""


@dataclass(frozen=True, slots=True)
class ConnectorRevoked(DomainEvent):
    """Module A revoked a connector device. Module C closes its connection, saves its
    Threads and revokes the scoped tokens it was issued for (mcp-endpoint.md, Tokens)."""

    connector_id: ConnectorId
    user_id: UserId


@dataclass(frozen=True, slots=True)
class ProjectRulesChanged(DomainEvent):
    """Module A recorded a change of a project's rules (accounts.md ST-1); `rules` names the
    rules that changed. Module D applies `publish_to_researchspace` (knowledge-data.md K-13)."""

    project_id: ProjectId
    rules: frozenset[str]


@dataclass(frozen=True, slots=True)
class ProjectAccessChanged(DomainEvent):
    """Module A changed what someone may do in a project: a group's grants, members or nesting,
    a project's inclusion of a group, an administrator's role, a disabled account, a project
    adopted as DMW's own (SOT-01c). It says who, where and when, not what: listeners ask the
    permission check again. Module C ends the in-flight turns of whoever may no longer work
    there. Published after A's write."""

    user_ids: frozenset[UserId] | None
    """None: every account (a change to Everyone)."""
    project_ids: frozenset[ProjectId] | None
    """None: every project (an installation group's or an account's change)."""
    at: datetime


@dataclass(frozen=True, slots=True)
class ProjectLifecycleChanged(DomainEvent):
    """Module A deleted, restored or purged a project (F121). Module D applies
    `publish_to_researchspace` again, so a deleted project's pages leave ResearchSpace and a
    restore brings them back (knowledge-data.md K-13)."""

    project_id: ProjectId


@dataclass(frozen=True, slots=True)
class ChangeSetOutcomeRecorded(DomainEvent):
    """Module B recorded a change set's outcome: sent back, scrapped or merged. Module C
    notes it in the Threads the change set came from and in its review Thread, reading the
    outcome from B, which stays the truth (ADR-0026-D4)."""

    change_set_id: ChangeSetId
    project_id: ProjectId


type _Dispatch = Callable[[DomainEvent], Awaitable[None]]


@final
class EventBus:
    """Publish and subscribe, in memory. Subscribe at composition, before publishing."""

    __slots__ = ("_handlers",)

    def __init__(self) -> None:
        self._handlers: dict[type[DomainEvent], list[_Dispatch]] = {}

    def subscribe[EventT: DomainEvent](
        self, event_type: type[EventT], handler: Callable[[EventT], Awaitable[None]]
    ) -> None:
        async def dispatch(event: DomainEvent) -> None:
            if isinstance(event, event_type):
                await handler(event)

        self._handlers.setdefault(event_type, []).append(dispatch)

    async def publish(self, event: DomainEvent) -> None:
        for dispatch in tuple(self._handlers.get(type(event), ())):
            try:
                await dispatch(event)
            except Exception:
                _logger.exception(
                    "An event handler failed",
                    extra=log_fields(event_type=type(event).__name__),
                )
