"""Source updates: a hosted source moved, so its connected corpus is updated by a Workflow
(threads.md, ADR-0022, M3-1; built provisionally, awaiting acceptance of Q-124's host rule).

Module B turns the source's `ref_updated` events into update requests, one per connection
and new commit (`content.source_connections`). Each sweep here:

1. lets B read the new events;
2. starts one Thread per pending request: the connection's Workflow, hosted by the
   connection's host, bound to the corpus's and the project content's latest versions and
   to the new source commit (`source_version`). The Thread's creation key is the
   connection and commit, so a repeated sweep or a restart starts nothing twice;
3. follows the started ones: a saved Thread goes live on the host's connector as soon as
   one is online, and otherwise says that it waits for it; a proposed corpus change set
   from the Thread marks the request proposed; a Workflow that ended without one found
   nothing to change, so the commit counts as imported.

Work that can never go on by itself leaves the sweep once, by what is missing
(`settled_by`). A started request whose Run was removed is withdrawn, so its commit waits
for a person's "Update now" (built provisionally, awaiting acceptance: the orchestrator,
16 Nov). One whose Workflow version, corpus or source commit is gone fails with that
reason, and "Update now" asks for it again; so does one whose host lacks a permission its
Workflow needs (`RunAdmission`), by that permission. Anything else waits and is tried again at the
next sweep, like a start still going on, a host offline or a removed project's request
(F121); the log says why once per request, until the reason changes. A server's first
sweep settles the requests it holds already the same way.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.git_host import RequestProgress, UpdateFailure, UpdateRequestState
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.kernel.structured_logging import log_fields
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.ports import RunPermission

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping

    from dmw.content import ContentModule
    from dmw.content.public.git_host import SourceConnection, UpdateRequest
    from dmw.kernel.ids import CollectionId, ProjectId
    from dmw.kernel.refs import GitObjectId
    from dmw.threads.ports import RemovedProjects
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.presence import ConnectorPresence
    from dmw.threads.services.turns.runner import Runner
    from dmw.threads.services.turns.runner_parts import LoadedThread

_logger: Final = logging.getLogger(__name__)
_LISTED_CHANGE_SETS: Final = 200
WAITING_FOR_HOST: Final = "Waiting for the host's connector to come online."
_FAILURE_BY_MISSING: Final[Mapping[str, UpdateFailure]] = {
    "workflow": UpdateFailure.WORKFLOW_UNAVAILABLE,
    "item_version": UpdateFailure.WORKFLOW_UNAVAILABLE,
    "version_reference": UpdateFailure.WORKFLOW_UNAVAILABLE,
    "corpus": UpdateFailure.CORPUS_MISSING,
    "source_version": UpdateFailure.SOURCE_COMMIT_MISSING,
}
"""What an update is bound to, by the `resource_kind` its lookup names when it is gone: its
Workflow version (the version, or the project's pins no longer allow it), its corpus, its
source commit."""
_REFUSED_WORKFLOW: Final = frozenset({ErrorCode.ITEM_RETIRED, ErrorCode.ITEM_WITHDRAWN})
"""A Workflow whose item may start no new work (PG-6)."""

type _RequestKey = tuple[str, GitObjectId]


def creation_key(connection: SourceConnection, request: UpdateRequest) -> str:
    """The connection and commit; a request asked again after a failure still names the
    Thread before (`request_update`), so its new start has a key of its own."""
    key = f"source-update:{connection.connection_id}:{request.new_commit}"
    return key if request.thread is None else f"{key}:after:{request.thread}"


@dataclass(frozen=True, slots=True)
class Settled:
    """Work that can never go on by itself: its request is withdrawn (`failure` None: its
    Run was removed) or failed for `failure`."""

    resource_kind: str
    failure: UpdateFailure | None


def settled_by(error: DmwError, *, started: bool) -> Settled | None:
    """How the error settles a request, by what is missing; `None`: the request waits."""
    if error.code in _REFUSED_WORKFLOW:
        return Settled("process_item", UpdateFailure.WORKFLOW_UNAVAILABLE)
    details = error.details or {}
    if error.code is ErrorCode.PERMISSION_DENIED:
        action = details.get("action")
        lacked = next((need for need in RunPermission if need.value == action), None)
        return None if lacked is None else Settled("permission", _host_lacks(lacked))
    kind = details.get("resource_kind")
    if error.code is not ErrorCode.RESOURCE_NOT_FOUND or not isinstance(kind, str):
        return None
    if kind == "thread":  # a record without its first entry is a start still going on
        removed = started and details.get("starting") is not True
        return Settled(kind, None) if removed else None
    failure = _FAILURE_BY_MISSING.get(kind)
    return None if failure is None else Settled(kind, failure)


def _host_lacks(permission: RunPermission) -> UpdateFailure:
    """A start refused because the connection's host lacks what its Workflow needs, by name."""
    match permission:
        case RunPermission.MAKE_RELEASE:
            return UpdateFailure.HOST_MAY_NOT_RELEASE


@final
class SourceUpdates:
    __slots__ = (
        "_content",
        "_hosting",
        "_presence",
        "_removed_projects",
        "_runner",
        "_starts",
        "_waits",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        *,
        content: ContentModule,
        starts: ThreadStarts,
        hosting: Hosting,
        runner: Runner,
        presence: ConnectorPresence,
        removed_projects: RemovedProjects | None = None,
    ) -> None:
        self._content = content
        self._starts = starts
        self._hosting = hosting
        self._runner = runner
        self._presence = presence
        self._removed_projects = removed_projects
        self._waits: dict[_RequestKey, tuple[str, str | None]] = {}
        """Each waiting request's last logged reason, so the log says it once."""

    async def sweep(self) -> None:
        """One round; work that can never go on settles (`settled_by`), other failures are
        tried again next round."""
        connections = self._content.source_connections
        await connections.process_all()
        for connection, request in await connections.all_pending():
            await self._guarded(self._start, connection, request)
        for connection, request in await connections.all_started():
            await self._guarded(self._follow, connection, request)

    async def start_now(
        self, source_id: CollectionId, connection_id: str, commit: GitObjectId
    ) -> UpdateRequest | None:
        """The import Run of an upload's `commit`, made now rather than at the next sweep, so
        the upload's answer names it instead of the web app guessing it (M2-2). The sweep's own
        start, under the same creation key, so neither makes a second Run; the sweep's next
        round attaches and advances it, so the answer does not wait for the import. The
        request as it stands then: started with its Thread, failed with why, or still pending,
        which the next sweep takes up; `None` if there is no such request."""
        connections = self._content.source_connections
        await connections.process_events(source_id)
        for connection, request in await connections.pending(source_id):
            if connection.connection_id == connection_id and request.new_commit == commit:
                await self._guarded(self._begin, connection, request)
        for view in await connections.views(source_id):
            if view.connection.connection_id == connection_id:
                return next((r for r in view.connection.requests if r.new_commit == commit), None)
        return None

    async def _start(self, connection: SourceConnection, request: UpdateRequest) -> None:
        thread = await self._begin(connection, request)
        if thread is not None:
            await self._follow(connection, request, thread_id=thread)

    async def _begin(self, connection: SourceConnection, request: UpdateRequest) -> ThreadId | None:
        """The request's Run, made or resumed, and the request marked started with it; `None`
        while the source's project is removed."""
        content = self._content
        source = await content.hosting.describe(connection.source_id)
        # A deleted project's request waits, pending, for a restore (F121).
        removed = self._removed_projects
        if removed is not None and await removed.is_removed(source.project_id):
            return None
        key = creation_key(connection, request)
        # A start cut off before its request said so is the Run it made, as it was meant,
        # whatever the corpus or the project content did since.
        loaded = await self._starts.resume(connection.host, key) or await self._new_run(
            connection, request, source.project_id, key
        )
        await connections_mark(
            content,
            connection,
            RequestProgress(
                request.new_commit,
                UpdateRequestState.STARTED,
                thread=str(loaded.thread.thread_id),
                detail=None,
            ),
        )
        return loaded.thread.thread_id

    async def _new_run(
        self, connection: SourceConnection, request: UpdateRequest, project_id: ProjectId, key: str
    ) -> LoadedThread:
        content = self._content
        corpus = await content.corpora.corpus_overview(connection.corpus_id)
        title = f"Update {corpus.record.name} to {str(request.new_commit)[:12]}"
        content_version = await content.project_content.latest_version(project_id)
        return await self._starts.start(
            project_id=project_id,
            title=title,
            workflow=VersionRef.parse(connection.workflow),
            bindings=ThreadBindings(
                content_version=str(content_version),
                corpus_version=str(corpus.latest_version),
                subject=None,
                source_version=str(
                    CollectionVersionRef(
                        collection_id=connection.source_id, commit=request.new_commit
                    )
                ),
            ),
            settings=None,
            actor=connection.host,
            client_key=key,
        )

    async def _follow(
        self,
        connection: SourceConnection,
        request: UpdateRequest,
        *,
        thread_id: ThreadId | None = None,
    ) -> None:
        thread = thread_id or (ThreadId.parse(request.thread) if request.thread else None)
        if thread is None:
            return
        proposed = await self._proposal_of(connection, thread)
        if proposed is not None:
            await connections_mark(
                self._content,
                connection,
                RequestProgress(request.new_commit, UpdateRequestState.PROPOSED, detail=proposed),
            )
            return
        loaded = await self._runner.load(thread)
        view = loaded.view
        if view.workflow_completed:
            # The converted documents equal the corpus: there was nothing to change.
            await self._content.source_connections.imported(
                connection.source_id, connection.connection_id, request.new_commit
            )
            return
        if view.state is not ThreadState.SAVED:
            return
        online = self._presence.online_of(connection.host)
        if not online:
            if request.detail != WAITING_FOR_HOST:
                await connections_mark(
                    self._content,
                    connection,
                    RequestProgress(
                        request.new_commit, UpdateRequestState.STARTED, detail=WAITING_FOR_HOST
                    ),
                )
            return
        await self._hosting.attach(thread, online[0].connector_id, connection.host)
        await connections_mark(
            self._content,
            connection,
            RequestProgress(request.new_commit, UpdateRequestState.STARTED, detail=None),
        )

    async def _proposal_of(self, connection: SourceConnection, thread: ThreadId) -> str | None:
        """The corpus change set the Thread proposed for the connection's corpus, if any."""
        source = await self._content.hosting.describe(connection.source_id)
        for record in await self._content.corpus_change_sets.list_for_project(
            source.project_id, state=None, limit=_LISTED_CHANGE_SETS
        ):
            if record.collection_id != connection.corpus_id or record.origin is None:
                continue
            if record.state is ChangeSetState.SCRAPPED:
                continue
            if any(entry.thread_id == thread for entry in record.origin.thread_entries):
                return str(record.change_set_id)
        return None

    async def _guarded(
        self,
        work: Callable[[SourceConnection, UpdateRequest], Awaitable[object]],
        connection: SourceConnection,
        request: UpdateRequest,
    ) -> None:
        key = (connection.connection_id, request.new_commit)
        try:
            await work(connection, request)
        except DmwError as error:
            settled = settled_by(error, started=request.state is UpdateRequestState.STARTED)
            if settled is None:
                self._wait(key, error)
                return
            self._waits.pop(key, None)
            await self._settle(connection, request, settled)
        else:
            self._waits.pop(key, None)

    def _wait(self, key: _RequestKey, error: DmwError) -> None:
        """Log why the request waits, once until its reason changes."""
        kind = (error.details or {}).get("resource_kind")
        reason = (error.code.identifier, kind if isinstance(kind, str) else None)
        if self._waits.get(key) == reason:
            return
        self._waits[key] = reason
        _logger.warning(
            "A source update could not go on; the next sweeps try again",
            extra=log_fields(
                connection_id=key[0],
                commit=str(key[1]),
                error_code=reason[0],
                resource_kind=reason[1],
            ),
        )

    async def _settle(
        self, connection: SourceConnection, request: UpdateRequest, settled: Settled
    ) -> None:
        connection_id, commit = connection.connection_id, request.new_commit
        if settled.failure is None:
            await self._content.source_connections.withdraw(
                connection.source_id, connection_id, commit
            )
            _logger.info(
                "A source update's Run is gone; its request is withdrawn",
                extra=log_fields(
                    connection_id=connection_id,
                    commit=str(commit),
                    outcome="withdrawn",
                    resource_kind=settled.resource_kind,
                ),
            )
            return
        reason = settled.failure.value
        # A pending request may have made its Run before the failure (a start cut off, then
        # resumed): the request names it, so that "Update now" starts a new one.
        made = (
            await self._starts.made_by(connection.host, creation_key(connection, request))
            if request.state is UpdateRequestState.PENDING
            else None
        )
        await connections_mark(
            self._content,
            connection,
            RequestProgress(
                commit,
                UpdateRequestState.FAILED,
                thread=None if made is None else str(made),
                detail=reason,
            ),
        )
        _logger.warning(
            "A source update can never go on by itself; it failed",
            extra=log_fields(
                connection_id=connection_id,
                commit=str(commit),
                outcome="failed",
                reason=reason,
                resource_kind=settled.resource_kind,
            ),
        )


async def connections_mark(
    content: ContentModule, connection: SourceConnection, progress: RequestProgress
) -> None:
    await content.source_connections.mark(connection.source_id, connection.connection_id, progress)
