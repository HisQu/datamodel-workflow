"""Anchoring a memory's sources in Thread entries, and reading their exact text back
(memory.md MEM-1, invariants 1 and 2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.memories.domain.memory import MAXIMUM_SOURCES, MemorySource
from dmw.threads.memories.domain.sources import anchor_quote, invalid_source, source_text

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ProjectId, ThreadId
    from dmw.kernel.refs import ThreadEntryRef
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.memories.domain.memory import Memory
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
        self, project_id: ProjectId, drafts: Sequence[SourceDraft]
    ) -> tuple[MemorySource, ...]:
        if not 1 <= len(drafts) <= MAXIMUM_SOURCES:
            raise invalid_source(reason=f"A memory rests on 1 to {MAXIMUM_SOURCES} passages.")
        sources: list[MemorySource] = []
        for draft in drafts:
            entry = await self._entry(project_id, draft.entry)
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
        titles: dict[ThreadId, str] = {}
        resolved: list[ResolvedSource] = []
        for source in memory.sources:
            thread_id = source.entry.thread_id
            if thread_id not in titles:
                titles[thread_id] = (await self._reads.record(thread_id)).title
            entry = await self._entry(memory.project_id, source.entry)
            text = source_text(entry) or ""
            resolved.append(
                ResolvedSource(
                    entry=source.entry,
                    thread_title=titles[thread_id],
                    text=text[source.start : source.end],
                )
            )
        return tuple(resolved)

    async def _entry(self, project_id: ProjectId, reference: ThreadEntryRef) -> ThreadEntry:
        record = await self._reads.record(reference.thread_id)
        entries = (
            await self._reads.entries(
                reference.thread_id, after=reference.entry_number - 1, limit=1
            )
            if record.project_id == project_id
            else []
        )
        if not entries or entries[0].number != reference.entry_number:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This project has no Thread entry with this reference.",
                details={"resource_kind": "entry", "entry": str(reference)},
            )
        return entries[0]
