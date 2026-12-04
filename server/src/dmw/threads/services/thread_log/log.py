"""Appending to and reading a Thread's log (threads.md T-1, T-3).

- An append reads the highest number `n` of the Thread and inserts `n + 1`; the unique
  index decides between writers. A fork's own numbers continue after its fork point.
- Unconditional appends (messages) retry up to `append_retry_limit` times: a message's
  place is wherever it lands, and that place is the same for everyone.
- Conditional appends carry the last number their decision was based on. If the log has
  moved on, nothing is written: `thread_log_conflict` with `details.last_entry_number`.
- A decision the server makes on its own read, for an actor who named no revision (a host
  change), is made again on a log that moved on, up to `append_retry_limit` times, then
  meets the last conflict (`append_decided`).
- With an idempotency key, the same key and payload return the existing entry; another
  payload under the same key is `idempotency_key_conflict`.

A path is the Thread's ancestors' entries up to each fork point, then its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.persistence.documents import InsertOutcome
from dmw.threads.domain.entries import ThreadEntry
from dmw.threads.events import ThreadEntryAppended
from dmw.threads.persistence.entries import payload_digest, stored_entry

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ThreadId, TurnId
    from dmw.threads.domain.entries import Author, EntryPayload
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.thread_records import ThreadRecord

MAXIMUM_FORK_DEPTH: Final = 1000


@dataclass(frozen=True, slots=True, kw_only=True)
class EntryDraft:
    author: Author
    payload: EntryPayload
    idempotency_key: str | None = None
    search_text: str | None = None
    turn_id: TurnId | None = None
    recorded_at: datetime | None = None
    """Only for an imported example: the time the entry was recorded; otherwise now."""


@dataclass(frozen=True, slots=True)
class AppendedEntry:
    entry: ThreadEntry
    created: bool
    """False when an idempotent repeat found the entry written before."""


@dataclass(frozen=True, slots=True, kw_only=True)
class DecidedEntry:
    """An entry decided on the log as it was read: `based_on` is the last number read."""

    thread: ThreadRecord
    draft: EntryDraft
    based_on: int


@dataclass(frozen=True, slots=True)
class PathSegment:
    """Entries of one Thread on a path: its own, up to `up_to` (the next fork point)."""

    thread_id: ThreadId
    first_own_number: int
    up_to: int | None


def log_conflict(last_entry_number: int) -> DmwError:
    return DmwError(
        ErrorCode.THREAD_LOG_CONFLICT,
        "The Thread's log has moved on since this was decided; read it again.",
        details={"last_entry_number": last_entry_number},
    )


def _too_many_writers() -> DmwError:
    return DmwError(
        ErrorCode.THREAD_LOG_CONFLICT,
        "Too many writers at once; try again.",
        details={"setting": "threads.append_retry_limit"},
    )


@final
class ThreadLog:
    __slots__ = ("_events", "_now", "_retry_limit", "_storage")

    def __init__(
        self,
        storage: ThreadsStorage,
        *,
        events: EventBus,
        now: Callable[[], datetime],
        retry_limit: int,
    ) -> None:
        self._storage = storage
        self._events = events
        self._now = now
        self._retry_limit = retry_limit

    async def last_number(self, thread: ThreadRecord) -> int:
        stored = await self._storage.entries.last_number(thread.thread_id)
        return stored if stored is not None else thread.first_own_number - 1

    async def append(
        self, thread: ThreadRecord, draft: EntryDraft, *, expected_last: int | None
    ) -> AppendedEntry:
        """Append `draft` as the next entry. With `expected_last`, only if the log's last
        number is still that (a conditional append)."""
        for _attempt in range(self._retry_limit):
            # The last number first, then the key: an entry with this key written before
            # that read is found, so a repeat never meets its own first write as a conflict.
            last = await self.last_number(thread)
            if draft.idempotency_key is not None:
                existing = await self._existing(thread, draft)
                if existing is not None:
                    await self._complete_append(thread, existing, draft)
                    return AppendedEntry(existing, created=False)
            if expected_last is not None and last != expected_last:
                raise log_conflict(last)
            entry = ThreadEntry(
                thread_id=str(thread.thread_id),
                number=last + 1,
                at=draft.recorded_at or self._now(),
                author=draft.author,
                payload=draft.payload,
            )
            outcome = await self._storage.entries.insert(
                stored_entry(
                    entry,
                    project_id=thread.project_id,
                    idempotency_key=draft.idempotency_key,
                    search_text=draft.search_text,
                    turn_id=draft.turn_id,
                )
            )
            if outcome is InsertOutcome.INSERTED:
                await self._complete_append(thread, entry, draft)
                return AppendedEntry(entry, created=True)
            # Another writer took the number, or the same key: look again.
        raise _too_many_writers()

    async def append_decided(
        self, decide: Callable[[], Awaitable[DecidedEntry | None]]
    ) -> AppendedEntry | None:
        """Append the entry `decide` decides on the log it reads, conditional on that read;
        `None` when it finds nothing to write. If the log moved on meanwhile, `decide` reads
        and decides again, raising when its decision no longer holds; the last conflict is
        raised once `retry_limit` decisions all met one."""
        conflict = _too_many_writers()
        for _attempt in range(self._retry_limit):
            decided = await decide()
            if decided is None:
                return None
            try:
                return await self.append(
                    decided.thread, decided.draft, expected_last=decided.based_on
                )
            except DmwError as error:
                if error.code is not ErrorCode.THREAD_LOG_CONFLICT:
                    raise
                conflict = error
        raise conflict

    async def _complete_append(
        self, thread: ThreadRecord, entry: ThreadEntry, draft: EntryDraft
    ) -> None:
        # Metadata uses $max; notifications tell readers to re-read durable entries.
        # Both may be repeated, including after a post-insert interruption.
        await self._storage.threads.note_appended(thread.thread_id, entry)
        await self._events.publish(
            ThreadEntryAppended(
                thread_id=thread.thread_id,
                project_id=thread.project_id,
                number=entry.number,
                imported_example=draft.recorded_at is not None,
            )
        )

    async def _existing(self, thread: ThreadRecord, draft: EntryDraft) -> ThreadEntry | None:
        if draft.idempotency_key is None:
            return None
        stored = await self._storage.entries.find_by_key(thread.thread_id, draft.idempotency_key)
        if stored is None:
            return None
        probe = ThreadEntry(
            thread_id=str(thread.thread_id),
            number=stored.number,
            at=stored.at,
            author=draft.author,
            payload=draft.payload,
        )
        if payload_digest(probe) != stored.payload_digest:
            raise DmwError(
                ErrorCode.IDEMPOTENCY_KEY_CONFLICT,
                "This idempotency key was used before with other content.",
                details={"entry_number": stored.number},
            )
        return stored.entry()

    async def path_segments(self, thread: ThreadRecord) -> list[PathSegment]:
        """The Threads whose entries make up `thread`'s path, oldest first."""
        segments = [PathSegment(thread.thread_id, thread.first_own_number, None)]
        current = thread
        while current.parent is not None:
            if len(segments) > MAXIMUM_FORK_DEPTH:
                raise DmwError(ErrorCode.THREAD_LOG_INVALID, "The fork chain is too deep.")
            parent = await self._storage.threads.find(current.parent.thread_id)
            if parent is None:
                raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A fork's parent Thread is missing.")
            segments.append(
                PathSegment(parent.thread_id, parent.first_own_number, current.parent.entry_number)
            )
            current = parent
        segments.reverse()
        return segments

    async def read_path(
        self, thread: ThreadRecord, *, after: int = 0, limit: int | None = None
    ) -> list[ThreadEntry]:
        """Entries on the path numbered after `after`, in order, at most `limit`."""
        entries: list[ThreadEntry] = []
        for segment in await self.path_segments(thread):
            if segment.up_to is not None and segment.up_to <= after:
                continue
            remaining = None if limit is None else limit - len(entries)
            if remaining == 0:
                break
            stored = await self._storage.entries.read_range(
                segment.thread_id,
                after=max(after, segment.first_own_number - 1),
                up_to=segment.up_to,
                limit=remaining,
            )
            entries.extend(item.entry() for item in stored)
        return entries

    async def entry_on_path(self, thread: ThreadRecord, number: int) -> ThreadEntry | None:
        """The entry with this number on the path, from whichever Thread owns it."""
        for segment in await self.path_segments(thread):
            if number < segment.first_own_number or (
                segment.up_to is not None and number > segment.up_to
            ):
                continue
            stored = await self._storage.entries.find(segment.thread_id, number)
            return stored.entry() if stored is not None else None
        return None
