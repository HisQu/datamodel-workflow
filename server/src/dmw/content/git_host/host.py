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
from dmw.content.git_host.mirror import (
    MIRROR_TRACKING_PREFIX,
    HostState,
    check_mirror_settings,
    fetch_tracking_refs,
    read_host_state,
    write_host_state,
)
from dmw.content.git_host.model import (
    MirrorFetchResult,
    MirrorStatus,
    PushResult,
    PushVerdict,
    RefOrigin,
    RefOutcome,
    RefUpdateRequest,
)
from dmw.content.git_host.push_policy import decide_push
from dmw.content.git_host.ref_events import RefEventContext, ref_event_context
from dmw.content.git_host.uploads import publish_upload
from dmw.content.versioning.ports import ReferenceName, ReferenceUpdate
from dmw.content.versioning.repository_layout import branch_reference, repository_directory
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence
    from datetime import datetime
    from pathlib import Path

    from dmw.content.git_host.model import MirrorIn, Pusher, RefUpdated, TransferRecord
    from dmw.content.git_host.ref_events import RefEventLogs
    from dmw.content.git_host.uploads import UploadedFile
    from dmw.content.persistence.ports import ContentRecords
    from dmw.content.versioning.ports import (
        CommitDescription,
        VersionStore,
        VersionStoreProvider,
    )
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

INTAKE_NAMESPACE: Final = "q"
"""Pushes land under `refs/namespaces/q/` and are moved by the host, never by Git."""
INTAKE_PREFIX: Final = f"refs/namespaces/{INTAKE_NAMESPACE}/"
_HEADS: Final = "refs/heads/"
_HOSTED_KINDS: Final = frozenset({CollectionKind.SOURCE, CollectionKind.WORKSPACE})
MAXIMUM_NAME_LENGTH: Final = 200
_MAXIMUM_TRANSFER_RECORDS: Final = 2000

_logger: Final = logging.getLogger(__name__)


