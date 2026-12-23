"""The Git adapter's `HostHarness` for the conformance checks, and fixtures other tests of
DMW's Git host share. All data is fictional."""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from dmw.content.domain.collections import CollectionRecord
from dmw.content.git_host.host import GitRepositoryHost
from dmw.content.git_host.mirror_jobs import MirrorJobs
from dmw.content.git_host.ref_events import RefEventLogs
from dmw.content.git_host.source_connections import SourceConnectionService
from dmw.content.git_host.upload_admission import UploadLimits
from dmw.content.git_host.upstream_git import FetchLimits
from dmw.content.versioning.ports import (
    CommitDescription,
    NewCommit,
    ReferenceName,
    ReferenceUpdate,
    RepositoryPath,
    WriteFile,
)
from dmw.content.versioning.pygit2_store import Pygit2VersionStoreProvider
from dmw.kernel.ids import CollectionId, UserId
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.support import MAIN_BRANCH_NAME, TEST_COMMITTER
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.domain.collections import CollectionKind
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.data_volume import DataVolume
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import GitObjectId


def commit_files(
    store: VersionStore, parent: GitObjectId | None, files: dict[str, bytes]
) -> GitObjectId:
    """Write a commit with `files` on top of `parent`; no ref points at it."""
    return store.write_commit(
        NewCommit(
            parents=(parent,) if parent is not None else (),
            tree_base=parent,
            changes=tuple(WriteFile(RepositoryPath(path), body) for path, body in files.items()),
            description=CommitDescription(message="Fictional change", author=None),
        )
    )


class GitUpstream:
    """A local bare repository standing for a public upstream."""

    def __init__(self, root: Path) -> None:
        self._provider = _provider(root, None)
        self._id = CollectionId.generate()
        self._store = self._provider.create(self._id)
        self.remote = str(root / f"{self._id}.git")

    def commit(
        self, branch: str, files: dict[str, bytes], *, replace_history: bool = False
    ) -> GitObjectId:
        name = ReferenceName(f"refs/heads/{branch}")
        head = self._store.read_reference(name)
        parent = None if replace_history else head
        commit = commit_files(self._store, parent, files)
        self._store.update_references([ReferenceUpdate(name, head, commit)])
        return commit

    def head(self, branch: str) -> GitObjectId | None:
        return self._store.read_reference(ReferenceName(f"refs/heads/{branch}"))


# Every fetch in these tests is local and quick; a test of the bounds passes its own.
TEST_FETCH_LIMITS = FetchLimits(
    git_executable=shutil.which("git") or "git", deadline_seconds=120, stall_seconds=30
)
# Room for every upload these tests make, and no free-space floor; a test of a bound passes
# its own (`dataclasses.replace`).
TEST_UPLOAD_LIMITS = UploadLimits(
    maximum_bytes=1024 * 1024,
    staging_bytes=2 * 1024 * 1024,
    maximum_active=2,
    receive_deadline_seconds=60,
    maximum_folders=100,
    maximum_path_segments=1000,
)


class GitHostHarness:
    def __init__(
        self,
        tmp_path: Path,
        fetch_limits: FetchLimits = TEST_FETCH_LIMITS,
        volume: DataVolume = ROOMY_DATA_VOLUME,
    ) -> None:
        self._root = tmp_path / "hosted"
        self.records = InMemoryContentRecords()
        self.logs = RefEventLogs(durable=False)
        self.provider = _provider(self._root, self.logs)
        self.host = GitRepositoryHost(
            provider=self.provider,
            records=self.records,
            logs=self.logs,
            root_directory=self._root,
            main_branch_name=MAIN_BRANCH_NAME,
            now=lambda: datetime.now(UTC),
            fetch_limits=fetch_limits,
            volume=volume,
            allow_local_mirrors=True,
        )
        self.jobs: MirrorJobs
        self._tmp_path = tmp_path

    def connections(self) -> SourceConnectionService:
        """A connection service and its mirror jobs (`jobs`), wired as the server wires them;
        a second call is a restart: new jobs, nothing in memory."""
        service: SourceConnectionService
        self.jobs = MirrorJobs(
            self.host,
            lambda: datetime.now(UTC),
            lambda source, asked: service.answer_fetched(source, asked),  # noqa: PLW0108
        )
        service = SourceConnectionService(self.host, self.jobs)
        return service

    def deliver(
        self, repository_id: CollectionId, parent: GitObjectId | None, files: dict[str, bytes]
    ) -> GitObjectId:
        return commit_files(self.provider.open(repository_id), parent, files)

    async def adopt(self, project_id: ProjectId, kind: CollectionKind) -> CollectionId:
        repository_id = CollectionId.generate()
        self.provider.create(repository_id)
        await self.records.collections.insert(
            CollectionRecord(
                collection_id=repository_id,
                project_id=project_id,
                kind=kind,
                name="Adopted",
                created_by=UserId.generate(),
                created_at=datetime.now(UTC),
            )
        )
        return repository_id

    def upstream(self) -> GitUpstream:
        return GitUpstream(self._tmp_path / "upstream")


def _provider(root: Path, logs: RefEventLogs | None) -> Pygit2VersionStoreProvider:
    return Pygit2VersionStoreProvider(
        root_directory=root,
        main_branch_name=MAIN_BRANCH_NAME,
        committer=TEST_COMMITTER,
        synchronise_writes_to_disk=False,
        observer_factory=logs.log_for if logs is not None else None,
    )
