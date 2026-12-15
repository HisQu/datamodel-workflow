"""Imports into a corpus from a hosted source, all or none (content.md D-18, F4).

Two ways in, one result: a hosted source connected to the corpus, whose movements the
connection's Workflow imports in update Threads.

- **Cloud:** the source follows a public upstream; it, its mirror and the connection are
  created in one step.
- **Local:** the corpus's **upload source** (a source without a mirror, connected to the
  corpus) receives each uploaded folder as one commit. The first upload creates it with
  its connection, in one step as well.

"One step" is the host's `create`: the mirror and the connection are written into the new
repository before its record, so a failure leaves nothing. Built provisionally, awaiting
acceptance of ADR-0022's Q-124 (a): whoever connects hosts the update Threads.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final
from urllib.parse import urlsplit

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.connection_records import UpdatePolicy
from dmw.content.git_host.host import MAXIMUM_NAME_LENGTH
from dmw.content.git_host.model import MirrorIn
from dmw.content.git_host.upload_admission import DiskHeadroom, publication_bytes
from dmw.content.versioning.ports import CommitDescription
from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence
    from pathlib import Path

    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.git_host.connection_records import ConnectionState, SourceConnection
    from dmw.content.git_host.host import GitRepositoryHost
    from dmw.content.git_host.source_connections import SourceConnectionService
    from dmw.content.git_host.upload_admission import UploadLimits
    from dmw.content.git_host.uploads import UploadedFile, UploadManifest
    from dmw.kernel.data_volume import DataVolume
    from dmw.kernel.ids import CollectionId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

_FALLBACK_SOURCE_NAME: Final = "Source"


@dataclass(frozen=True, slots=True)
class CloudImport:
    """What the Cloud form asks for (web-app.md WA-9)."""

    remote: str
    corpus_id: CollectionId
    policy: UpdatePolicy
    branch: str
    interval_seconds: int | None
    workflow: str
    credential_binding: str | None = None
    """Module A's binding for a private upstream (ADR-0035); `None` for a public one."""


@dataclass(frozen=True, slots=True)
class ImportedSource:
    source: CollectionRecord
    connection: SourceConnection


@dataclass(frozen=True, slots=True)
class SourceUpload:
    imported: ImportedSource
    created_source: bool
    commit: GitObjectId | None
    """`None` if the source held these files already."""
    import_state: ConnectionState | None
    """For files the source held already, how their import stands after this upload: up to
    date only once the corpus holds them; an import that failed or never ran is asked for
    again. `None` for a new commit, whose movement requests its import."""
    requested: GitObjectId | None
    """The commit whose import this upload asked for, read when it asked: the new one, or
    the head the source held already; `None` for a branch without a commit."""


