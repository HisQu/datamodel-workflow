"""Request and response bodies of the memory routes (memory.md MEM-7, Provided interface)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.kernel.refs import ThreadEntryRef
from dmw.threads import (
    AgentMemoryPolicy,
    CleanupReport,
    KeepMemoryAnswer,
    MemoryDraft,
    MemoryEvent,
    MemoryReading,
    MemoryScope,
    MemoryState,
    OriginKind,
    PassageAnswer,
    SourceDraft,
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

    def draft(self) -> MemoryDraft:
        return MemoryDraft(
            scope=self.scope, title=self.title, note=self.note, sources=self._sources()
        )

    def answer(self) -> KeepMemoryAnswer:
        """As the answer to a "Keep a memory" step."""
        return KeepMemoryAnswer(
            scope="project" if self.scope is MemoryScope.PROJECT else "personal",
            title=self.title,
            note=self.note,
            passages=tuple(
                PassageAnswer(
                    entry=ThreadEntryRef.parse(source.entry),
                    quote=source.quote,
                    occurrence=source.occurrence,
                )
                for source in self.sources
            ),
        )

    def _sources(self) -> tuple[SourceDraft, ...]:
        return tuple(
            SourceDraft(
                entry=ThreadEntryRef.parse(source.entry),
                quote=source.quote,
                occurrence=source.occurrence,
            )
            for source in self.sources
        )


class EditMemoryBody(_Body):
    """New wording for a memory, from its Thread or the Workflow view that uses it."""

    title: Annotated[str, Field(min_length=1, max_length=120)]
    note: Annotated[str | None, Field(max_length=1000)] = None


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
    project: AgentMemoryPolicy
    """What becomes of a project memory an agent saves. A personal memory follows its
    owner's own setting (`/accounts/users/me/preferences`, ADR-0031 D5)."""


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


class MemoryAttachmentBody(_Body):
    thread_id: str
    step_key: str | None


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
    kept_in: str | None = Field(
        description='The memory\'s own small Thread, a run of "Keep a memory" (ADR-0031 '
        "D5); none for memories kept before it existed."
    )
    attached_to: MemoryAttachmentBody | None = Field(
        description="Where it was kept from: a Thread, and its step if one. List a Thread's "
        "memories with `?attached_to=<thread id>`."
    )
    may_change: bool
    """The caller may edit, keep, retire, restore and delete it: its owner, or for a project
    memory a role the project's rule `memory_edit_roles` names."""
    may_confirm: bool
    """It is proposed and the caller may confirm or discard it: its owner, or for a project
    memory a role the project's rule `memory_approve_roles` names."""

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
            kept_in=str(memory.kept_in) if memory.kept_in is not None else None,
            attached_to=(
                MemoryAttachmentBody(
                    thread_id=str(memory.attached_to.thread_id),
                    step_key=memory.attached_to.step_key,
                )
                if memory.attached_to is not None
                else None
            ),
            may_change=may_change,
            may_confirm=may_confirm,
        )


class MemoryPolicyViewBody(_Body):
    project: AgentMemoryPolicy
    may_change: bool
    """The caller administers the project. Built provisionally, awaiting acceptance."""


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