@final
class GitRepositoryHost:
    __slots__ = (
        "_allow_local_mirrors",
        "_locks",
        "_logs",
        "_main_branch_name",
        "_now",
        "_provider",
        "_records",
        "_root_directory",
        "_transfers",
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
        allow_local_mirrors: bool = False,
    ) -> None:
        self._provider = provider
        self._records = records
        self._logs = logs
        self._root_directory = root_directory
        self._main_branch_name = main_branch_name
        self._now = now
        self._allow_local_mirrors = allow_local_mirrors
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
            return {str(name): head for name, head in store.list_references(_HEADS).items()}

        return await asyncio.to_thread(read)

    async def configure_mirror(self, repository_id: CollectionId, mirror: MirrorIn | None) -> None:
        record = await self.writable(repository_id)
        if record.kind is not CollectionKind.SOURCE:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Only a source follows an upstream.",
                details={"field": "kind", "rule": "source_only"},
            )
        await self.write_mirror(repository_id, mirror)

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
        record = await self.writable(repository_id)
        if record.kind is not CollectionKind.SOURCE:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Files are uploaded to a source.",
                details={"field": "kind", "rule": "source_only"},
            )
        main = _branch_reference_or_invalid(self._main_branch_name)
        async with self.write_lock(repository_id):
            return await asyncio.to_thread(
                lambda: publish_upload(self._provider.open(repository_id), main, files, description)
            )

    async def fetch_mirror(self, repository_id: CollectionId) -> MirrorFetchResult:
        await self.writable(repository_id)
        async with self.write_lock(repository_id):
            return await asyncio.to_thread(self._fetch_mirror, repository_id)

    async def events_after(
        self, repository_id: CollectionId, cursor: int, limit: int
    ) -> list[RefUpdated]:
        await self.describe(repository_id)

        def read() -> list[RefUpdated]:
            store = self._provider.open(repository_id)
            log = self._logs.log_for(repository_id, self.directory_of(repository_id))
            log.reconcile(
                {str(name): head for name, head in store.list_references("refs/").items()}
            )
            return log.read_after(cursor, limit)

        return await asyncio.to_thread(read)

    async def run_due_mirrors(self) -> int:
        """Fetch every mirror whose interval has passed; failures are logged and retried at
        the next call. Returns how many fetches ran."""
        ran = 0
        directories = await asyncio.to_thread(lambda: sorted(self._root_directory.glob("*.git")))
        for directory in directories:
            try:
                repository_id = CollectionId.parse(directory.name.removesuffix(".git"))
                state = read_host_state(directory)
                if not self._is_due(state):
                    continue
                ran += 1
                await self.fetch_mirror(repository_id)
            except DmwError as error:
                _logger.warning(
                    "Mirror fetch failed; trying again later",
                    extra=log_fields(error_code=error.code.identifier, repository=directory.name),
                )
        return ran

    def _is_due(self, state: HostState) -> bool:
        mirror = state.mirror_in
        if mirror is None or mirror.interval_seconds is None:
            return False
        if state.last_fetched_at is None:
            return True
        return (self._now() - state.last_fetched_at).total_seconds() >= mirror.interval_seconds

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

    def _fetch_mirror(self, repository_id: CollectionId) -> MirrorFetchResult:
        directory = self.directory_of(repository_id)
        state = read_host_state(directory)
        if state.mirror_in is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "This repository follows no upstream.",
                details={"field": "mirror_in", "rule": "configured"},
            )
        mirror = state.mirror_in
        fetch_tracking_refs(directory, mirror.remote, mirror.branches)
        store = self._provider.open(repository_id)
        tracked = store.list_references(MIRROR_TRACKING_PREFIX)
        moves: list[ReferenceUpdate] = []
        moved: list[tuple[str, GitObjectId | None, GitObjectId]] = []
        for branch in mirror.branches:
            upstream = tracked.get(ReferenceName(f"{MIRROR_TRACKING_PREFIX}{branch}"))
            if upstream is None:
                continue
            target = _branch_reference_or_invalid(branch)
            current = store.read_reference(target)
            if current == upstream:
                continue
            if current is not None and store.merge_base(current, upstream) != current:
                raise DmwError(
                    ErrorCode.CONTENT_VERSION_CONFLICT,
                    f"The upstream branch '{branch}' no longer continues DMW's copy; "
                    "nothing was changed.",
                    details={"branch": branch},
                )
            moves.append(ReferenceUpdate(target, current, upstream))
            moved.append((branch, current, upstream))
        if moves:
            with ref_event_context(RefEventContext(actor=None, origin=RefOrigin.MIRROR)):
                store.update_references(moves)
        write_host_state(directory, replace(state, last_fetched_at=self._now()))
        return MirrorFetchResult(
            MirrorStatus.FETCHED if moved else MirrorStatus.UNCHANGED, tuple(moved)
        )

    def unstorable_references(
        self, repository_id: CollectionId, published: Mapping[ReferenceName, ReferenceName]
    ) -> dict[str, str]:
        """The pushed refs (mapped to where they would be published) the store cannot hold,
        under the intake namespace or where published, with the reason. Asked before Git
        receives, because Git writes refs the store may refuse. Blocking."""
        store = self._provider.open(repository_id)
        return {
            str(pushed): "The server cannot store a branch under this name."
            for pushed, target in published.items()
            if not (
                store.can_hold_reference(_intake_reference(pushed))
                and store.can_hold_reference(target)
            )
        }

    def received_updates(
        self, repository_id: CollectionId, pushed: Sequence[RefUpdateRequest]
    ) -> list[RefUpdateRequest]:
        """The pushed ref moves Git applied in the intake namespace. Only what the client
        asked for: a ref missing from the intake is never read as a deletion. Blocking."""
        store = self._provider.open(repository_id)
        return [
            request
            for request in pushed
            if store.read_reference(_intake_reference(request.ref)) == request.new
        ]

    def reset_intake(self, repository_id: CollectionId) -> None:
        """Empty the intake namespace, then copy the accepted branches into it, so Git
        advertises them and a client can send a thin pack. Blocking."""
        store = self._provider.open(repository_id)
        self._clear_intake(store)
        store_updates = [
            ReferenceUpdate(_intake_reference(name), None, head)
            for name, head in store.list_references(_HEADS).items()
        ]
        if store_updates:
            store.update_references(store_updates)

    def clear_intake(self, repository_id: CollectionId) -> None:
        self._clear_intake(self._provider.open(repository_id))

    @staticmethod
    def _clear_intake(store: VersionStore) -> None:
        leftovers = [
            ReferenceUpdate(name, head, None)
            for name, head in store.list_references(INTAKE_PREFIX).items()
        ]
        if leftovers:
            store.update_references(leftovers)


def _intake_reference(name: ReferenceName) -> ReferenceName:
    return ReferenceName(f"{INTAKE_PREFIX}{name}")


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
