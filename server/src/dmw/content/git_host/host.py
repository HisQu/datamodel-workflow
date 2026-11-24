"""`GitRepositoryHost`: DMW's Git host over `VersionStore` and the collection records.

Module B is the only writer of refs. Whatever the transport delivers (Git objects over
smart HTTP) is published here, after the push policy and the object checks, through the
same compare-and-swap that merges use. Built provisionally, awaiting acceptance (ADR-0022).
"""

from __future__ import annotations

import asyncio
import logging
import shutil
from collections import deque
from dataclasses import replace
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind, CollectionRecord
from dmw.content.git_host import intake
from dmw.content.git_host.intake import HEADS
from dmw.content.git_host.mirror import (
    check_mirror_settings,
    publish_tracked_branches,
    read_host_state,
    write_host_state,
)
from dmw.content.git_host.model import (
    MirrorFetchResult,
    PushResult,
    PushVerdict,
    RefOrigin,
    RefOutcome,
    RefUpdateRequest,
)
from dmw.content.git_host.push_policy import decide_push
from dmw.content.git_host.quarantine import admit_quarantine
from dmw.content.git_host.ref_events import RefEventContext, ref_event_context
from dmw.content.git_host.uploads import publish_upload, publish_upload_archive
from dmw.content.git_host.upstream_fetch import fetch_upstream
from dmw.content.versioning.ports import (
    ReferenceName,
    ReferenceUpdate,
    UnreadableReferencesError,
)
from dmw.content.versioning.repository_layout import branch_reference, repository_directory
from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence
    from datetime import datetime
    from pathlib import Path

    from dmw.content.git_host.model import (
        MirrorIn,
        Pusher,
        RefUpdated,
        TransferRecord,
    )
    from dmw.content.git_host.ports import UpstreamCredentials
    from dmw.content.git_host.ref_events import RefEventLogs
    from dmw.content.git_host.uploads import UploadedFile, UploadManifest
    from dmw.content.git_host.upstream_git import FetchLimits
    from dmw.content.persistence.ports import ContentRecords
    from dmw.content.versioning.ports import (
        CommitDescription,
        VersionStore,
        VersionStoreProvider,
    )
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

_HOSTED_KINDS: Final = frozenset({CollectionKind.SOURCE, CollectionKind.WORKSPACE})
MAXIMUM_NAME_LENGTH: Final = 200
_MAXIMUM_TRANSFER_RECORDS: Final = 2000

_logger: Final = logging.getLogger(__name__)


