"""What reading Threads answers besides a Thread itself: a connector's presence and a
search's hits (`reads.py`)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import ThreadId
    from dmw.kernel.refs import ThreadEntryRef
    from dmw.threads.protocol.capabilities import CapabilityReport


@dataclass(frozen=True, slots=True)
class ConnectorStatus:
    """Presence and the latest capability report of one connector (GET /connectors)."""

    online: bool
    last_seen_at: datetime | None
    """While online, its last message; else when its last connection ended (Q-57)."""
    report: CapabilityReport | None
    report_received_at: datetime | None


@dataclass(frozen=True, slots=True)
class SearchHit:
    entry: ThreadEntryRef | None
    """`None` when the Thread's title matched."""
    thread_id: ThreadId
    thread_title: str
    author_user_id: str | None
    at: str
    snippet: str


@dataclass(frozen=True, slots=True)
class ThreadSearchPage:
    hits: tuple[SearchHit, ...]
    next_offset: int | None