@final
class SourceImports:
    __slots__ = ("_connections", "_disk", "_host", "_upload_limits")

    def __init__(
        self,
        host: GitRepositoryHost,
        connections: SourceConnectionService,
        *,
        upload_limits: UploadLimits,
        volume: DataVolume,
    ) -> None:
        self._host = host
        self._connections = connections
        self._upload_limits = upload_limits
        self._disk = DiskHeadroom(volume)

    @property
    def upload_limits(self) -> UploadLimits:
        return self._upload_limits

    @property
    def disk(self) -> DiskHeadroom:
        """The repositories' disk, which the HTTP layer stages upload bodies on as well."""
        return self._disk

    async def from_cloud(
        self, *, project_id: ProjectId, request: CloudImport, actor: UserId
    ) -> ImportedSource:
        """A hosted source following `request.remote`, its mirror and its connection to the
        corpus, created together. Nothing is fetched yet. Refused below the data volume's
        floor, as an upload is."""
        self._disk.require_room()
        mirror = MirrorIn(
            remote=request.remote,
            branches=(request.branch,),
            interval_seconds=request.interval_seconds,
            credential_binding=request.credential_binding,
        )
        return await self._create(
            project_id=project_id,
            name=source_name_of(request.remote),
            mirror=mirror,
            corpus_id=request.corpus_id,
            policy=request.policy,
            branch=request.branch,
            workflow=request.workflow,
            actor=actor,
        )

    async def upload_source(self, corpus_id: CollectionId) -> ImportedSource | None:
        """The corpus's upload source with its connection, if there is one."""
        corpus = await self._host.describe(corpus_id)
        for source in await self._host.list_repositories(corpus.project_id, CollectionKind.SOURCE):
            if source.archived_at is not None:
                continue
            connection = await self._connections.connection_for(source.collection_id, corpus_id)
            if connection is not None and await self._host.mirror_of(source.collection_id) is None:
                return ImportedSource(source, connection)
        return None

    async def upload(
        self,
        *,
        corpus_id: CollectionId,
        files: Sequence[UploadedFile],
        workflow: str | None,
        actor: UserId,
        authorize: Callable[[ImportedSource | None], Awaitable[None]],
    ) -> SourceUpload:
        """The uploaded folder as the next commit of the corpus's upload source. `authorize`,
        given that source (None: this upload creates it), decides under the corpus's lock
        before anything is written. The first upload creates the source and its `automatic`
        connection with `workflow`: an upload is imported because someone uploaded it.
        Two first uploads at once create one source. Files the source holds already ask for
        their import again, as "Update now" does."""
        source, created = await self._ensure_upload_source(
            corpus_id=corpus_id,
            workflow=workflow,
            actor=actor,
            authorize=authorize,
        )
        description = CommitDescription(message=f"Upload {len(files)} files", author=actor)
        commit = await self._host.commit_files(source.source.collection_id, files, description)
        return await self._finish_upload(source, created=created, commit=commit)

    async def upload_archive(  # noqa: PLR0913 - mirrors upload(), taking a validated archive on disk
        self,
        *,
        corpus_id: CollectionId,
        archive_path: Path,
        manifest: UploadManifest,
        workflow: str | None,
        actor: UserId,
        authorize: Callable[[ImportedSource | None], Awaitable[None]],
    ) -> SourceUpload:
        """Stream a validated uncompressed tar on disk into the corpus's upload source, once
        the repositories' disk keeps its floor after it and every other write promised to
        it; refused, nothing is written."""
        promised = publication_bytes(manifest)
        self._disk.claim(promised)
        try:
            # A first upload's repository is made in a thread a cancellation cannot stop: the
            # claim stays until it and its clean-up have finished.
            source, created = await finish_despite_cancellation(
                self._ensure_upload_source(
                    corpus_id=corpus_id,
                    workflow=workflow,
                    actor=actor,
                    authorize=authorize,
                )
            )
            description = CommitDescription(
                message=f"Upload {len(manifest.entries)} files", author=actor
            )
            commit = await self._host.commit_upload_archive(
                source.source.collection_id, archive_path, manifest, description
            )
        finally:
            self._disk.release(promised)
        return await self._finish_upload(source, created=created, commit=commit)

    async def _ensure_upload_source(
        self,
        *,
        corpus_id: CollectionId,
        workflow: str | None,
        actor: UserId,
        authorize: Callable[[ImportedSource | None], Awaitable[None]],
    ) -> tuple[ImportedSource, bool]:
        async with self._host.write_lock(corpus_id):
            source = await self.upload_source(corpus_id)
            created = source is None
            # Here, not before: access may have changed, or another upload made the source.
            await authorize(source)
            if source is not None and workflow not in {None, source.connection.workflow}:
                # Another upload created the source meanwhile, with another Workflow: the
                # person chose one this upload would not run.
                raise DmwError(
                    ErrorCode.RESOURCE_ALREADY_EXISTS,
                    "This corpus's uploads run another Workflow now. Reload the form.",
                    details={"resource_kind": "upload_source", "field": "workflow"},
                )
            if source is None:
                if workflow is None:
                    raise DmwError(
                        ErrorCode.INVALID_VALUE,
                        "The first upload names the Workflow that imports it.",
                        details={"field": "workflow", "rule": "required"},
                    )
                corpus = await self._host.describe(corpus_id)
                source = await self._create(
                    project_id=corpus.project_id,
                    name=corpus.name,
                    mirror=None,
                    corpus_id=corpus_id,
                    policy=UpdatePolicy.AUTOMATIC,
                    branch=self._host.main_branch_name,
                    workflow=workflow,
                    actor=actor,
                )
        return source, created

    async def _finish_upload(
        self, source: ImportedSource, *, created: bool, commit: GitObjectId | None
    ) -> SourceUpload:
        if commit is not None:
            return SourceUpload(source, created, commit, None, commit)
        # The same files again are a request to import them (issue #224): "already uploaded"
        # must not hide that the corpus lacks them.
        view = await self._connections.request_update(
            source.source.collection_id, source.connection.connection_id
        )
        return SourceUpload(source, created, None, view.state, view.upstream)

    async def _create(  # noqa: PLR0913 - the facts of one imported source, by keyword
        self,
        *,
        project_id: ProjectId,
        name: str,
        mirror: MirrorIn | None,
        corpus_id: CollectionId,
        policy: UpdatePolicy,
        branch: str,
        workflow: str,
        actor: UserId,
    ) -> ImportedSource:
        connections: list[SourceConnection] = []

        async def prepare(source_id: CollectionId) -> None:
            await self._host.write_mirror(source_id, mirror)
            connections.append(
                await self._connections.connect_new_source(
                    source_id=source_id,
                    project_id=project_id,
                    corpus_id=corpus_id,
                    branch=branch,
                    policy=policy,
                    workflow=workflow,
                    host=actor,
                )
            )

        record = await self._host.create(
            project_id=project_id,
            kind=CollectionKind.SOURCE,
            name=name,
            actor=actor,
            prepare=prepare,
        )
        return ImportedSource(record, connections[0])


def source_name_of(remote: str) -> str:
    """A source's name from its upstream's address: the repository's name, such as
    `letters` for `https://example.org/archive/letters.git`."""
    last = urlsplit(remote).path.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git").strip()
    return last[:MAXIMUM_NAME_LENGTH] or _FALLBACK_SOURCE_NAME
