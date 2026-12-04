"""The durable `ref_updated` log of one repository (SC-28, SC-29).

One JSON line per ref movement in `<repository>/dmw-ref-events.jsonl`, appended and
synchronised right after the refs moved. The log is the outbox: consumers read it with a
cursor and may see an event twice, never out of order for one ref. If the server stops
between a ref moving and its line being written, `reconcile` finds the ref's value
disagreeing with its last event and records the missing movement (`origin: reconcile`).

The push intake (`refs/namespaces/`) and the mirror's tracking refs (`refs/dmw/mirror/`)
are not movements; the accepted ref they lead to is.
"""

from __future__ import annotations

import contextvars
import json
import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final, final

from dmw.content.git_host.model import RefOrigin, RefUpdated
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId, generate_uuid7
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence
    from pathlib import Path

    from dmw.content.versioning.ports import ReferenceUpdate
    from dmw.kernel.ids import CollectionId

EVENT_LOG_FILE_NAME: Final = "dmw-ref-events.jsonl"
_IGNORED_PREFIXES: Final = ("refs/namespaces/", "refs/dmw/mirror/")


@dataclass(frozen=True, slots=True)
class RefEventContext:
    """Who and which path moves refs, for the events written meanwhile."""

    actor: UserId | None
    origin: RefOrigin
    correlation_id: str | None = None


_CONTEXT: Final = contextvars.ContextVar[RefEventContext | None]("ref_event_context", default=None)
_DEFAULT_CONTEXT: Final = RefEventContext(actor=None, origin=RefOrigin.API)


@contextmanager
def ref_event_context(context: RefEventContext) -> Iterator[None]:
    """Events written inside the block carry `context` (worker threads started with
    `asyncio.to_thread` inherit it)."""
    token = _CONTEXT.set(context)
    try:
        yield
    finally:
        _CONTEXT.reset(token)


