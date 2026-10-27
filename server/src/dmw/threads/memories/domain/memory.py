"""What a memory is (memory.md MEM-1, MEM-2): a title, an optional note, and the exact
Thread passages it rests on. The passages are spans of immutable entries, never copies."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import MemoryId, ProjectId, ThreadId, TurnId, UserId
    from dmw.kernel.refs import ThreadEntryRef
    from dmw.threads.memories.domain.states import MemoryState

MAXIMUM_TITLE_CHARACTERS: Final = 120
MAXIMUM_NOTE_CHARACTERS: Final = 1000
MAXIMUM_REASON_CHARACTERS: Final = 300
MAXIMUM_SOURCES: Final = 5


class MemoryScope(StrEnum):
    PROJECT = "project"
    """Every project reader sees it; every turn in the project that reads memories gets it."""
    PERSONAL = "personal"
    """Only its owner sees it, and only turns the owner's agent runs get it."""


class OriginKind(StrEnum):
    PERSON = "person"
    AGENT = "agent"


class AgentMemoryPolicy(StrEnum):
    """What becomes of a memory an agent saves (MEM-2): for project scope the project's
    setting, for personal scope the host's own (ADR-0031 D5). Built provisionally,
    awaiting acceptance."""

    KEEP = "keep"
    """Active at once, as Claude Code and Copilot keep what the agent saves in a turn."""
    CONFIRM = "confirm"
    """Proposed, until a person confirms or discards it."""
    OFF = "off"
    """Agents may not save memories of this scope."""


@dataclass(frozen=True, slots=True)
class MemorySource:
    """A span of one entry's text, in code points, `start` inclusive, `end` exclusive."""

    entry: ThreadEntryRef
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class MemoryOrigin:
    kind: OriginKind
    user_id: UserId
    """The person who kept it, or the host whose agent saved it."""
    turn_id: TurnId | None
    """The turn that saved it; `None` for a person."""


@dataclass(frozen=True, slots=True)
class MemoryAttachment:
    """Where a memory was kept from (ADR-0031 D5: "attached to any step or Thread"): the
    Thread, and its step if one. Its passages may lie in other Threads; the sources say
    which."""

    thread_id: ThreadId
    step_key: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Memory:
    memory_id: MemoryId
    project_id: ProjectId
    scope: MemoryScope
    owner_user_id: UserId
    title: str
    note: str | None
    reason: str | None
    """Why the agent saved it; `None` for a person."""
    sources: tuple[MemorySource, ...]
    origin: MemoryOrigin
    state: MemoryState
    confirmed_by: UserId | None
    replaces: MemoryId | None
    created_at: datetime
    updated_at: datetime
    last_used_at: datetime | None
    use_count: int
    stale_since: datetime | None
    retired_at: datetime | None
    kept_in: ThreadId | None = None
    """The memory's own small Thread, a run of "Keep a memory" (ADR-0031 D5); `None` for
    memories kept before it existed."""
    attached_to: MemoryAttachment | None = None
    """Its origin: the Thread, and step, it was kept from; `None` if not known."""

    def visible_to(self, reader: UserId) -> bool:
        """Personal memories are their owner's alone (invariant 3)."""
        return self.scope is MemoryScope.PROJECT or self.owner_user_id == reader

    @property
    def last_activity_at(self) -> datetime:
        """When it was last used, or created if never: what the cleanup measures."""
        return self.last_used_at or self.created_at
