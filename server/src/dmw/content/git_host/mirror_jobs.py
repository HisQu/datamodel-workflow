"""Mirror fetch jobs (SC-23): at most one queued and one running job per source, run one
after another by the server's mirror loop (`run_mirrors_in_background`).

"Update now", a Cloud import and the webhook path queue the source's job and are answered
at once. A job carries the connections that asked before it started; when its fetch has
published, it asks for their heads itself. An ask while a job runs queues the next job. A
job whose mirror settings changed during its fetch publishes nothing, and its asks wait for
the next job. Jobs and the last outcome are kept in memory until it is decided whether, and
how, they are stored: a restart forgets them, and the connection then shows no fetch.

A failing mirror backs off: after `n` failures in a row with the same settings, its interval
waits `interval * 2^n`, at most `MAXIMUM_BACK_OFF_SECONDS`, whatever the failure: a
repository that looks gone may be a host's passing 404, so even that is tried once a day.
An ask always runs; a success, or settings that changed, start the count again.

A fetch that the data volume has no room for is not the upstream's failure and leaves the
count as it was. The job remembers the room the fetch lacked: until that is free, a due time
or an ask reads the disk and fetches nothing, so no fetch fills the disk to its floor and is
deleted again and again (PRV-186).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING, Final, final

from dmw.content.git_host.mirror import read_host_state
from dmw.content.git_host.model import FetchFailure
from dmw.content.git_host.quarantine import discard_leftovers
from dmw.content.git_host.upstream_fetch import FetchOutOfRoomError
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from dmw.content.git_host.host import GitRepositoryHost
    from dmw.content.git_host.mirror import HostState
    from dmw.content.git_host.model import MirrorIn

    AnswerUpdates = Callable[[CollectionId, frozenset[str]], Awaitable[None]]

_logger: Final = logging.getLogger(__name__)


class _Ended(Enum):
    """How a job's fetch ended, but for a failure."""

    PUBLISHED = auto()
    SETTINGS_CHANGED = auto()
    """Nothing published: the source follows another remote, branches or binding now."""
    NO_UPSTREAM = auto()
    """Nothing fetched: the source follows no upstream now."""


_FAILURES_BY_CODE: Final = {
    ErrorCode.PERMISSION_DENIED: FetchFailure.ACCESS_WITHDRAWN,
    ErrorCode.CONTENT_VERSION_CONFLICT: FetchFailure.HISTORY_REWRITTEN,
    ErrorCode.STORAGE_LOW: FetchFailure.STORAGE_LOW,
}
MAXIMUM_BACK_OFF_SECONDS: Final = 24 * 3600


@dataclass(frozen=True, slots=True)
class _Failing:
    """A source's failures in a row with the same settings, and when the last ended."""

    failure: FetchFailure
    mirror: MirrorIn | None
    at: datetime
    times: int
    """The upstream's own: a fetch without room isn't counted."""
    room_bytes: int
    """What the next fetch needs above the data volume's floor."""


