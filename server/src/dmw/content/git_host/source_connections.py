"""Source connections: a hosted source followed by a corpus, and the update requests its
movements cause (M3-1, ADR-0022).

A connection says: this corpus is imported from this branch of this source by this library
Workflow, hosted by this person, and an update starts by itself (`automatic`) or when asked
(`on_demand`). Module B watches the source's `ref_updated` events and keeps one durable
**update request** per connection and new commit. Module C starts the Workflow for each
pending request and reports back; B never starts a Workflow itself. The old commit of a
request is the last merged import's commit, the new one the event's: server facts, not
anything a tool says. A merged import of a source version marks it imported
(`imported_into`), so the next request starts from it.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.connection_records import (
    CONNECTIONS_FILE_NAME,
    ConnectionsFile,
    ConnectionState,
    ConnectionView,
    RequestProgress,
    SourceConnection,
    UpdateFailure,
    UpdatePolicy,
    UpdateRequest,
    UpdateRequestState,
    asked_again,
    find_connection,
    moves_forward,
    read_connections,
    view_of,
    with_connection,
    with_request,
    write_connections,
)
from dmw.content.versioning.repository_layout import branch_reference
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.content.git_host.connection_records import SourceBaseline
    from dmw.content.git_host.host import GitRepositoryHost
    from dmw.content.git_host.mirror_jobs import MirrorJobs
    from dmw.content.git_host.model import RefUpdated
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

__all__ = [
    "ConnectionState",
    "ConnectionView",
    "RequestProgress",
    "SourceConnection",
    "SourceConnectionService",
    "UpdateFailure",
    "UpdatePolicy",
    "UpdateRequest",
    "UpdateRequestState",
]

_EVENT_PAGE: Final = 500
_MAXIMUM_CONNECTIONS: Final = 50
_VERSION_REFERENCE: Final = re.compile(r"^[0-9a-f-]{36}@(?:[0-9a-f]{40}|[0-9a-f]{64})$")


@final
class SourceConnectionService:
    __slots__ = ("_host", "_jobs", "_seed_baseline")

    def __init__(
        self,
        host: GitRepositoryHost,
        jobs: MirrorJobs,
        *,
        seed_baseline: Callable[[CollectionId, CollectionId], Awaitable[SourceBaseline | None]]
        | None = None,
    ) -> None:
        self._host = host
        self._jobs = jobs
        self._seed_baseline = seed_baseline

    async def connect(  # noqa: PLR0913 - the facts of one connection, by keyword
        self,
        *,
        source_id: CollectionId,
        corpus_id: CollectionId,
        branch: str,
        policy: UpdatePolicy,
        workflow: str,
        host: UserId,
    ) -> ConnectionView:
        """Follow `branch` of the source with the corpus (same project, `automatic` by default
        in the API), updated by `workflow` in Threads `host` hosts. What the branch holds
        now needs an import too: it is requested by policy."""
        source = await self._host.writable(source_id)
        if source.kind is not CollectionKind.SOURCE:
            raise _invalid(_Reason.OWN_PROJECT)
        await self._check(source.project_id, corpus_id, workflow, branch)
        async with self._host.write_lock(source_id):
            # Earlier movements concern the connections that exist; this one starts now.
            data, _ = await self._advance(source_id, await self._load(source_id))
            if len(data.connections) >= _MAXIMUM_CONNECTIONS or any(
                c.corpus_id == corpus_id and c.branch == branch for c in data.connections
            ):
                raise DmwError(
                    ErrorCode.RESOURCE_ALREADY_EXISTS,
                    "This corpus follows this branch already.",
                    details={"resource_kind": "source_connection"},
                )
            head = await self._head(source_id, branch)
            baseline = (
                None
                if self._seed_baseline is None
                else await self._seed_baseline(source_id, corpus_id)
            )
            connection = _new_connection(
                source_id=source_id,
                corpus_id=corpus_id,
                branch=branch,
                policy=policy,
                workflow=workflow,
                host=host,
                baseline=baseline,
            )
            connection = (
                replace(connection, available=head)
                if connection.imported_selection is not None
                else self._after_head(connection, None, head)
            )
            await self._store(source_id, replace(data, connections=(*data.connections, connection)))
        return self._view(connection, head)

    async def connect_new_source(  # noqa: PLR0913 - the facts of one connection, by keyword
        self,
        *,
        source_id: CollectionId,
        project_id: ProjectId,
        corpus_id: CollectionId,
        branch: str,
        policy: UpdatePolicy,
        workflow: str,
        host: UserId,
    ) -> SourceConnection:
        """The first connection of a source whose record is not written yet (inside the
        host's `create`, content.md D-18): it has no commits and no events yet, so the
        first movement of `branch` is its first update."""
        await self._check(project_id, corpus_id, workflow, branch)
        connection = _new_connection(
            source_id=source_id,
            corpus_id=corpus_id,
            branch=branch,
            policy=policy,
            workflow=workflow,
            host=host,
            baseline=None,
        )
        await self._store(source_id, ConnectionsFile(0, (connection,)))
        return connection

    async def _check(
        self, project_id: ProjectId, corpus_id: CollectionId, workflow: str, branch: str
    ) -> None:
        corpus = await self._host.describe(corpus_id)
        if corpus.kind is not CollectionKind.CORPUS or corpus.project_id != project_id:
            raise _invalid(_Reason.OWN_PROJECT)
        if _VERSION_REFERENCE.fullmatch(workflow) is None:
            raise _invalid(_Reason.WORKFLOW)
        branch_reference(branch)  # plain branch names only

    async def process_all(self) -> int:
        """`process_events` for every source that has connections; how many requests."""
        return sum([await self.process_events(source_id) for source_id in await self._sources()])

    async def _sources(self) -> list[CollectionId]:
        files = await asyncio.to_thread(
            lambda: sorted(self._host.root_directory.glob(f"*.git/{CONNECTIONS_FILE_NAME}"))
        )
        candidates = [CollectionId.parse(file.parent.name.removesuffix(".git")) for file in files]
        return [source for source in candidates if await self._published(source)]

    async def _published(self, source_id: CollectionId) -> bool:
        """A repository counts once its record exists: one whose creation stopped before the
        record (the host's `create`) holds a connections file nobody may sweep."""
        try:
            await self._host.describe(source_id)
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            return False
        return True

    async def views(self, source_id: CollectionId) -> list[ConnectionView]:
        await self._host.describe(source_id)
        # A fetch that ends during these reads still shows: they may predate what it brought.
        fetching = self._jobs.fetching(source_id)
        data = await self._load(source_id)
        return [
            self._view(
                connection, await self._head(source_id, connection.branch), fetching=fetching
            )
            for connection in data.connections
        ]

    async def request_update(self, source_id: CollectionId, connection_id: str) -> ConnectionView:
        """Ask for the import of the branch's current head (the `on_demand` path, "update
        now", or a retry after a failure). A source that follows an upstream queues its fetch
        job and is answered at once; the job asks for the head it brought.
        Whoever may propose changes may make DMW fetch."""
        if await self._host.mirror_of(source_id) is not None:
            connection = find_connection(await self._load(source_id), connection_id)
            await self._jobs.ask(source_id, connection_id)
            head = await self._head(source_id, connection.branch)
            return self._view(connection, head, fetching=True)  # what was read may predate it
        async with self._host.write_lock(source_id):
            return await self._request_head(source_id, connection_id)

    async def answer_fetched(self, source_id: CollectionId, connection_ids: frozenset[str]) -> None:
        """A fetch job published: ask for the head it brought for each connection that waited
        for it. One whose branch has no commit, or that is gone, asks nothing."""
        async with self._host.write_lock(source_id):
            for connection_id in sorted(connection_ids):
                try:
                    await self._request_head(source_id, connection_id)
                except DmwError as error:
                    if error.code not in {ErrorCode.INVALID_VALUE, ErrorCode.RESOURCE_NOT_FOUND}:
                        raise

    async def _request_head(self, source_id: CollectionId, connection_id: str) -> ConnectionView:
        """Under the write lock. Nothing new is created if the head is imported or has a
        request already; a failed one is asked again: pending, with the Thread it had, so
        that module C starts a new one."""
        data = await self._load(source_id)
        connection = find_connection(data, connection_id)
        head = await self._head(source_id, connection.branch)
        if head is None:
            raise _invalid(_Reason.NO_COMMIT)
        if head == connection.full_baseline:
            return self._view(connection, head)
        updated = with_request(connection, head, connection.full_baseline)
        if updated is connection:
            updated = asked_again(connection, head)
        if updated is not connection:
            await self._store(source_id, with_connection(data, updated))
        return self._view(updated, head)

    async def pending(
        self, source_id: CollectionId
    ) -> list[tuple[SourceConnection, UpdateRequest]]:
        """The requests module C should start a Workflow for, oldest first."""
        data = await self._load(source_id)
        return [
            (connection, request)
            for connection in data.connections
            for request in connection.requests
            if request.state is UpdateRequestState.PENDING
        ]

    async def all_pending(self) -> list[tuple[SourceConnection, UpdateRequest]]:
        """`pending` for every source with connections."""
        found: list[tuple[SourceConnection, UpdateRequest]] = []
        for source_id in await self._sources():
            found += await self.pending(source_id)
        return found

    async def all_started(self) -> list[tuple[SourceConnection, UpdateRequest]]:
        """The requests whose Thread runs, for module C to follow up."""
        found: list[tuple[SourceConnection, UpdateRequest]] = []
        for source_id in await self._sources():
            data = await self._load(source_id)
            found += [
                (connection, request)
                for connection in data.connections
                for request in connection.requests
                if request.state is UpdateRequestState.STARTED
            ]
        return found

    async def connection_for(
        self, source_id: CollectionId, corpus_id: CollectionId
    ) -> SourceConnection | None:
        """The connection by which the corpus follows the source, if any."""
        data = await self._load(source_id)
        return next((c for c in data.connections if c.corpus_id == corpus_id), None)

    async def corpora_fed(self, source_id: CollectionId) -> tuple[CollectionId, ...]:
        """The corpora that follow the source, each once."""
        data = await self._load(source_id)
        return tuple(dict.fromkeys(connection.corpus_id for connection in data.connections))

    async def all_connections(self) -> list[SourceConnection]:
        """Every connection of every source that has any."""
        found: list[SourceConnection] = []
        for source_id in await self._sources():
            found += (await self._load(source_id)).connections
        return found

    async def repin(
        self, source_id: CollectionId, connection_id: str, *, pinned: str, to: str
    ) -> bool:
        """The connection's Workflow becomes `to`, if it still pins `pinned`; whether it moved.
        Its requests stay as they are: a Run started already keeps the version it runs, and
        a request no Run took yet starts on `to`."""
        async with self._host.write_lock(source_id):
            data = await self._load(source_id)
            connection = find_connection(data, connection_id)
            if connection.workflow != pinned:
                return False
            await self._store(source_id, with_connection(data, replace(connection, workflow=to)))
            return True

    async def imported_into(
        self, source_id: CollectionId, corpus_id: CollectionId, source_commit: GitObjectId
    ) -> None:
        """A merged corpus change set imported `source_commit`; nothing if the corpus does
        not follow the source."""
        connection = await self.connection_for(source_id, corpus_id)
        if connection is not None:
            await self.imported(source_id, connection.connection_id, source_commit)

    async def mark(
        self, source_id: CollectionId, connection_id: str, progress: RequestProgress
    ) -> None:
        """Module C reports a request's progress. A request only moves forward."""
        new_commit, state = progress.new_commit, progress.state
        thread, detail = progress.thread, progress.detail
        async with self._host.write_lock(source_id):
            data = await self._load(source_id)
            connection = find_connection(data, connection_id)
            requests = tuple(
                replace(request, state=state, thread=thread or request.thread, detail=detail)
                if request.new_commit == new_commit and moves_forward(request.state, state)
                else request
                for request in connection.requests
            )
            await self._store(
                source_id, with_connection(data, replace(connection, requests=requests))
            )

    async def withdraw(
        self, source_id: CollectionId, connection_id: str, new_commit: GitObjectId
    ) -> None:
        """Module C found the request's Run removed: the request goes, and nothing starts it
        again by itself. A branch head left with no request waits for a person's "Update now"
        (`available`)."""
        async with self._host.write_lock(source_id):
            data = await self._load(source_id)
            connection = find_connection(data, connection_id)
            kept = tuple(r for r in connection.requests if r.new_commit != new_commit)
            if kept == connection.requests:
                return
            head = await self._head(source_id, connection.branch)
            unrequested = head is not None and all(r.new_commit != head for r in kept)
            withdrawn = replace(
                connection,
                requests=kept,
                available=head if unrequested else connection.available,
            )
            await self._store(source_id, with_connection(data, withdrawn))

    async def imported(
        self, source_id: CollectionId, connection_id: str, source_commit: GitObjectId
    ) -> None:
        """A merged import of `source_commit` is now the corpus's last: the next request's
        old commit, and what "imported A" shows."""
        async with self._host.write_lock(source_id):
            data = await self._load(source_id)
            connection = find_connection(data, connection_id)
            kept = tuple(r for r in connection.requests if r.new_commit != source_commit)
            await self._store(
                source_id,
                with_connection(
                    data,
                    replace(
                        connection,
                        last_imported=source_commit,
                        requests=kept,
                        imported_selection=None,
                    ),
                ),
            )

    async def process_events(self, source_id: CollectionId) -> int:
        """Read the source's new `ref_updated` events and create the requests they cause.
        Returns how many requests were created. Repeating a call, or a restart, creates
        none twice: the cursor and the per-commit key both guard it."""
        async with self._host.write_lock(source_id):
            data, created = await self._advance(source_id, await self._load(source_id))
            if created or data.cursor != (await self._load(source_id)).cursor:
                await self._store(source_id, data)
        return created

    async def _advance(
        self, source_id: CollectionId, data: ConnectionsFile
    ) -> tuple[ConnectionsFile, int]:
        """`data` with every event after its cursor applied."""
        created = 0
        while True:
            events = await self._host.events_after(source_id, data.cursor, _EVENT_PAGE)
            connections = data.connections
            for event in events:
                connections, count = self._apply(connections, event)
                created += count
            if events:
                data = ConnectionsFile(events[-1].cursor, connections)
            if len(events) < _EVENT_PAGE:
                return data, created

    def _apply(
        self, connections: tuple[SourceConnection, ...], event: RefUpdated
    ) -> tuple[tuple[SourceConnection, ...], int]:
        created = 0
        updated: list[SourceConnection] = []
        for connection in connections:
            followed = event.ref == str(branch_reference(connection.branch)) and event.new
            after = self._after_head(connection, event.old, event.new) if followed else connection
            created += len(after.requests) - len(connection.requests)
            updated.append(after)
        return tuple(updated), created

    @staticmethod
    def _after_head(
        connection: SourceConnection,
        old: GitObjectId | None,
        head: GitObjectId | None,
    ) -> SourceConnection:
        """The branch moved to `head`. `automatic`: a request. `on_demand`: just note it.
        A movement recorded late (`reconcile`, after a stop) is a movement like any other:
        ignoring it would lose an update (SC-29)."""
        if head is None or head == connection.full_baseline:
            return connection
        if connection.policy is UpdatePolicy.AUTOMATIC:
            return with_request(
                connection,
                head,
                None
                if connection.imported_selection is not None
                else connection.last_imported or old,
            )
        return replace(connection, available=head)

    def _view(
        self, connection: SourceConnection, head: GitObjectId | None, *, fetching: bool = False
    ) -> ConnectionView:
        source = connection.source_id
        fetching = fetching or self._jobs.fetching(source)
        return view_of(connection, head, fetching=fetching, failure=self._jobs.failure(source))

    async def _head(self, source_id: CollectionId, branch: str) -> GitObjectId | None:
        return await self._host.branch_head(source_id, branch)

    async def _load(self, source_id: CollectionId) -> ConnectionsFile:
        return await asyncio.to_thread(read_connections, self._host.directory_of(source_id))

    async def _store(self, source_id: CollectionId, data: ConnectionsFile) -> None:
        await asyncio.to_thread(write_connections, self._host.directory_of(source_id), data)


def _new_connection(  # noqa: PLR0913 - the facts of one connection, by keyword
    *,
    source_id: CollectionId,
    corpus_id: CollectionId,
    branch: str,
    policy: UpdatePolicy,
    workflow: str,
    host: UserId,
    baseline: SourceBaseline | None,
) -> SourceConnection:
    """A connection with no requests yet, starting from a seeded import's baseline if any."""
    return SourceConnection(
        connection_id=str(CollectionId.generate()),
        source_id=source_id,
        corpus_id=corpus_id,
        branch=branch,
        workflow=workflow,
        host=host,
        policy=policy,
        last_imported=None if baseline is None else baseline.commit,
        requests=(),
        available=None,
        imported_selection=None if baseline is None else baseline.selection,
    )


class _Reason(StrEnum):
    OWN_PROJECT = "A corpus follows a source of its own project."
    WORKFLOW = "A connection runs a Workflow version, '<item id>@<blob id>'."
    NO_COMMIT = "The source branch has no commit to import."


def _invalid(reason: _Reason) -> DmwError:
    return DmwError(ErrorCode.INVALID_VALUE, reason.value, details={"field": "connection"})
