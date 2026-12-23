"""One read of an upstream repository at one branch, tag or commit, kept by no source (open
work E3: an import of pinned ontology files).

The read uses the mirror's parts: the remote and the ref pass the mirror's checks
(`check_mirror_settings`), `git` fetches the one commit as a child process with the
mirror's deadline and stall limit (`upstream_git.fetch_one_into`), and a private repository
is fetched with a lease from module A (ADR-0035 D5, D6), read only while A keeps the grant:
for the project's binding of it, else from the importing person's own connection, which
stores nothing. The fetch lands in a lone
quarantine beside the repositories (`quarantine.py`), which is deleted on every way out.

A read keeps the data volume's floor as a mirror's fetch does, whoever asks: a Run's import,
its preview or the hourly check. One that ran out of room isn't begun again before the room it
lacked is free; that is kept in memory (PRV-186).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.git_host.mirror import check_mirror_settings
from dmw.content.git_host.model import FetchFailure, MirrorIn
from dmw.content.git_host.quarantine import (
    discard_quarantine,
    files_at,
    lone_quarantine_path,
    make_lone_quarantine,
)
from dmw.content.git_host.upstream_fetch import room_lacked
from dmw.content.git_host.upstream_git import ONE_REF_READ, fetch_one_into
from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.data_volume import StorageLowError
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence
    from pathlib import Path

    from dmw.content.git_host.model import UpstreamLease
    from dmw.content.git_host.ports import UpstreamCredentials
    from dmw.content.git_host.upstream_git import FetchLimits
    from dmw.kernel.data_volume import DataVolume
    from dmw.kernel.ids import ProjectId, UserId

READS_DIRECTORY_NAME: Final = ".upstream-reads"
"""Beside the repositories; no `*.git` name, so nothing that walks them sees it."""


@dataclass(frozen=True, slots=True)
class UpstreamFiles:
    commit: str
    """The full commit the ref named when it was read."""
    files: Mapping[str, bytes]
    """Each asked path that is a file at the commit."""


@final
class UpstreamReads:
    __slots__ = (
        "_allow_local",
        "_credentials",
        "_folder",
        "_lacked",
        "_limits",
        "_maximum_bytes",
        "_volume",
    )

    def __init__(  # noqa: PLR0913 - every dependency is injected by keyword
        self,
        *,
        repositories_root: Path,
        limits: FetchLimits,
        volume: DataVolume,
        credentials: UpstreamCredentials | None,
        maximum_file_bytes: int,
        allow_local: bool = False,
    ) -> None:
        self._folder = repositories_root / READS_DIRECTORY_NAME
        self._limits = limits
        self._volume = volume
        self._lacked: dict[tuple[str, str], int] = {}
        self._credentials = credentials
        self._maximum_bytes = maximum_file_bytes
        self._allow_local = allow_local

    async def read[KeptT](  # noqa: PLR0913 - one read, by keyword
        self,
        *,
        project_id: ProjectId,
        person: UserId | None,
        remote: str,
        ref: str,
        paths: Sequence[str],
        keep: Callable[[UpstreamFiles], Awaitable[KeptT]],
        stop: asyncio.Event | None = None,
    ) -> KeptT:
        """What `keep` makes of `paths` of `remote` at `ref`, for `person`'s import into
        `project_id`. A private repository's files are read, and `keep` runs, only while
        module A keeps the grant, so a revocation waits until what `keep` writes is stored.
        `INVALID_VALUE` for a remote or ref a mirror may not follow, `DEPENDENCY_UNAVAILABLE`
        with a `reason` when the fetch fails, `STORAGE_LOW` without room for it,
        `PERMISSION_DENIED` when module A refuses or withdraws the access. Once `stop` is
        set, no `git` starts (`GitNotStarted`)."""
        check_mirror_settings(
            MirrorIn(remote=remote, branches=(ref,), interval_seconds=None),
            allow_local=self._allow_local,
        )
        self._volume.require_room(self._lacked.get((remote, ref), 0))
        lease = await self._lease(project_id, person, remote)
        if lease is not None:  # a private repository is fetched over https:// only
            check_mirror_settings(
                MirrorIn(
                    remote=remote, branches=(ref,), interval_seconds=None, credential_binding="A"
                ),
                allow_local=self._allow_local,
            )
        quarantine = lone_quarantine_path(self._folder)
        try:
            await _in_worker(lambda: make_lone_quarantine(quarantine))
            try:
                await _fetched(
                    quarantine, remote, ref, lease, self._limits, volume=self._volume, stop=stop
                )
            except StorageLowError as low:
                lacked = partial(room_lacked, low, quarantine, copies=1)
                self._lacked[remote, ref] = await _in_worker(lacked)
                raise
            self._lacked.pop((remote, ref), None)

            async def kept() -> KeptT:
                commit, files = await _in_worker(
                    lambda: files_at(
                        quarantine, ONE_REF_READ, paths, maximum_bytes=self._maximum_bytes
                    )
                )
                return await keep(UpstreamFiles(commit=commit, files=files))

            if lease is None or self._credentials is None:
                return await kept()
            async with self._credentials.publishing(lease) as granted:
                if not granted:
                    raise DmwError(
                        ErrorCode.PERMISSION_DENIED,
                        "The connection no longer grants access to this repository.",
                        details={"rule": "revoked_during_fetch"},
                    )
                return await kept()
        finally:
            await _in_worker(lambda: discard_quarantine(quarantine))

    async def _lease(
        self, project_id: ProjectId, person: UserId | None, remote: str
    ) -> UpstreamLease | None:
        """Module A's credential: by the project's binding of the repository, else from
        `person`'s own connection; `None` for a read without one."""
        if self._credentials is None:
            return None
        binding = await self._credentials.binding_for(project_id=project_id, remote=remote)
        if binding is not None:
            return await self._credentials.lease(
                project_id=project_id, binding=binding, remote=remote
            )
        if person is None:
            return None
        return await self._credentials.lease_for_person(
            person=person, project_id=project_id, remote=remote
        )


async def _fetched(  # noqa: PLR0913 - one read's facts
    quarantine: Path,
    remote: str,
    ref: str,
    lease: UpstreamLease | None,
    limits: FetchLimits,
    *,
    volume: DataVolume,
    stop: asyncio.Event | None,
) -> None:
    """`fetch_one_into`; a repository not found without a credential says what may help."""
    try:
        await fetch_one_into(quarantine, remote, ref, lease, limits, volume=volume, stop=stop)
    except DmwError as error:
        reason = (error.details or {}).get("reason")
        if lease is not None or reason != FetchFailure.NOT_FOUND.value:
            raise
        raise DmwError(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            "The repository has no such branch, tag or commit, or it is private and no GitHub "
            "connection of yours can see it: connect GitHub on your account page, then run "
            "the step again.",
            details={"reason": FetchFailure.NOT_FOUND.value},
        ) from error


async def _in_worker[ResultT](work: Callable[[], ResultT]) -> ResultT:
    """Git work in a worker thread, awaited to its end even when cancelled: the quarantine
    is deleted only once nothing writes to it (as `upstream_fetch` does)."""
    return await finish_despite_cancellation(asyncio.to_thread(work))