@final
class MirrorJobs:
    __slots__ = ("_answer", "_failed", "_host", "_now", "_queued", "_running", "_woken")

    def __init__(
        self, host: GitRepositoryHost, now: Callable[[], datetime], answer: AnswerUpdates
    ) -> None:
        self._host = host
        self._now = now
        self._answer = answer
        self._queued: dict[CollectionId, frozenset[str]] = {}
        self._running: set[CollectionId] = set()
        self._failed: dict[CollectionId, _Failing] = {}
        self._woken = asyncio.Event()

    async def ask(self, source_id: CollectionId, connection_id: str | None = None) -> None:
        """Queue the source's job; with `connection_id`, that connection's head is asked for
        once the job has published."""
        await self._host.writable(source_id)
        if await self._host.mirror_of(source_id) is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "This repository follows no upstream.",
                details={"field": "mirror_in", "rule": "configured"},
            )
        self._queue(source_id, frozenset() if connection_id is None else {connection_id})
        self._woken.set()

    def fetching(self, source_id: CollectionId) -> bool:
        return source_id in self._queued or source_id in self._running

    def failure(self, source_id: CollectionId) -> FetchFailure | None:
        """Why the source's last fetch failed; `None` after a success or before any."""
        failing = self._failed.get(source_id)
        return None if failing is None else failing.failure

    async def run_due(self) -> int:
        """Run every queued job and every mirror whose interval has passed; how many ran."""
        self._woken.clear()
        ran = 0
        directories = await asyncio.to_thread(
            lambda: sorted(self._host.root_directory.glob("*.git"))
        )
        for directory in directories:
            try:
                source_id = CollectionId.parse(directory.name.removesuffix(".git"))
                # Before anything asks for room: a killed fetch may be what fills the disk.
                await asyncio.to_thread(discard_leftovers, directory)
                state = await asyncio.to_thread(read_host_state, directory)
            except ValueError:
                continue
            except DmwError as error:
                _logger.warning(
                    "Mirror settings unreadable; trying again later",
                    extra=log_fields(error_code=error.code.identifier, repository=directory.name),
                )
                continue
            if state.mirror_in is None:
                self._failed.pop(source_id, None)
            # A queued job runs whatever this read said: its fetch reads the settings afresh.
            if source_id in self._queued or self._due(source_id, state):
                ran += 1
                await self._run(source_id, state.mirror_in)
        return ran

    async def wait_for_ask(self, stop: asyncio.Event, timeout_seconds: float) -> None:
        """Return once a job is queued or `stop` is set, or after `timeout_seconds`."""
        waits = (asyncio.ensure_future(stop.wait()), asyncio.ensure_future(self._woken.wait()))
        try:
            await asyncio.wait(waits, timeout=timeout_seconds, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for wait in waits:
                wait.cancel()

    async def _run(self, source_id: CollectionId, mirror: MirrorIn | None) -> None:
        """`mirror`: the settings the scan read, which a failure is counted against."""
        asked = self._queued.pop(source_id, frozenset())
        self._running.add(source_id)
        try:  # it shows as fetching until its asks are answered
            ended = await self._fetch(source_id, mirror)
            if isinstance(ended, _Failing):
                self._failed[source_id] = ended
            elif ended is _Ended.PUBLISHED:
                self._failed.pop(source_id, None)
                if asked:
                    await self._answer(source_id, asked)
            elif ended is _Ended.SETTINGS_CHANGED:
                self._queue(source_id, asked)  # the next job fetches what it follows now
                self._woken.set()
            else:
                self._failed.pop(source_id, None)
        finally:
            self._running.discard(source_id)

    async def _fetch(self, source_id: CollectionId, mirror: MirrorIn | None) -> _Ended | _Failing:
        before = self._failing_with(source_id, mirror)
        room = 0 if before is None else before.room_bytes
        try:
            fetched = await self._host.fetch_mirror(source_id, room_bytes=room)
        except DmwError as error:
            if error.details.get("rule") == "configured":
                return _Ended.NO_UPSTREAM
            failure = failure_of(error)
            if isinstance(error, FetchOutOfRoomError):
                room = error.needed_bytes
            _logger.warning(
                "Mirror fetch failed; trying again later",
                extra=log_fields(
                    error_code=error.code.identifier,
                    repository=str(source_id),
                    reason=failure.value,
                ),
            )
        except Exception:
            # Anything else (a full disk, an unreadable repository) is recorded too, and the
            # loop goes on to the next source; a cancellation is no Exception and passes.
            failure = FetchFailure.OTHER
            _logger.exception(
                "Mirror fetch failed unexpectedly", extra=log_fields(repository=str(source_id))
            )
        else:
            return _Ended.SETTINGS_CHANGED if fetched is None else _Ended.PUBLISHED
        times = 0 if before is None else before.times
        if failure is not FetchFailure.STORAGE_LOW:
            times += 1
        return _Failing(failure, mirror, at=self._now(), times=times, room_bytes=room)

    def _queue(self, source_id: CollectionId, asked: frozenset[str] | set[str]) -> None:
        self._queued[source_id] = self._queued.get(source_id, frozenset()) | asked

    def _failing_with(self, source_id: CollectionId, mirror: MirrorIn | None) -> _Failing | None:
        """The source's last failure, if it was with these settings."""
        failing = self._failed.get(source_id)
        return failing if failing is not None and failing.mirror == mirror else None

    def _due(self, source_id: CollectionId, state: HostState) -> bool:
        """Whether the mirror's interval has passed, backed off after failures."""
        mirror = state.mirror_in
        if mirror is None or mirror.interval_seconds is None:
            return False
        failing = self._failing_with(source_id, mirror)
        if failing is not None:
            doubled = mirror.interval_seconds << min(failing.times, 32)
            wait = min(doubled, MAXIMUM_BACK_OFF_SECONDS)
            return (self._now() - failing.at).total_seconds() >= wait
        if state.last_fetched_at is None:
            return True
        return (self._now() - state.last_fetched_at).total_seconds() >= mirror.interval_seconds


def failure_of(error: DmwError) -> FetchFailure:
    """Why a fetch failed, from the error that ended it; `other` when nothing names it."""
    reason = error.details.get("reason")
    if isinstance(reason, str) and reason in FetchFailure:
        return FetchFailure(reason)
    return _FAILURES_BY_CODE.get(error.code, FetchFailure.OTHER)
