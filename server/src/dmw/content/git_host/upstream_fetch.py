"""One mirror fetch, public or private (SC-23; ADR-0035 D5, D6).

A public upstream is fetched straight into the source's tracking refs, as before. A private
one is fetched with a lease from module A into a **quarantine**: a repository inside the
source's folder that borrows the source's objects (Git alternates), so the fetch stays
incremental while nothing new enters the source's object store. Only while A confirms
that the grant still holds, and keeps it so, are the quarantined objects admitted and the
followed branches published. Otherwise the quarantine is deleted: an object the upstream
sent cannot be read by its ID through DMW's Git host (which allows any object ID in a
want) unless its grant held at publication.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from dmw.content.git_host.mirror import (
    admit_quarantine,
    discard_quarantine,
    fetch_into_quarantine,
    fetch_tracking_refs,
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
        await asyncio.to_thread(fetch_tracking_refs, directory, mirror.remote, mirror.branches)
        return await asyncio.to_thread(publish)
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
    quarantine = await asyncio.to_thread(
        fetch_into_quarantine, directory, mirror.remote, mirror.branches, lease
    )
    try:
        async with credentials.publishing(lease) as granted:
            if not granted:
                raise DmwError(
                    ErrorCode.PERMISSION_DENIED,
                    "The connection of this source no longer grants access; nothing that "
                    "was fetched was kept.",
                    details={"rule": "revoked_during_fetch"},
                )
            await asyncio.to_thread(admit_quarantine, directory, quarantine, mirror.branches)
            return await asyncio.to_thread(publish)
    finally:
        await asyncio.to_thread(discard_quarantine, quarantine)
