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
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.git_host import RequestProgress, UpdateRequestState
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.kernel.structured_logging import log_fields
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.settings import ThreadBindings

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.content import ContentModule
    from dmw.content.public.git_host import SourceConnection, UpdateRequest
    from dmw.threads.ports import RemovedProjects
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.presence import ConnectorPresence
    from dmw.threads.services.turns.runner import Runner

_logger: Final = logging.getLogger(__name__)
_LISTED_CHANGE_SETS: Final = 200
WAITING_FOR_HOST: Final = "Waiting for the host's connector to come online."


def creation_key(connection: SourceConnection, request: UpdateRequest) -> str:
    return f"source-update:{connection.connection_id}:{request.new_commit}"


@final
class SourceUpdates:
    __slots__ = ("_content", "_hosting", "_presence", "_removed_projects", "_runner", "_starts")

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

    async def sweep(self) -> None:
        """One round; a failure of one request is logged and tried again next round."""
        connections = self._content.source_connections
        await connections.process_all()
        for connection, request in await connections.all_pending():
            await self._guarded(self._start, connection, request)
        for connection, request in await connections.all_started():
            await self._guarded(self._follow, connection, request)

    async def _start(self, connection: SourceConnection, request: UpdateRequest) -> None:
        content = self._content
        source = await content.hosting.describe(connection.source_id)
        # A deleted project's request waits, pending, for a restore (F121).
        removed = self._removed_projects
        if removed is not None and await removed.is_removed(source.project_id):
            return
        corpus = await content.corpora.corpus_overview(connection.corpus_id)
        title = f"Update {corpus.record.name} to {str(request.new_commit)[:12]}"
        content_version = await content.project_content.latest_version(source.project_id)
        try:
            loaded = await self._starts.start(
                project_id=source.project_id,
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
                client_key=creation_key(connection, request),
            )
        except DmwError as error:
            if error.code is not ErrorCode.PERMISSION_DENIED:
                raise
            # The host lacks what the Workflow needs (`RunAdmission`): the request ends, refused,
            # instead of being tried every sweep.
            await connections_mark(
                content,
                connection,
                RequestProgress(
                    request.new_commit, UpdateRequestState.FAILED, detail=error.message
                ),
            )
            return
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
        await self._follow(connection, request, thread_id=loaded.thread.thread_id)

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
        work: Callable[[SourceConnection, UpdateRequest], Awaitable[None]],
        connection: SourceConnection,
        request: UpdateRequest,
    ) -> None:
        try:
            await work(connection, request)
        except DmwError as error:
            _logger.warning(
                "A source update could not go on; the next sweep tries again",
                extra=log_fields(
                    connection_id=connection.connection_id,
                    commit=str(request.new_commit),
                    error_code=error.code.identifier,
                ),
            )


async def connections_mark(
    content: ContentModule, connection: SourceConnection, progress: RequestProgress
) -> None:
    await content.source_connections.mark(connection.source_id, connection.connection_id, progress)
