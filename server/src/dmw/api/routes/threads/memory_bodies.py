"""Request and response bodies of the memory routes (memory.md MEM-7, Provided interface)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.kernel.refs import ThreadEntryRef
from dmw.threads import (
    CleanupReport,
    KeepMemoryAnswer,
    MemoryDraft,
    MemoryEvent,
    MemoryReading,
    MemoryState,
    OriginKind,
    PassageAnswer,
    ResolvedSource,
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
    """A memory to keep: it is the keeper's alone (J-01 (a))."""

    title: Annotated[str, Field(min_length=1, max_length=120)]
    note: Annotated[str | None, Field(max_length=1000)] = None
    sources: Annotated[list[MemorySourceRequestBody], Field(min_length=1, max_length=5)]

    def draft(self) -> MemoryDraft:
        return MemoryDraft(title=self.title, note=self.note, sources=self._sources())

    def answer(self) -> KeepMemoryAnswer:
        """As the answer to a "Keep a memory" step."""
        return KeepMemoryAnswer(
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


# ---------------------------------------------------------------- responses


class MemorySourceBody(_Body):
    """A source and its passage, read from its entry now. The passage's four values are null
    together when you may not read the Run, or when the Run or its entry is gone."""

    entry: str
    start: int | None
    end: int | None
    thread_title: str | None
    text: str | None

    @classmethod
    def of(cls, source: ResolvedSource) -> Self:
        passage = source.passage
        if passage is None:
            return cls(entry=str(source.entry), start=None, end=None, thread_title=None, text=None)
        return cls(
            entry=str(source.entry),
            start=passage.start,
            end=passage.end,
            thread_title=passage.thread_title,
            text=passage.text,
        )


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
    """The caller may edit, keep, retire, restore and delete it: its owner."""
    may_confirm: bool
    """The caller may discard it, and every passage it rests on can be read."""
    may_discard: bool
    """It is proposed and the caller is its owner."""

    @classmethod
    def of(
        cls, reading: MemoryReading, *, may_change: bool, may_confirm: bool, may_discard: bool
    ) -> Self:
        memory = reading.memory
        return cls(
            memory_id=str(memory.memory_id),
            project_id=str(memory.project_id),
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
            sources=[MemorySourceBody.of(source) for source in reading.sources],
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
            may_discard=may_discard,
        )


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