@final
class RefEventLog:
    """The log of one repository. One instance per repository per process (its lock
    orders appends)."""

    __slots__ = ("_count", "_durable", "_loaded", "_lock", "_path", "_repository_id", "_sequences")

    def __init__(self, directory: Path, repository_id: CollectionId, *, durable: bool) -> None:
        self._path = directory / EVENT_LOG_FILE_NAME
        self._repository_id = repository_id
        self._durable = durable
        self._lock = threading.Lock()
        self._loaded = False
        self._sequences: dict[str, int] = {}
        self._count = 0

    def references_updated(self, updates: Sequence[ReferenceUpdate]) -> None:
        """The `ReferenceObserver` of a version store."""
        self.record(updates)

    def record(self, updates: Sequence[ReferenceUpdate]) -> list[RefUpdated]:
        """Append one event for each update that moved a ref (called after they moved)."""
        context = _CONTEXT.get() or _DEFAULT_CONTEXT
        moves = [
            (str(update.name), update.expected, update.new)
            for update in updates
            if not str(update.name).startswith(_IGNORED_PREFIXES) and update.moves
        ]
        return self._append(moves, context, generate_uuid7().hex)

    def reconcile(self, current_refs: Mapping[str, GitObjectId]) -> list[RefUpdated]:
        """Record the movements a stop lost: refs whose value differs from their last event."""
        with self._lock:
            self._load()
            last_new = self._last_new_by_ref()
        refs = {name: head for name, head in current_refs.items() if not _ignored(name)}
        moves: list[tuple[str, GitObjectId | None, GitObjectId | None]] = [
            (name, last_new.get(name), head)
            for name, head in refs.items()
            if last_new.get(name) != head
        ]
        moves += [
            (name, old, None)
            for name, old in last_new.items()
            if old is not None and name not in refs
        ]
        if not moves:
            return []
        context = RefEventContext(actor=None, origin=RefOrigin.RECONCILE)
        return self._append(moves, context, generate_uuid7().hex)

    def read_after(self, cursor: int, limit: int) -> list[RefUpdated]:
        """Events with a cursor greater than `cursor` (0 for all), oldest first."""
        events: list[RefUpdated] = []
        if not self._path.exists():
            return events
        with self._lock, self._path.open("r", encoding="utf-8") as lines:
            for number, line in enumerate(lines, start=1):
                if number > cursor and line.strip():
                    events.append(self._decode(line, number))
                    if len(events) >= limit:
                        break
        return events

    def _append(
        self,
        moves: Sequence[tuple[str, GitObjectId | None, GitObjectId | None]],
        context: RefEventContext,
        transaction_id: str,
    ) -> list[RefUpdated]:
        if not moves:
            return []
        now = datetime.now(UTC)
        with self._lock:
            self._load()
            events: list[RefUpdated] = []
            lines: list[str] = []
            for name, old, new in moves:
                sequence = self._sequences.get(name, 0) + 1
                self._sequences[name] = sequence
                self._count += 1
                event = RefUpdated(
                    event_id=generate_uuid7().hex,
                    repository_id=self._repository_id,
                    ref=name,
                    old=old,
                    new=new,
                    actor=context.actor,
                    at=now,
                    sequence=sequence,
                    transaction_id=transaction_id,
                    origin=context.origin,
                    correlation_id=context.correlation_id,
                    cursor=self._count,
                )
                events.append(event)
                lines.append(compact_json_text(_encode(event)))
            with self._path.open("a", encoding="utf-8", newline="\n") as log:
                log.write("\n".join(lines) + "\n")
                log.flush()
                if self._durable:
                    os.fsync(log.fileno())
            return events

    def _load(self) -> None:
        if self._loaded:
            return
        if self._path.exists():
            with self._path.open("r", encoding="utf-8") as lines:
                for number, line in enumerate(lines, start=1):
                    if line.strip():
                        event = self._decode(line, number)
                        self._sequences[event.ref] = event.sequence
                        self._count = number
        self._loaded = True

    def _last_new_by_ref(self) -> dict[str, GitObjectId | None]:
        last: dict[str, GitObjectId | None] = {}
        if self._path.exists():
            with self._path.open("r", encoding="utf-8") as lines:
                for number, line in enumerate(lines, start=1):
                    if line.strip():
                        event = self._decode(line, number)
                        last[event.ref] = event.new
        return last

    def _decode(self, line: str, cursor: int) -> RefUpdated:
        try:
            document = json.loads(line)
            return RefUpdated(
                event_id=document["event_id"],
                repository_id=self._repository_id,
                ref=document["ref"],
                old=_object_id_or_none(document["old"]),
                new=_object_id_or_none(document["new"]),
                actor=UserId.parse(document["actor"]) if document["actor"] else None,
                at=datetime.fromisoformat(document["at"]),
                sequence=document["sequence"],
                transaction_id=document["transaction_id"],
                origin=RefOrigin(document["origin"]),
                correlation_id=document["correlation_id"],
                cursor=cursor,
            )
        except (ValueError, KeyError, TypeError) as error:
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "A repository's ref event log is damaged.",
                details={"log_line": cursor},
                cause=error,
            ) from error


@final
class RefEventLogs:
    """The logs of all repositories: one `RefEventLog` per repository, so appends to a
    repository are ordered by one lock."""

    __slots__ = ("_durable", "_lock", "_logs")

    def __init__(self, *, durable: bool) -> None:
        self._durable = durable
        self._lock = threading.Lock()
        self._logs: dict[CollectionId, RefEventLog] = {}

    def log_for(self, repository_id: CollectionId, directory: Path) -> RefEventLog:
        with self._lock:
            log = self._logs.get(repository_id)
            if log is None:
                log = self._logs[repository_id] = RefEventLog(
                    directory, repository_id, durable=self._durable
                )
            return log


def _ignored(name: str) -> bool:
    return name.startswith(_IGNORED_PREFIXES)


def _object_id_or_none(text: str | None) -> GitObjectId | None:
    return GitObjectId(text) if text else None


def _encode(event: RefUpdated) -> dict[str, object]:
    return {
        "event_id": event.event_id,
        "ref": event.ref,
        "old": str(event.old) if event.old else None,
        "new": str(event.new) if event.new else None,
        "actor": str(event.actor) if event.actor else None,
        "at": event.at.isoformat(),
        "sequence": event.sequence,
        "transaction_id": event.transaction_id,
        "origin": event.origin.value,
        "correlation_id": event.correlation_id,
    }
