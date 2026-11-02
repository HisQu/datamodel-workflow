"""`ProjectCheckpoints`: the project's own Git as one Git bundle to download (requirements
§11, F6; J-02 (a); Johannes, 2 Nov: "Download only"; ADR-0042, built provisionally, awaiting
acceptance).

Module A has already decided that the caller may read the project's repositories. A
checkpoint reads each repository's refs once, one repository after another; Git objects never
change, so every object a ref names stays readable. One checkpoint is written at a time.
"""

from __future__ import annotations

import asyncio
import contextlib
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.checkpoints.layout import (
    ProjectCheckpoint,
    checkpoint_file_name,
    repository_checkpoint,
)
from dmw.content.git_host.checkpoints.staging import stage_checkpoint, write_bundle
from dmw.content.git_host.scratch_repositories import remove_scratch
from dmw.kernel.background_tasks import finish_despite_cancellation

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from datetime import datetime

    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.git_host.checkpoints.layout import RepositoryCheckpoint
    from dmw.content.git_host.host import GitRepositoryHost
    from dmw.content.versioning.pygit2_store import CommitterIdentity
    from dmw.kernel.ids import ProjectId

STAGING_DIRECTORY_NAME: Final = ".checkpoints"
"""Beside the repositories; no `*.git` name, so nothing that walks them sees it."""
_PREFIX: Final = "checkpoint-"
_STALE_AFTER_SECONDS: Final = 24 * 60 * 60
"""A folder this old belongs to a download that ended without removing it."""
_CHUNK_BYTES: Final = 1 << 20


@dataclass(frozen=True, slots=True)
class CheckpointFile:
    """A written checkpoint, in its own folder, until it has been sent."""

    path: Path
    file_name: str
    size_bytes: int
    _folder: Path = field(repr=False)

    async def stream(self) -> AsyncIterator[bytes]:
        """The file's bytes; its folder is removed once they are sent or sending stops."""
        try:
            handle = await asyncio.to_thread(self.path.open, "rb")
            try:
                while chunk := await asyncio.to_thread(handle.read, _CHUNK_BYTES):
                    yield chunk
            finally:
                handle.close()
        finally:
            self.discard()

    def discard(self) -> None:
        remove_scratch(self._folder)


@final
class ProjectCheckpoints:
    __slots__ = ("_committer", "_git_executable", "_host", "_now", "_slot", "_timeout_seconds")

    def __init__(
        self,
        host: GitRepositoryHost,
        *,
        git_executable: str,
        timeout_seconds: float,
        committer: CommitterIdentity,
        now: Callable[[], datetime],
    ) -> None:
        self._host = host
        self._git_executable = git_executable
        self._timeout_seconds = timeout_seconds
        self._committer = committer
        self._now = now
        self._slot = asyncio.Lock()

    async def take(self, project_id: ProjectId, *, project_name: str) -> ProjectCheckpoint:
        """Every repository of the project, archived ones included, with the refs a
        checkpoint keeps. All or none: a ref a repository cannot read fails it
        (`UnreadableReferencesError`)."""
        taken_at = self._now()
        repositories = [
            await asyncio.to_thread(self._read, record)
            for kind in CollectionKind
            for record in await self._host.list_repositories(project_id, kind)
        ]
        return ProjectCheckpoint(
            project_id=project_id,
            project_name=project_name,
            taken_at=taken_at,
            main_branch_name=self._host.main_branch_name,
            repositories=tuple(repositories),
        )

    async def bundle(self, project_id: ProjectId, *, project_name: str) -> CheckpointFile:
        """The checkpoint as one Git bundle file. Its folder goes on any failure here, and
        with `CheckpointFile.stream` or `discard` after."""
        async with self._slot:
            root = self._host.root_directory / STAGING_DIRECTORY_NAME
            folder = await asyncio.to_thread(_new_folder, root)
            try:
                checkpoint = await self.take(project_id, project_name=project_name)
                staging = folder / "checkpoint.git"
                references = await finish_despite_cancellation(
                    asyncio.to_thread(
                        stage_checkpoint,
                        staging,
                        checkpoint,
                        repositories=[
                            self._host.directory_of(repository.record.collection_id)
                            for repository in checkpoint.repositories
                        ],
                        committer=self._committer,
                    )
                )
                output = folder / checkpoint_file_name(project_name, checkpoint.taken_at)
                await write_bundle(
                    staging,
                    references,
                    output,
                    git_executable=self._git_executable,
                    timeout_seconds=self._timeout_seconds,
                )
                await asyncio.to_thread(remove_scratch, staging)
                size = await asyncio.to_thread(lambda: output.stat().st_size)
            except BaseException:
                await asyncio.to_thread(remove_scratch, folder)
                raise
            return CheckpointFile(output, output.name, size, folder)

    def _read(self, record: CollectionRecord) -> RepositoryCheckpoint:
        store = self._host.provider.open(record.collection_id)
        return repository_checkpoint(record, store.list_references("refs/"))


def _new_folder(root: Path) -> Path:
    """A new folder for one checkpoint, after removing those left behind by downloads that
    ended without removing theirs."""
    root.mkdir(parents=True, exist_ok=True)
    cutoff = time.time() - _STALE_AFTER_SECONDS
    for left in root.glob(f"{_PREFIX}*"):
        # A download that ends meanwhile removes its own folder.
        with contextlib.suppress(FileNotFoundError):
            if left.stat().st_mtime < cutoff:
                remove_scratch(left)
    return Path(tempfile.mkdtemp(prefix=_PREFIX, dir=root))
