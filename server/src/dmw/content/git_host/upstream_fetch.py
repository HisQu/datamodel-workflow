"""One mirror fetch, public or private (SC-23; ADR-0035 D5, D6).

A public upstream is fetched straight into the source's tracking refs, as before. A private
one is fetched with a lease from module A into a quarantine (`quarantine.py`). Only while
A confirms that the grant still holds, and keeps it so, are the quarantined objects
admitted and the followed branches published; otherwise the quarantine is deleted, so an
object the upstream sent is never readable by its ID through DMW's Git host unless its
grant held at publication.

Git work runs in worker threads, which a cancellation cannot stop. So each one is awaited
to its end even when the fetch is cancelled: the write lock and A's grant stay held until
the thread is done, and the quarantine is deleted only once nothing writes to it.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from dmw.content.git_host.mirror import fetch_tracking_refs
from dmw.content.git_host.quarantine import (
    admit_quarantine,
    discard_quarantine,
    fill_quarantine,
    new_quarantine,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from dmw.content.git_host.model import MirrorFetchResult, MirrorIn
    from dmw.content.git_host.ports import UpstreamCredentials
    from dmw.kernel.ids import ProjectId


async def fetch_upstream(
    directory: Path,
    mirror: MirrorIn,
    *,
    project_id: ProjectId,
    credentials: UpstreamCredentials | None,
    publish: Callable[[], MirrorFetchResult],
) -> MirrorFetchResult:
    """Fetch `mirror` into the repository at `directory`, then run `publish` (in a worker
    thread). The caller holds the repository's write lock."""
    if mirror.credential_binding is None:
        await _to_the_end(fetch_tracking_refs, directory, mirror.remote, mirror.branches)
        return await _to_the_end(publish)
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
    quarantine = await _to_the_end(new_quarantine, directory)
    try:
        await _to_the_end(
            fill_quarantine, directory, quarantine, mirror.remote, mirror.branches, lease
        )
        async with credentials.publishing(lease) as granted:
            if not granted:
                raise DmwError(
                    ErrorCode.PERMISSION_DENIED,
                    "The connection of this source no longer grants access; nothing that "
                    "was fetched was kept.",
                    details={"rule": "revoked_during_fetch"},
                )
            await _to_the_end(admit_quarantine, directory, quarantine, mirror.branches)
            return await _to_the_end(publish)
    finally:
        await _to_the_end(discard_quarantine, quarantine)


async def _to_the_end[ResultT, *ArgumentsT](
    work: Callable[[*ArgumentsT], ResultT], *arguments: *ArgumentsT
) -> ResultT:
    """`asyncio.to_thread`, awaited to the thread's end even if the caller is cancelled
    meanwhile; the cancellation is raised afterwards."""
    thread = asyncio.ensure_future(asyncio.to_thread(work, *arguments))
    try:
        return await asyncio.shield(thread)
    except asyncio.CancelledError:
        while not thread.done():
            try:
                await asyncio.wait({thread})
            except asyncio.CancelledError:
                continue
        raise
