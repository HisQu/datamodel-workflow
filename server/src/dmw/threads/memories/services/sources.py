"""Anchoring a memory's sources in Thread entries, and reading their exact text back
(memory.md MEM-1, invariants 1 and 2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.memories.domain.memory import MAXIMUM_SOURCES, MemorySource
from dmw.threads.memories.domain.sources import anchor_quote, invalid_source, source_text
from dmw.threads.services.thread_log.guards import thread_not_found

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import ThreadEntryRef
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.memories.domain.memory import Memory
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.screening import SecretScreening
    from dmw.threads.services.thread_reads.reads import ThreadReads


@dataclass(frozen=True, slots=True)
class SourceDraft:
    """What a person or an agent gives: an entry and a quote from it, never offsets."""

    entry: ThreadEntryRef
    quote: str
    occurrence: int = 1


@dataclass(frozen=True, slots=True)
class ResolvedSource:
    entry: ThreadEntryRef
    thread_title: str
    text: str


@final
class MemorySources:
    __slots__ = ("_maximum_characters", "_reads", "_screening")

    def __init__(
        self, reads: ThreadReads, screening: SecretScreening, *, maximum_characters: int
    ) -> None:
        self._reads = reads
        self._screening = screening
        self._maximum_characters = maximum_characters

    async def anchor(
        self, project_id: ProjectId, drafts: Sequence[SourceDraft], *, reader: UserId
    ) -> tuple[MemorySource, ...]:
        """Where each quote stands in its entry. A Run of the project that `reader`, whose
        memory it becomes, may not read answers as one that never was, whatever it holds."""
        if not 1 <= len(drafts) <= MAXIMUM_SOURCES:
            raise invalid_source(reason=f"A memory rests on 1 to {MAXIMUM_SOURCES} passages.")
        sources: list[MemorySource] = []
        for draft in drafts:
            thread = await self._reads.record(draft.entry.thread_id)
            if not await self._reads.visibility.sees_in(reader, project_id, thread):
                raise thread_not_found(draft.entry.thread_id)
            entry = await self._entry(project_id, draft.entry, thread)
            text = source_text(entry)
            if text is None:
                raise invalid_source(
                    reason="A memory points into a message, an agent's answer or a comment; this "
                    "entry has none."
                )
            start = anchor_quote(
                text, draft.quote, draft.occurrence, maximum_characters=self._maximum_characters
            )
            self._screening.reject_secrets(draft.quote, field="sources")
            source = MemorySource(entry=draft.entry, start=start, end=start + len(draft.quote))
            if source not in sources:
                sources.append(source)
        return tuple(sources)

    async def read(self, memory: Memory) -> tuple[ResolvedSource, ...]:
        """Each source's exact text, read from its entry now."""
        (resolved,) = await self.read_each([memory])
        return resolved

    async def read_each(self, memories: Sequence[Memory]) -> list[tuple[ResolvedSource, ...]]:
        """`read` for each memory of a list: their Threads in one read, then each entry."""
        threads = await self._reads.records(
            {source.entry.thread_id for memory in memories for source in memory.sources}
        )
        return [
            tuple(
                [
                    await self._resolved(
                        memory.project_id, source, threads.get(source.entry.thread_id)
                    )
                    for source in memory.sources
                ]
            )
            for memory in memories
        ]

    async def _resolved(
        self, project_id: ProjectId, source: MemorySource, thread: ThreadRecord | None
    ) -> ResolvedSource:
        if thread is None:
            raise _no_entry(source.entry)
        text = source_text(await self._entry(project_id, source.entry, thread)) or ""
        return ResolvedSource(
            entry=source.entry, thread_title=thread.title, text=text[source.start : source.end]
        )

    async def _entry(
        self, project_id: ProjectId, reference: ThreadEntryRef, thread: ThreadRecord
    ) -> ThreadEntry:
        entries = (
            await self._reads.entries_of(thread, after=reference.entry_number - 1, limit=1)
            if thread.project_id == project_id
            else []
        )
        if not entries or entries[0].number != reference.entry_number:
            raise _no_entry(reference)
        return entries[0]


def _no_entry(reference: ThreadEntryRef) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "This project has no Thread entry with this reference.",
        details={"resource_kind": "entry", "entry": str(reference)},
    )
