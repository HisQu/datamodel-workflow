"""Request and response bodies of the memory routes (memory.md MEM-7, Provided interface)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.threads import (
    AgentMemoryPolicy,
    CleanupReport,
    MemoryEvent,
    MemoryReading,
    MemoryScope,
    MemoryState,
    OriginKind,
    ProjectMemoryPolicy,
)


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# ---------------------------------------------------------------- requests


class MemorySourceRequestBody(_Body):
    entry: Annotated[str, Field(min_length=3, max_length=100)]
    """`<thread id>#<entry number>` of a message, an agent's answer or a comment."""
    quote: Annotated[str, Field(min_length=1, max_length=4000)]
    """The exact text from that entry."""
    occurrence: Annotated[int, Field(ge=1)] = 1


class KeepMemoryBody(_Body):
    scope: MemoryScope
    title: Annotated[str, Field(min_length=1, max_length=120)]
    note: Annotated[str | None, Field(max_length=1000)] = None
    sources: Annotated[list[MemorySourceRequestBody], Field(min_length=1, max_length=5)]


class MemoryAction(StrEnum):
    """What a person does to a memory by hand (MEM-5)."""

    CONFIRM = "confirm"
    DISCARD = "discard"
    KEEP = "keep"
    RETIRE = "retire"
    RESTORE = "restore"

    @property
    def event(self) -> MemoryEvent:
        return MemoryEvent(self.value)


class MemoryPolicyBody(_Body):
    personal: AgentMemoryPolicy
    """What becomes of a personal memory an agent saves."""
    project: AgentMemoryPolicy

    def policy(self) -> ProjectMemoryPolicy:
        return ProjectMemoryPolicy(personal=self.personal, project=self.project)


# ---------------------------------------------------------------- responses


class MemorySourceBody(_Body):
    entry: str
    start: int
    end: int
    thread_title: str
    text: str
    """The passage, read from its entry now."""


class MemoryOriginBody(_Body):
    kind: OriginKind
    user_id: str
    turn_id: str | None


class MemoryBody(_Body):
    memory_id: str
    project_id: str
    scope: MemoryScope
    owner_user_id: str
    title: str
    note: str | None
    reason: str | None
    origin: MemoryOriginBody
    state: MemoryState
    confirmed_by: str | None
    replaces: str | None
    created_at: datetime
    updated_at: datetime
    last_used_at: datetime | None
    use_count: int
    stale_since: datetime | None
    retired_at: datetime | None
    sources: list[MemorySourceBody]
    may_change: bool
    """The caller may keep, retire, restore and delete it."""
    may_confirm: bool
    """It is proposed and the caller may confirm or discard it."""

    @classmethod
    def of(cls, reading: MemoryReading, *, may_change: bool, may_confirm: bool) -> Self:
        memory = reading.memory
        return cls(
            memory_id=str(memory.memory_id),
            project_id=str(memory.project_id),
            scope=memory.scope,
            owner_user_id=str(memory.owner_user_id),
            title=memory.title,
            note=memory.note,
            reason=memory.reason,
            origin=MemoryOriginBody(
                kind=memory.origin.kind,
                user_id=str(memory.origin.user_id),
                turn_id=str(memory.origin.turn_id) if memory.origin.turn_id else None,
            ),
            state=memory.state,
            confirmed_by=str(memory.confirmed_by) if memory.confirmed_by else None,
            replaces=str(memory.replaces) if memory.replaces else None,
            created_at=memory.created_at,
            updated_at=memory.updated_at,
            last_used_at=memory.last_used_at,
            use_count=memory.use_count,
            stale_since=memory.stale_since,
            retired_at=memory.retired_at,
            sources=[
                MemorySourceBody(
                    entry=str(source.entry),
                    start=stored.start,
                    end=stored.end,
                    thread_title=source.thread_title,
                    text=source.text,
                )
                for source, stored in zip(reading.sources, memory.sources, strict=True)
            ],
            may_change=may_change,
            may_confirm=may_confirm,
        )


class MemoryPolicyViewBody(_Body):
    personal: AgentMemoryPolicy
    project: AgentMemoryPolicy
    may_change: bool
    """The caller administers the project. Built provisionally, awaiting acceptance."""

    @classmethod
    def of(cls, policy: ProjectMemoryPolicy, *, may_change: bool) -> Self:
        return cls(personal=policy.personal, project=policy.project, may_change=may_change)


class CleanupReportBody(_Body):
    flagged: int
    """Active memories now stale."""
    retired: int
    expired: int
    """Proposals discarded unanswered."""
    purged: int

    @classmethod
    def of(cls, report: CleanupReport) -> Self:
        return cls(
            flagged=report.flagged,
            retired=report.retired,
            expired=report.expired,
            purged=report.purged,
        )
