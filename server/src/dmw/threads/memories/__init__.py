"""Memories: notes and verbatim Thread passages kept at hand (C-C2, memory.md).

Thread history stays the main memory. A memory makes a few passages reachable without a
search: a title, an optional note, and the exact spans of Thread entries it rests on.
People keep memories; agents save them in a turn with `save_memory`, and the project's
policy decides whether those are kept at once or wait for a person. Built provisionally,
awaiting acceptance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.memories.domain.index import MEMORY_REPLY_TOOLS
from dmw.threads.memories.domain.memory import (
    AgentMemoryPolicy,
    Memory,
    MemoryScope,
    MemorySource,
    OriginKind,
    ProjectMemoryPolicy,
)
from dmw.threads.memories.domain.states import MemoryEvent, MemoryState
from dmw.threads.memories.persistence.storage import MemoryStorage
from dmw.threads.memories.services.cleanup import CleanupReport, MemoryCleanup
from dmw.threads.memories.services.memories import (
    Memories,
    MemoryActor,
    MemoryDraft,
    MemoryReading,
)
from dmw.threads.memories.services.sources import MemorySources, ResolvedSource, SourceDraft

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.config import MemorySettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.screening import SecretScreening
    from dmw.threads.services.thread_reads.reads import ThreadReads


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadMemories:
    """Everything other code may ask of memories."""

    storage: MemoryStorage
    memories: Memories
    cleanup: MemoryCleanup


def build_thread_memories(  # noqa: PLR0913 - the parts, by keyword
    connection: DatabaseConnection,
    settings: MemorySettings,
    *,
    reads: ThreadReads,
    screening: SecretScreening,
    characters_per_token: int,
    now: Callable[[], datetime],
) -> ThreadMemories:
    storage = MemoryStorage(connection)
    sources = MemorySources(reads, screening, maximum_characters=settings.maximum_span_characters)
    return ThreadMemories(
        storage=storage,
        memories=Memories(
            storage,
            sources,
            screening,
            settings,
            characters_per_token=characters_per_token,
            now=now,
        ),
        cleanup=MemoryCleanup(storage, settings, now=now),
    )


__all__ = [
    "MEMORY_REPLY_TOOLS",
    "AgentMemoryPolicy",
    "CleanupReport",
    "Memories",
    "Memory",
    "MemoryActor",
    "MemoryCleanup",
    "MemoryDraft",
    "MemoryEvent",
    "MemoryReading",
    "MemoryScope",
    "MemorySource",
    "MemoryState",
    "MemoryStorage",
    "OriginKind",
    "ProjectMemoryPolicy",
    "ResolvedSource",
    "SourceDraft",
    "ThreadMemories",
    "build_thread_memories",
]
