"""One read of an upstream repository at one branch, tag or commit, kept by no source (open
work E3: an import of pinned ontology files; built provisionally 2026-11-26).

The read uses the mirror's parts: the remote and the ref pass the mirror's checks
(`check_mirror_settings`), `git` fetches the one commit as a child process with the
mirror's deadline and stall limit (`upstream_git.fetch_one_into`), and a private repository
is fetched with a lease from module A for the project's binding of it (ADR-0035 D5, D6),
read only while A keeps the grant. The fetch lands in a lone quarantine beside the
repositories (`quarantine.py`), which is deleted on every way out.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.git_host.mirror import check_mirror_settings
from dmw.content.git_host.model import MirrorIn
from dmw.content.git_host.quarantine import discard_quarantine, files_at, lone_quarantine
from dmw.content.git_host.upstream_git import ONE_REF_READ, fetch_one_into
from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from pathlib import Path

    from dmw.content.git_host.ports import UpstreamCredentials
    from dmw.content.git_host.upstream_git import FetchLimits
    from dmw.kernel.ids import ProjectId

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
    __slots__ = ("_allow_local", "_credentials", "_folder", "_limits", "_maximum_bytes")

    def __init__(
        self,
        *,
        repositories_root: Path,
        limits: FetchLimits,
        credentials: UpstreamCredentials | None,
        maximum_file_bytes: int,
        allow_local: bool = False,
    ) -> None:
        self._folder = repositories_root / READS_DIRECTORY_NAME
        self._limits = limits
        self._credentials = credentials
        self._maximum_bytes = maximum_file_bytes
        self._allow_local = allow_local

    async def read(
        self, *, project_id: ProjectId, remote: str, ref: str, paths: Sequence[str]
    ) -> UpstreamFiles:
        """`paths` of `remote` at `ref`. `INVALID_VALUE` for a remote or ref a mirror may not
        follow, `DEPENDENCY_UNAVAILABLE` with a `reason` when the fetch fails,
        `PERMISSION_DENIED` when module A refuses or withdraws the project's access."""
        binding = (
            None
            if self._credentials is None
            else await self._credentials.binding_for(project_id=project_id, remote=remote)
        )
        check_mirror_settings(
            MirrorIn(
                remote=remote, branches=(ref,), interval_seconds=None, credential_binding=binding
            ),
            allow_local=self._allow_local,
        )
        lease = None
        if binding is not None and self._credentials is not None:
            lease = await self._credentials.lease(
                project_id=project_id, binding=binding, remote=remote
            )
        quarantine = await _in_worker(lambda: lone_quarantine(self._folder))
        try:
            await fetch_one_into(quarantine, remote, ref, lease, self._limits)

            def read() -> tuple[str, dict[str, bytes]]:
                return files_at(quarantine, ONE_REF_READ, paths, maximum_bytes=self._maximum_bytes)

            if lease is None or self._credentials is None:
                commit, files = await _in_worker(read)
            else:
                async with self._credentials.publishing(lease) as granted:
                    if not granted:
                        raise DmwError(
                            ErrorCode.PERMISSION_DENIED,
                            "The project's connection no longer grants access to this repository.",
                            details={"rule": "revoked_during_fetch"},
                        )
                    commit, files = await _in_worker(read)
        finally:
            await _in_worker(lambda: discard_quarantine(quarantine))
        return UpstreamFiles(commit=commit, files=files)


async def _in_worker[ResultT](work: Callable[[], ResultT]) -> ResultT:
    """Git work in a worker thread, awaited to its end even when cancelled: the quarantine
    is deleted only once nothing writes to it (as `upstream_fetch` does)."""
    return await finish_despite_cancellation(asyncio.to_thread(work))
