"""One mirror fetch, public or private, on one path (SC-23; ADR-0035 D5, D6).

The upstream is fetched into a quarantine (`quarantine.py`) by a `git` child process
(`upstream_git.py`), outside the source's write lock: nothing waits behind the network.
Only then, holding the lock, `publish` admits the quarantine and moves the followed
branches, against the settings and refs as they are then. A private upstream's objects are
admitted only while module A confirms the grant still holds, and keeps it so. A failed or
killed fetch leaves nothing in the source: its quarantine is deleted.

A fetch keeps the data volume's floor (`DataVolume`): it doesn't begin without room, ends
when the floor is reached while it runs, and promises the bytes its admission copies.

Git work in worker threads cannot be stopped by a cancellation, so each one is awaited to
its end even when the fetch is cancelled: the write lock and A's grant stay held until the
thread is done, and the quarantine is deleted only once nothing writes to it.
"""

from __future__ import annotations

import asyncio
import contextlib
from functools import partial
from typing import TYPE_CHECKING, Final

from dmw.content.git_host.quarantine import (
    discard_quarantine,
    new_quarantine,
    prepare_quarantine,
    quarantine_bytes,
)
from dmw.content.git_host.upstream_git import fetch_into
from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.data_volume import StorageLowError
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path

    from dmw.content.git_host.model import MirrorFetchResult, MirrorIn
    from dmw.content.git_host.ports import UpstreamCredentials
    from dmw.content.git_host.upstream_git import FetchLimits
    from dmw.kernel.data_volume import DataVolume
    from dmw.kernel.ids import ProjectId


_MORE_ROOM_BYTES: Final = 1024 * 1024
"""How much more room than its end leaves a fetch that ran out waits for, at least: a disk that
stands as it did then, or nearly, never starts it again."""


def room_lacked(low: StorageLowError, quarantine: Path, *, copies: int) -> int:
    """What a fetch refused with `low` waits for: what it brought, for each of the `copies` it is
    held in, and in any case more than there was then with the quarantine gone. The room is the
    refusal's own: by now another write may have given back what it was promised."""
    brought = quarantine_bytes(quarantine)
    return max(copies * brought, low.room_bytes + brought + _MORE_ROOM_BYTES)


class FetchOutOfRoomError(DmwError):
    """`storage_low` for a fetch that was under way: `needed_bytes` is the room it lacked."""

    def __init__(self, low: DmwError, needed_bytes: int) -> None:
        super().__init__(low.code, low.message, details=low.details, cause=low)
        self.needed_bytes = needed_bytes


@contextlib.asynccontextmanager
async def _quarantine_in(directory: Path) -> AsyncIterator[Path]:
    """A quarantine for one fetch, deleted after it, however it ends. Out of room, the fetch
    says what it needs, for the quarantine and for the source."""
    quarantine = await _to_the_end(new_quarantine, directory)
    try:
        yield quarantine
    except StorageLowError as low:
        lacked = partial(room_lacked, low, quarantine, copies=2)
        raise FetchOutOfRoomError(low, await _to_the_end(lacked)) from low
    finally:
        await _to_the_end(discard_quarantine, quarantine)


async def fetch_upstream(  # noqa: PLR0913 - the fetch's facts, by keyword
    directory: Path,
    mirror: MirrorIn,
    *,
    project_id: ProjectId,
    credentials: UpstreamCredentials | None,
    limits: FetchLimits,
    volume: DataVolume,
    room_bytes: int,
    write_lock: asyncio.Lock,
    unchanged: Callable[[], bool],
    publish: Callable[[Path], MirrorFetchResult],
) -> MirrorFetchResult | None:
    """Fetch `mirror` for the repository at `directory`, then, holding `write_lock`, run
    `publish` with the quarantine (in a worker thread) if the source still follows what was
    fetched (`unchanged`); `None` if not. One fetch of a source runs at a time: its job
    (`mirror_jobs.py`) starts it. `STORAGE_LOW` before anything is asked of the upstream
    unless `volume` has room for `room_bytes`; `FetchOutOfRoomError` once it was under way."""
    volume.require_room(room_bytes)
    lease = None
    if mirror.credential_binding is not None:
        if credentials is None:
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                "This source follows a private repository, and external connections are not "
                "configured on this server.",
                details={"reason": "not_configured"},
            )
        lease = await credentials.lease(
            project_id=project_id, binding=mirror.credential_binding, remote=mirror.remote
        )
    async with _quarantine_in(directory) as quarantine:

        async def admitted() -> MirrorFetchResult:
            copied = await _to_the_end(quarantine_bytes, quarantine)
            volume.claim(copied)
            try:
                return await _to_the_end(publish, quarantine)
            finally:
                volume.release(copied)

        await _to_the_end(prepare_quarantine, directory, quarantine)
        await fetch_into(quarantine, mirror.remote, mirror.branches, lease, limits, volume=volume)
        async with write_lock:
            # The settings first: a remote no longer followed publishes nothing, whatever its
            # grant says, and the asks wait for the next fetch.
            if not await _to_the_end(unchanged):
                return None
            if lease is None or credentials is None:
                return await admitted()
            async with credentials.publishing(lease) as granted:
                if not granted:
                    raise DmwError(
                        ErrorCode.PERMISSION_DENIED,
                        "The connection of this source no longer grants access; nothing "
                        "that was fetched was kept.",
                        details={"rule": "revoked_during_fetch"},
                    )
                return await admitted()


async def _to_the_end[ResultT, *ArgumentsT](
    work: Callable[[*ArgumentsT], ResultT], *arguments: *ArgumentsT
) -> ResultT:
    return await finish_despite_cancellation(asyncio.to_thread(work, *arguments))
