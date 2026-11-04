"""Events module C publishes on the kernel's bus, for its own live hub (threads.md T-15).

Entries are facts in MongoDB; these events only tell listeners in this process to look.
`TurnProgressed` is the exception: progress is ephemeral and lives only in the event.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from dmw.kernel.events import DomainEvent

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
    from dmw.threads.protocol.progress import ProgressEvent


@dataclass(frozen=True, slots=True)
class ThreadEntryAppended(DomainEvent):
    thread_id: ThreadId
    project_id: ProjectId
    number: int
    imported_example: bool = False
    """Written by a Thread import: a recorded fact, so nothing it would set off live (a
    proposal of its annotations, knowledge data) happens again."""


@dataclass(frozen=True, slots=True)
class ThreadStateChanged(DomainEvent):
    """Presence or delivery changed in a way the log does not show: the host's connector
    went on- or offline, or the open turn's delivery state moved. Published only through
    `publish_state_changed`."""

    thread_id: ThreadId


class RuntimeRevisions(Protocol):
    async def note_runtime_changed(self, thread_id: ThreadId) -> None: ...


async def publish_state_changed(
    events: EventBus, revisions: RuntimeRevisions, thread_id: ThreadId
) -> None:
    """Move the Thread's revision, then tell the live hub: what it reads after the change
    carries a newer revision than anything read before it (W-22)."""
    await revisions.note_runtime_changed(thread_id)
    await events.publish(ThreadStateChanged(thread_id=thread_id))


@dataclass(frozen=True, slots=True)
class ApprovedTurnStarted(DomainEvent):
    """A turn that waited for its tool's approval on the host's PC was accepted there at `at`,
    under the Thread's lock (TR-B1-01): work starts with no entry of its own, so it wakes the
    snoozes begun before it, as a requested turn's entry does (F44)."""

    thread_id: ThreadId
    at: datetime


@dataclass(frozen=True, slots=True)
class ThreadListingChanged(DomainEvent):
    """The projection of a Thread's log moved forward, so its line in the project's Thread
    list may show another status (Q-61, Q-62); or the Thread was removed, so its line goes."""

    thread_id: ThreadId
    project_id: ProjectId


@dataclass(frozen=True, slots=True)
class ThreadPlacementChanged(DomainEvent):
    """These people's placements in the project were written (F44): a Thread settled, snoozed,
    woken or pinned, or their pin order. Published after the write, so a browser that reads its
    placements then sees it."""

    project_id: ProjectId
    user_ids: tuple[UserId, ...]


@dataclass(frozen=True, slots=True)
class TurnProgressed(DomainEvent):
    thread_id: ThreadId
    turn_id: TurnId
    progress_sequence: int
    events: tuple[ProgressEvent, ...]
