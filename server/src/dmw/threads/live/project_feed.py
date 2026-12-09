"""Project-wide live updates of the Thread list (Q-62).

A browser that follows a project first gets the project's list (`thread_list`), then the
new list line of each Thread that is started, forked or changes (`thread_listed`), and the
removal of each it listed (`thread_unlisted`). A reconnect is the same subscription, so the
list comes again and nothing is missed.

Each project's sends are serialised, and each line is read from the database inside that
order, so a later message never carries an older line than an earlier one. A line equal
to the one last sent on a connection is not sent again. Each connection gets only the Runs its
person reads (`RunVisibility`); a line it was sent once stays readable, as the socket's recheck
closes a connection whose person stopped reading one. A person's placements changing
(`thread_placements_changed`) goes to that person's connections only, in the same order.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.keyed_locks import KeyedLocks
from dmw.threads.live.messages import (
    ThreadListedMessage,
    ThreadListMessage,
    ThreadPlacementsChangedMessage,
    ThreadUnlistedMessage,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.threads.live.hub import LiveConnection
    from dmw.threads.live.messages import LiveModel
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.thread_reads.reads import ThreadReads

type LiveSender = Callable[[LiveConnection, LiveModel], None]
"""Queues a message for a browser and returns at once (`LiveHub._send`)."""


@final
class ProjectFeed:
    __slots__ = ("_locks", "_reads", "_send")

    def __init__(self, reads: ThreadReads, send: LiveSender) -> None:
        self._reads = reads
        self._send = send
        self._locks = KeyedLocks()

    async def subscribe(
        self, connection: LiveConnection, project_id: ProjectId, limit: int
    ) -> None:
        """Send the project's list, then keep it current. The API checked that the user
        may read the project."""
        async with self._locks.held(project_id):
            listings = await self._reads.list_threads(
                project_id, reader=connection.user_id, limit=limit
            )
            connection.projects[project_id] = {listing.thread_id: listing for listing in listings}
            self._send(
                connection,
                ThreadListMessage(type="thread_list", project_id=str(project_id), threads=listings),
            )

    @staticmethod
    def unsubscribe(connection: LiveConnection, project_id: ProjectId) -> None:
        connection.projects.pop(project_id, None)

    async def thread_changed(
        self, connections: Sequence[LiveConnection], thread_id: ThreadId, project_id: ProjectId
    ) -> None:
        """Push the Thread's line to every connection following its project; once it is gone,
        tell each connection that listed it, once."""
        if not any(project_id in connection.projects for connection in connections):
            return
        async with self._locks.held(project_id):
            listing = await self._reads.listing(thread_id)
            if listing is None:
                self._unlisted(connections, thread_id, project_id)
                return
            record: ThreadRecord | None = None
            for connection in connections:
                sent = connection.projects.get(project_id)
                if sent is None or sent.get(listing.thread_id) == listing:
                    continue
                if listing.thread_id not in sent:
                    if record is None:
                        record = await self._reads.record(thread_id)
                    if not await self._reads.visibility.sees(connection.user_id, record):
                        continue
                sent[listing.thread_id] = listing
                self._send(
                    connection,
                    ThreadListedMessage(
                        type="thread_listed", project_id=str(project_id), thread=listing
                    ),
                )

    def _unlisted(
        self, connections: Sequence[LiveConnection], thread_id: ThreadId, project_id: ProjectId
    ) -> None:
        for connection in connections:
            sent = connection.projects.get(project_id)
            if sent is None or sent.pop(str(thread_id), None) is None:
                continue
            self._send(
                connection,
                ThreadUnlistedMessage(
                    type="thread_unlisted", project_id=str(project_id), thread_id=str(thread_id)
                ),
            )

    async def placements_changed(
        self,
        connections: Sequence[LiveConnection],
        project_id: ProjectId,
        user_ids: Sequence[UserId],
    ) -> None:
        """Tell these people's connections following the project that their placements moved."""
        people = set(user_ids)
        async with self._locks.held(project_id):
            for connection in connections:
                if connection.user_id in people and project_id in connection.projects:
                    self._send(
                        connection,
                        ThreadPlacementsChangedMessage(
                            type="thread_placements_changed", project_id=str(project_id)
                        ),
                    )