@final
class GitRepositoryHost:
    __slots__ = (
        "_allow_local_mirrors",
        "_fetch_limits",
        "_locks",
        "_logs",
        "_main_branch_name",
        "_now",
        "_provider",
        "_records",
        "_root_directory",
        "_transfers",
        "_upstream_credentials",
    )

    def __init__(  # noqa: PLR0913 - every dependency is injected by keyword
        self,
        *,
        provider: VersionStoreProvider,
        records: ContentRecords,
        logs: RefEventLogs,
        root_directory: Path,
        main_branch_name: str,
        now: Callable[[], datetime],
        fetch_limits: FetchLimits,
        allow_local_mirrors: bool = False,
        upstream_credentials: UpstreamCredentials | None = None,
    ) -> None:
        self._provider = provider
        self._records = records
        self._logs = logs
        self._root_directory = root_directory
        self._main_branch_name = main_branch_name
        self._now = now
        self._fetch_limits = fetch_limits
        self._allow_local_mirrors = allow_local_mirrors
        self._upstream_credentials = upstream_credentials
        self._locks: dict[CollectionId, asyncio.Lock] = {}
        self._transfers: deque[TransferRecord] = deque(maxlen=_MAXIMUM_TRANSFER_RECORDS)

    @property
    def provider(self) -> VersionStoreProvider:
        return self._provider

    @property
    def root_directory(self) -> Path:
        return self._root_directory

    @property
    def main_branch_name(self) -> str:
        return self._main_branch_name

    def directory_of(self, repository_id: CollectionId) -> Path:
        return repository_directory(self._root_directory, repository_id)

    @property
    def transfers(self) -> deque[TransferRecord]:
        """The latest Git requests with the bytes they moved (bounded, in memory)."""
        return self._transfers

    def write_lock(self, repository_id: CollectionId) -> asyncio.Lock:
        """Held while a push is received and published, so pushes to one repository queue."""
        return self._locks.setdefault(repository_id, asyncio.Lock())

    async def create(
        self,
        *,
        project_id: ProjectId,
        kind: CollectionKind,
        name: str,
        actor: UserId,
        prepare: Callable[[CollectionId], Awaitable[None]] | None = None,
    ) -> CollectionRecord:
        """A new repository. `prepare` writes its state files (mirror, connections) before
        the record exists; if it fails, the repository is removed and nothing was created.
        The record is the commit point (content.md D-18)."""
        if kind not in _HOSTED_KINDS:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The host creates sources and workspaces.",
                details={"field": "kind", "rule": "hosted_kind"},
            )
        if not 1 <= len(name.strip()) <= MAXIMUM_NAME_LENGTH:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"A repository name has 1 to {MAXIMUM_NAME_LENGTH} characters.",
                details={"field": "name", "rule": "length"},
            )
        await self._records.ensure_ready()
        if kind is CollectionKind.WORKSPACE and await self._records.collections.list_for_project(
            project_id, kind
        ):
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "The project already has its workspace.",
                details={"resource_kind": "workspace"},
            )
        repository_id = CollectionId.generate()
        # Git first: a crash before the record leaves an unused repository, never a record
        # without one.
        await asyncio.to_thread(self._provider.create, repository_id)
        if prepare is not None:
            try:
                await prepare(repository_id)
            except BaseException:
                directory = self.directory_of(repository_id)
                await asyncio.to_thread(shutil.rmtree, directory, ignore_errors=True)
                raise
        record = CollectionRecord(
            collection_id=repository_id,
            project_id=project_id,
            kind=kind,
            name=name.strip(),
            created_by=actor,
            created_at=self._now(),
        )
        await self._records.collections.insert(record)
        return record

    async def ensure_workspace(
        self, project_id: ProjectId, actor: UserId
    ) -> tuple[CollectionRecord, bool]:
        """The project's one workspace (SC-2), and whether this call created it. Two first
        callers may race: the second finds the first one's."""
        existing = await self.list_repositories(project_id, CollectionKind.WORKSPACE)
        if existing:
            return existing[0], False
        try:
            created = await self.create(
                project_id=project_id, kind=CollectionKind.WORKSPACE, name="Workspace", actor=actor
            )
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_ALREADY_EXISTS:
                raise
            return (await self.list_repositories(project_id, CollectionKind.WORKSPACE))[0], False
        return created, True

    async def describe(self, repository_id: CollectionId) -> CollectionRecord:
        await self._records.ensure_ready()
        record = await self._records.collections.find(repository_id)
        if record is None or record.kind not in _HOSTED_KINDS | {
            CollectionKind.CORPUS,
            CollectionKind.PROJECT_CONTENT,
        }:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No repository has this ID.",
                details={"resource_kind": "repository", "collection_id": str(repository_id)},
            )
        return record

    async def list_repositories(
        self, project_id: ProjectId, kind: CollectionKind
    ) -> list[CollectionRecord]:
        await self._records.ensure_ready()
        return await self._records.collections.list_for_project(project_id, kind)

    async def archive(self, repository_id: CollectionId) -> None:
        record = await self.describe(repository_id)
        if record.archived_at is None:
            await self._records.collections.archive(repository_id, self._now())

    async def writable(self, repository_id: CollectionId) -> CollectionRecord:
        """The record, if writes are accepted: `ILLEGAL_STATE_TRANSITION` if archived."""
        record = await self.describe(repository_id)
        if record.archived_at is not None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This repository is archived and accepts no writes.",
                details={"collection_id": str(repository_id)},
            )
        return record

    async def accept_push(
        self, repository_id: CollectionId, pusher: Pusher, updates: Sequence[RefUpdateRequest]
    ) -> PushResult:
        record = await self.writable(repository_id)
        return await asyncio.to_thread(self._publish, record, pusher, updates)

    async def references(self, repository_id: CollectionId) -> dict[str, GitObjectId]:
        await self.describe(repository_id)

        def read() -> dict[str, GitObjectId]:
            store = self._provider.open(repository_id)
            return {str(name): head for name, head in store.list_references(HEADS).items()}

        return await asyncio.to_thread(read)

    async def branch_head(self, repository_id: CollectionId, branch: str) -> GitObjectId | None:
        """The branch's head, read by name: a ref the store cannot read elsewhere in the
        repository does not hide it. `None` if the branch does not exist."""
        await self.describe(repository_id)
        reference = branch_reference(branch)
        return await asyncio.to_thread(
            lambda: self._provider.open(repository_id).read_reference(reference)
        )

    async def configure_mirror(self, repository_id: CollectionId, mirror: MirrorIn | None) -> None:
        """A private upstream's binding stays while the remote stays the same: it was
        consented to for that repository (ADR-0035 D3). Under the write lock, which a fetch
        holds only to publish, so a fetch's publication can't overwrite the change."""
        record = await self.writable(repository_id)
        if record.kind is not CollectionKind.SOURCE:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Only a source follows an upstream.",
                details={"field": "kind", "rule": "source_only"},
            )
        async with self.write_lock(repository_id):
            current = await self.mirror_of(repository_id)
            if (
                mirror is not None
                and mirror.credential_binding is None
                and current is not None
                and current.remote == mirror.remote
            ):
                mirror = replace(mirror, credential_binding=current.credential_binding)
            # Cancelled mid-write, the lock is held until the write ends: a publication
            # waiting for it reads the new settings, never the old ones it would write back.
            await finish_despite_cancellation(self.write_mirror(repository_id, mirror))

    async def write_mirror(self, repository_id: CollectionId, mirror: MirrorIn | None) -> None:
        """Check and store a source's mirror settings, also before its record is written
        (`create`'s `prepare`)."""
        if mirror is not None:
            check_mirror_settings(mirror, allow_local=self._allow_local_mirrors)
            for branch in mirror.branches:
                _branch_reference_or_invalid(branch)
        directory = self.directory_of(repository_id)
        state = read_host_state(directory)
        await asyncio.to_thread(write_host_state, directory, replace(state, mirror_in=mirror))

    async def mirror_of(self, repository_id: CollectionId) -> MirrorIn | None:
        """The upstream the source follows; `None` for one that gets uploads or pushes."""
        await self.describe(repository_id)
        state = await asyncio.to_thread(read_host_state, self.directory_of(repository_id))
        return state.mirror_in

    async def commit_files(
        self,
        repository_id: CollectionId,
        files: Sequence[UploadedFile],
        description: CommitDescription,
    ) -> GitObjectId | None:
        """Make exactly `files` the next commit of the source's `main` (an upload) and
        publish it with origin `api`. `None` if `main` holds these files already."""
        main = await self._writable_source_main(repository_id)
        async with self.write_lock(repository_id):
            return await asyncio.to_thread(
                lambda: publish_upload(self._provider.open(repository_id), main, files, description)
            )

    async def commit_upload_archive(
        self,
        repository_id: CollectionId,
        archive_path: Path,
        manifest: UploadManifest,
        description: CommitDescription,
    ) -> GitObjectId | None:
        """Stream an uncompressed tar on disk straight into Git blobs and commit them as
        the next commit of the source's `main` with origin `api`."""
        main = await self._writable_source_main(repository_id)
        async with self.write_lock(repository_id):
            return await finish_despite_cancellation(
                asyncio.to_thread(
                    lambda: publish_upload_archive(
                        self._provider.open(repository_id),
                        main,
                        archive_path,
                        manifest,
                        description,
                    )
                )
            )

    async def _writable_source_main(self, repository_id: CollectionId) -> ReferenceName:
        record = await self.writable(repository_id)
        if record.kind is not CollectionKind.SOURCE:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Files are uploaded to a source.",
                details={"field": "kind", "rule": "source_only"},
            )
        return _branch_reference_or_invalid(self._main_branch_name)

    async def fetch_mirror(self, repository_id: CollectionId) -> MirrorFetchResult | None:
        """Fetch outside the write lock, then admit and publish under it (`upstream_fetch`;
        a private upstream through module A). `None`: the mirror's settings changed during
        the fetch, so nothing was published; a failure of a remote no longer followed is
        none of the source's. Its job (`mirror_jobs.py`) is the one caller."""
        record = await self.writable(repository_id)
        directory = self.directory_of(repository_id)
        mirror = (await asyncio.to_thread(read_host_state, directory)).mirror_in
        if mirror is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "This repository follows no upstream.",
                details={"field": "mirror_in", "rule": "configured"},
            )
        try:
            return await fetch_upstream(
                directory,
                mirror,
                project_id=record.project_id,
                credentials=self._upstream_credentials,
                limits=self._fetch_limits,
                write_lock=self.write_lock(repository_id),
                unchanged=lambda: self._follows(repository_id, mirror),
                publish=lambda quarantine: self._publish_mirror(repository_id, mirror, quarantine),
            )
        except DmwError:
            if await asyncio.to_thread(self._follows, repository_id, mirror):
                raise
            return None

    async def events_after(
        self, repository_id: CollectionId, cursor: int, limit: int
    ) -> list[RefUpdated]:
        await self.describe(repository_id)

        def read() -> list[RefUpdated]:
            store = self._provider.open(repository_id)
            log = self._logs.log_for(repository_id, self.directory_of(repository_id))
            try:
                current = store.list_references("refs/")
            except UnreadableReferencesError as error:
                # Recorded events stay deliverable; reconciling waits until every ref reads,
                # so the log never records a deletion of a ref it merely could not read.
                _logger.warning(
                    "Ref events not reconciled: the store cannot read every ref",
                    extra=log_fields(
                        repository=str(repository_id),
                        unreadable_references=list(error.references),
                    ),
                )
            else:
                log.reconcile({str(name): head for name, head in current.items()})
            return log.read_after(cursor, limit)

        return await asyncio.to_thread(read)

    def _publish(
        self, record: CollectionRecord, pusher: Pusher, requests: Sequence[RefUpdateRequest]
    ) -> PushResult:
        store = self._provider.open(record.collection_id)
        outcomes: list[RefOutcome] = []
        moves: list[ReferenceUpdate] = []
        for request in requests:
            rule = decide_push(record.kind, self._main_branch_name, pusher, request)
            reason = rule.reason
            if rule.verdict is not PushVerdict.REFUSED and rule.published_ref is not None:
                reason = _object_problem(
                    store, request, require_fast_forward=rule.require_fast_forward
                )
            if reason is not None or rule.published_ref is None:
                outcomes.append(
                    RefOutcome(request, PushVerdict.REFUSED, None, reason or "Refused.")
                )
                continue
            expected = (
                request.expected
                if rule.verdict is PushVerdict.ACCEPTED
                else store.read_reference(rule.published_ref)
            )
            moves.append(ReferenceUpdate(rule.published_ref, expected, request.new))
            outcomes.append(RefOutcome(request, rule.verdict, rule.published_ref, None))
        if moves:
            context = RefEventContext(actor=pusher.user_id, origin=RefOrigin.PUSH)
            with ref_event_context(context):
                store.update_references(moves)
        return PushResult(tuple(outcomes))

    def _follows(self, repository_id: CollectionId, fetched: MirrorIn) -> bool:
        """Under the write lock: whether the source still follows the remote, branches and
        binding that were fetched."""
        current = read_host_state(self.directory_of(repository_id)).mirror_in
        return current is not None and (
            current.remote,
            current.branches,
            current.credential_binding,
        ) == (fetched.remote, fetched.branches, fetched.credential_binding)

    def _publish_mirror(
        self, repository_id: CollectionId, fetched: MirrorIn, quarantine: Path
    ) -> MirrorFetchResult:
        """Under the write lock, after `_follows`: against the refs and settings as they are
        now. A settings change or a push made during the fetch stays."""
        directory = self.directory_of(repository_id)
        state = read_host_state(directory)
        admit_quarantine(directory, quarantine, fetched.branches)
        result = publish_tracked_branches(
            self._provider.open(repository_id),
            {branch: _branch_reference_or_invalid(branch) for branch in fetched.branches},
        )
        write_host_state(directory, replace(state, last_fetched_at=self._now()))
        return result

    def unstorable_references(
        self, repository_id: CollectionId, published: Mapping[ReferenceName, ReferenceName]
    ) -> dict[str, str]:
        return intake.unstorable_references(self._provider.open(repository_id), published)

    def received_updates(
        self, repository_id: CollectionId, pushed: Sequence[RefUpdateRequest]
    ) -> list[RefUpdateRequest]:
        return intake.received_updates(self._provider.open(repository_id), pushed)

    def reset_intake(self, repository_id: CollectionId) -> None:
        intake.reset_intake(self._provider.open(repository_id))

    def clear_intake(self, repository_id: CollectionId) -> None:
        intake.clear_intake(self._provider.open(repository_id))


def _branch_reference_or_invalid(branch: str) -> ReferenceName:
    try:
        return branch_reference(branch)
    except DmwError as error:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A branch name is made of plain names.",
            details={"field": "branches", "rule": "branch_names"},
            cause=error,
        ) from error


def _object_problem(
    store: VersionStore, request: RefUpdateRequest, *, require_fast_forward: bool
) -> str | None:
    """Why the pushed head cannot be published, or `None`."""
    if request.new is None:
        return None if request.expected is not None else "There is nothing to delete."
    if store.commit_summary(request.new) is None:
        return "The pushed commit was not received."
    if (
        require_fast_forward
        and request.expected is not None
        and store.merge_base(request.expected, request.new) != request.expected
    ):
        return "This push is not a fast-forward of the branch."
    return None
