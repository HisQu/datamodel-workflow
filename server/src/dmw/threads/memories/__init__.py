"""Memories: notes and verbatim Thread passages kept at hand (C-C2, memory.md).

Thread history stays the main memory. A memory makes a few passages reachable without a
search: a title, an optional note, and the exact spans of Thread entries it rests on.
Every memory is its owner's alone (J-01 (a)). People keep memories; agents save them for
their host in a turn with `save_memory`, and the host's own setting decides whether those
are kept at once or wait for the host. Module A answers who may do what through
`MemoryPermissions`. Built provisionally, awaiting acceptance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.memories.domain.index import MEMORY_REPLY_TOOLS
from dmw.threads.memories.domain.memory import (
    AgentMemoryPolicy,
    Memory,
    MemoryAttachment,
    MemorySource,
    OriginKind,
)
from dmw.threads.memories.domain.states import MemoryEvent, MemoryState
from dmw.threads.memories.persistence.retired_scope import RetiredMemoryScope
from dmw.threads.memories.persistence.storage import MemoryStorage
from dmw.threads.memories.services.cleanup import CleanupReport, MemoryCleanup
from dmw.threads.memories.services.memories import (
    Memories,
    MemoryDraft,
    MemoryReading,
)
from dmw.threads.memories.services.memory_rules import may_change, may_confirm
from dmw.threads.memories.services.sources import MemorySources, ResolvedSource, SourceDraft
from dmw.threads.memories.upgrades.personal_only import PersonalOnlyReport, PersonalOnlyUpgrade

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.config import MemorySettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.ports import MemoryPermissions
    from dmw.threads.screening import SecretScreening
    from dmw.threads.services.thread_reads.reads import ThreadReads


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadMemories:
    """Everything other code may ask of memories."""

    storage: MemoryStorage
    memories: Memories
    cleanup: MemoryCleanup
    personal_only: PersonalOnlyUpgrade
    """Run once at every start: stored project memories go back to their authors."""


def build_thread_memories(  # noqa: PLR0913 - the parts, by keyword
    connection: DatabaseConnection,
    settings: MemorySettings,
    *,
    reads: ThreadReads,
    screening: SecretScreening,
    permissions: MemoryPermissions,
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
            permissions=permissions,
            characters_per_token=characters_per_token,
            now=now,
        ),
        cleanup=MemoryCleanup(storage, settings, now=now),
        personal_only=PersonalOnlyUpgrade(RetiredMemoryScope(connection), permissions),
    )


__all__ = [
    "MEMORY_REPLY_TOOLS",
    "AgentMemoryPolicy",
    "CleanupReport",
    "Memories",
    "Memory",
    "MemoryAttachment",
    "MemoryCleanup",
    "MemoryDraft",
    "MemoryEvent",
    "MemoryReading",
    "MemorySource",
    "MemoryState",
    "MemoryStorage",
    "OriginKind",
    "PersonalOnlyReport",
    "PersonalOnlyUpgrade",
    "ResolvedSource",
    "SourceDraft",
    "ThreadMemories",
    "build_thread_memories",
    "may_change",
    "may_confirm",
]
