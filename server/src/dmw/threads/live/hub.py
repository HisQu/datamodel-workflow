"""The browser live hub (threads.md T-15).

A browser subscribes to a Thread after the last entry number it has. The hub sends the
backfill, then every new entry, always contiguous: for each subscription it remembers the
last number sent, and on `ThreadEntryAppended` reads from the log everything after it up
to the new number. Because numbers have no gaps (T-1), an entry numbered `n` means all
entries before it exist, so events that arrive late or out of order never cause a gap or
a repeat. Deliveries per subscription are serialised.

Progress of running turns is pushed live and kept in memory only (`turn_snapshot` for
late subscribers); the result is the entry. Project subscriptions, for the Thread list,
are served by `ProjectFeed` (Q-62).

No browser holds up the server, as websocket hubs keep a slow client from holding up the rest:
sending only queues a message for its socket, whose one writer sends them in order, at once
while the browser keeps up. A browser further behind than its queue holds is closed; it
connects again and catches up from the last entry it has.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.keyed_locks import KeyedLocks
from dmw.threads.domain.viewer_actions import HostLacking, ViewerPermissions, thread_viewer
from dmw.threads.live.messages import (
    EntriesMessage,
    ResyncRequired,
    ThreadStateMessage,
    ToolCallSnapshot,
    TurnProgressMessage,
    TurnSnapshotMessage,
)
from dmw.threads.live.project_feed import ProjectFeed
from dmw.threads.protocol.progress import (
    MessageDeltaEvent,
    ModelDownloadEvent,
    ToolCallEvent,
    WorkProgressEvent,
)
from dmw.threads.services.thread_reads.facts import thread_facts

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.kernel.action_decisions import AccessRemedy
    from dmw.kernel.config import ThreadsSettings
    from dmw.kernel.ids import ThreadId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.events import (
        ThreadEntryAppended,
        ThreadListingChanged,
        ThreadPlacementChanged,
        ThreadStateChanged,
        TurnProgressed,
    )
    from dmw.threads.live.messages import LiveModel, ThreadListing
    from dmw.threads.ports import PeoplePermissions
    from dmw.threads.services.thread_reads.reads import ThreadOverview, ThreadReads

_logger: Final = logging.getLogger(__name__)


class BrowserSocket(Protocol):
    async def send(self, text: str) -> None: ...

    async def close(self) -> None:
        """End the socket so the browser connects again; never raises."""
        ...


@dataclass(slots=True)
class _Subscription:
    last_sent: int
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


@dataclass(slots=True, eq=False)
class LiveConnection:
    """One browser socket; compared and hashed by identity."""

    socket: BrowserSocket
    user_id: UserId
    subscriptions: dict[ThreadId, _Subscription] = field(default_factory=dict)
    projects: dict[ProjectId, dict[str, ThreadListing]] = field(default_factory=dict)
    """Followed projects, with the list line last sent for each Thread."""
    closed: bool = False
    outbox: deque[str] = field(default_factory=deque)
    """Messages waiting while the socket's writer sends an earlier one."""
    writer: asyncio.Task[None] | None = None
    """The socket's one writer while it has messages to send."""

    @property
    def subscription_count(self) -> int:
        return len(self.subscriptions) + len(self.projects)


@dataclass(slots=True)
class _TurnSnapshot:
    thread_id: ThreadId
    progress_sequence: int = 0
    messages: list[str] = field(default_factory=list)
    tool_calls: dict[str, ToolCallSnapshot] = field(default_factory=dict)
    work: WorkProgressEvent | None = None
    """A tool's latest count of its work."""
    model_download: ModelDownloadEvent | None = None
    """The bytes of the model fetched for a tool run, before its work starts."""


@dataclass(frozen=True, slots=True)
class LivePolicy:
    maximum_backfill_entries: int
    maximum_subscriptions_per_connection: int
    maximum_queued_messages_per_connection: int

    @classmethod
    def of(cls, settings: ThreadsSettings) -> LivePolicy:
        """The `[threads]` settings live updates read."""
        live = settings.live_updates
        return cls(
            maximum_backfill_entries=settings.maximum_backfill_entries,
            maximum_subscriptions_per_connection=live.maximum_subscriptions_per_connection,
            maximum_queued_messages_per_connection=live.maximum_queued_messages_per_connection,
        )


@final
class LiveHub:
    __slots__ = (
        "_connections",
        "_feed",
        "_permissions",
        "_policy",
        "_reads",
        "_snapshots",
        "_state_order",
    )

    def __init__(
        self, reads: ThreadReads, policy: LivePolicy, permissions: PeoplePermissions | None = None
    ) -> None:
        """`permissions`: module A's COMMENT and PROPOSE_CHANGE, which each follower's viewer
        section needs; without it every follower counts as one who may, as placements count them."""
        self._reads = reads
        self._permissions = permissions
        self._policy = policy
        self._connections: set[LiveConnection] = set()
        self._snapshots: dict[str, _TurnSnapshot] = {}
        self._feed = ProjectFeed(reads, self._send)
        self._state_order = KeyedLocks()
        """Per Thread: its state is read and sent to every follower in one order (BA10-01)."""

    def open(self, socket: BrowserSocket, user_id: UserId) -> LiveConnection:
        connection = LiveConnection(socket=socket, user_id=user_id)
        self._connections.add(connection)
        return connection

    def close(self, connection: LiveConnection) -> None:
        connection.closed = True
        connection.outbox.clear()
        self._connections.discard(connection)

    async def subscribe(
        self, connection: LiveConnection, thread_id: ThreadId, after_entry: int
    ) -> None:
        """Send what the browser lacks, then keep it current. The API checked that the
        user may read the Thread."""
        if thread_id not in connection.subscriptions:
            self._require_room(connection)
        subscription = _Subscription(last_sent=after_entry)
        connection.subscriptions[thread_id] = subscription
        async with subscription.lock:
            backlog = await self._backlog(
                thread_id, after=after_entry, limit=self._policy.maximum_backfill_entries + 1
            )
            if len(backlog) > self._policy.maximum_backfill_entries:
                overview = await self._reads.overview(thread_id)
                del connection.subscriptions[thread_id]
                self._send(
                    connection,
                    ResyncRequired(
                        type="resync_required",
                        thread_id=str(thread_id),
                        last_entry_number=overview.loaded.view.last_number,
                    ),
                )
                return
            if backlog:
                self._send_entries(connection, thread_id, subscription, backlog)
        await self._send_state(thread_id, [connection])
        self._send_snapshot(connection, thread_id)

    def unsubscribe(self, connection: LiveConnection, thread_id: ThreadId) -> None:
        connection.subscriptions.pop(thread_id, None)

    async def subscribe_project(
        self, connection: LiveConnection, project_id: ProjectId, limit: int
    ) -> None:
        """Send the project's Thread list, then each changed line. The API checked that
        the user may read the project."""
        if project_id not in connection.projects:
            self._require_room(connection)
        await self._feed.subscribe(connection, project_id, limit)

    def unsubscribe_project(self, connection: LiveConnection, project_id: ProjectId) -> None:
        self._feed.unsubscribe(connection, project_id)

    def _require_room(self, connection: LiveConnection) -> None:
        if connection.subscription_count >= self._policy.maximum_subscriptions_per_connection:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "This socket follows as many Threads and projects as it may.",
                details={"setting": "threads.live_updates.maximum_subscriptions_per_connection"},
            )

    # ------------------------------------------------------------ events

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        caught_up: list[LiveConnection] = []
        for connection in list(self._connections):
            subscription = connection.subscriptions.get(event.thread_id)
            if subscription is None:
                continue
            async with subscription.lock:
                if event.number <= subscription.last_sent:
                    continue
                entries = await self._backlog(
                    event.thread_id,
                    after=subscription.last_sent,
                    limit=event.number - subscription.last_sent,
                )
                self._send_entries(connection, event.thread_id, subscription, entries)
            caught_up.append(connection)
        await self._send_state(event.thread_id, caught_up)
        await self._feed.thread_changed(list(self._connections), event.thread_id, event.project_id)

    async def on_state_changed(self, event: ThreadStateChanged) -> None:
        await self._send_state(
            event.thread_id,
            [
                connection
                for connection in self._connections
                if event.thread_id in connection.subscriptions
            ],
        )
        if any(connection.projects for connection in self._connections):
            listing = await self._reads.listing(event.thread_id)
            if listing is not None:
                await self._feed.thread_changed(
                    list(self._connections), event.thread_id, ProjectId.parse(listing.project_id)
                )

    async def on_listing_changed(self, event: ThreadListingChanged) -> None:
        await self._feed.thread_changed(list(self._connections), event.thread_id, event.project_id)

    async def on_placement_changed(self, event: ThreadPlacementChanged) -> None:
        await self._feed.placements_changed(
            list(self._connections), event.project_id, event.user_ids
        )

    async def on_turn_progressed(self, event: TurnProgressed) -> None:
        turn_text = str(event.turn_id)
        snapshot = self._snapshots.setdefault(turn_text, _TurnSnapshot(thread_id=event.thread_id))
        if event.progress_sequence <= snapshot.progress_sequence:
            return
        snapshot.progress_sequence = event.progress_sequence
        for progress in event.events:
            if isinstance(progress, MessageDeltaEvent):
                while len(snapshot.messages) <= progress.message_index:
                    snapshot.messages.append("")
                snapshot.messages[progress.message_index] += progress.text
            elif isinstance(progress, ToolCallEvent):
                snapshot.tool_calls[progress.tool_call_id] = ToolCallSnapshot(
                    tool_call_id=progress.tool_call_id,
                    title=progress.title,
                    tool_kind=progress.tool_kind,
                    status=progress.status,
                )
            elif isinstance(progress, WorkProgressEvent):
                snapshot.work = progress
            elif isinstance(progress, ModelDownloadEvent):
                snapshot.model_download = progress
        message = TurnProgressMessage(
            type="turn_progress",
            thread_id=str(event.thread_id),
            turn_id=turn_text,
            progress_sequence=event.progress_sequence,
            events=list(event.events),
        )
        for connection in list(self._connections):
            if event.thread_id in connection.subscriptions:
                self._send(connection, message)

    # ------------------------------------------------------------ sending

    async def _backlog(self, thread_id: ThreadId, *, after: int, limit: int) -> list[ThreadEntry]:
        """Read through the public page cap up to the requested catch-up bound."""
        entries: list[ThreadEntry] = []
        while len(entries) < limit:
            page = await self._reads.entries(thread_id, after=after, limit=limit - len(entries))
            if not page:
                break
            entries.extend(page)
            after = page[-1].number
        return entries

    def _send_entries(
        self,
        connection: LiveConnection,
        thread_id: ThreadId,
        subscription: _Subscription,
        entries: Sequence[ThreadEntry],
    ) -> None:
        contiguous: list[ThreadEntry] = []
        expected = subscription.last_sent + 1
        for entry in entries:
            if entry.number != expected:
                break
            contiguous.append(entry)
            expected += 1
        if not contiguous:
            return
        self._send(
            connection,
            EntriesMessage(type="entries", thread_id=str(thread_id), entries=contiguous),
        )
        subscription.last_sent = contiguous[-1].number

    async def _send_state(self, thread_id: ThreadId, followers: Sequence[LiveConnection]) -> None:
        """Read the Thread's state once and send it to `followers`, in one order per Thread:
        the reads yield, so without it a newer state could reach a follower before an older
        one still on its way (BA10-01). Also without followers: the read retires the
        snapshots of turns that ended (Sol round 3, S5)."""
        async with self._state_order.held(thread_id):
            overview = await self._thread_state(thread_id)
            if overview is None or not followers:
                return
            facts = thread_facts(overview)
            commenters, proposers, removers = await self._permitted(overview, followers)
            comment_remedies, propose_remedies = await self._remedies(
                overview, followers, commenters, proposers
            )
            lacking_run = await self._lacking_run(overview, followers)
            for connection in followers:
                viewer = thread_viewer(
                    overview.loaded.view,
                    str(connection.user_id),
                    overview.loaded.outline,
                    permissions=ViewerPermissions(
                        may_comment=connection.user_id in commenters,
                        may_propose=connection.user_id in proposers,
                        may_remove=connection.user_id in removers,
                        comment_remedy=comment_remedies.get(connection.user_id),
                        propose_remedy=propose_remedies.get(connection.user_id),
                        may_run=connection.user_id not in lacking_run,
                        run_remedy=lacking_run.get(connection.user_id),
                        host_lacking=HostLacking.among(lacking_run, overview.loaded.thread.host),
                    ),
                    serves_participants=overview.serves_participants,
                    needed_steps=overview.loaded.needed_steps,
                    offers_a_save=overview.offers_a_save,
                )
                message = ThreadStateMessage(
                    type="thread_state", thread_id=str(thread_id), facts=facts, viewer=viewer
                )
                self._send(connection, message)

    async def _permitted(
        self, overview: ThreadOverview, followers: Sequence[LiveConnection]
    ) -> tuple[frozenset[UserId], frozenset[UserId], frozenset[UserId]]:
        """The followers module A lets comment, those it lets propose changes, and those it
        lets erase the project's Runs; without its port, everyone comments and proposes, as
        placements count them, and no one removes."""
        people = frozenset(connection.user_id for connection in followers)
        if self._permissions is None:
            return people, people, frozenset()
        project_id = overview.loaded.thread.project_id
        return (
            await self._permissions.may_comment(project_id, people),
            await self._permissions.may_propose(project_id, people),
            await self._permissions.may_remove(project_id, people),
        )

    async def _remedies(
        self,
        overview: ThreadOverview,
        followers: Sequence[LiveConnection],
        commenters: frozenset[UserId],
        proposers: frozenset[UserId],
    ) -> tuple[Mapping[UserId, AccessRemedy], Mapping[UserId, AccessRemedy]]:
        """What would open COMMENT and PROPOSE_CHANGE for the followers who lack them, asked
        of module A once for all of them, and only when someone lacks one."""
        people = frozenset(connection.user_id for connection in followers)
        lacking_comment, lacking_propose = people - commenters, people - proposers
        if self._permissions is None or not (lacking_comment or lacking_propose):
            return {}, {}
        return await self._permissions.missing_remedies(
            overview.loaded.thread.project_id,
            lacking_comment=lacking_comment,
            lacking_propose=lacking_propose,
        )

    async def _lacking_run(
        self, overview: ThreadOverview, followers: Sequence[LiveConnection]
    ) -> Mapping[UserId, AccessRemedy | None]:
        """Who of the followers and the host lacks what the Run's Workflow needs; their remedy."""
        needs = frozenset() if overview.loaded.outline is None else overview.loaded.outline.needs
        if self._permissions is None or not needs:
            return {}
        return await self._permissions.lacking_run(
            overview.loaded.thread.project_id,
            frozenset({overview.loaded.thread.host, *(each.user_id for each in followers)}),
            needs,
        )

    async def _thread_state(self, thread_id: ThreadId) -> ThreadOverview | None:
        """Fold the Thread once for all its followers, and retire the snapshots of its turns
        no longer open: its open turn and the tool runs its agent asked for (`run_tool`) keep
        theirs (WD-4 L-2a, R3-2). Only those from before the read retire, which shows no turn
        started since."""
        snapshot_turns = [
            turn_id
            for turn_id, snapshot in self._snapshots.items()
            if snapshot.thread_id == thread_id
        ]
        if not snapshot_turns and not any(
            thread_id in connection.subscriptions for connection in self._connections
        ):
            return None
        try:
            overview = await self._reads.overview(thread_id)
        except DmwError:
            return None
        view = overview.loaded.view
        still_open = set(view.open_called_runs)
        if view.open_turn is not None:
            still_open.add(view.open_turn.turn_id)
        for turn_id in snapshot_turns:
            if turn_id not in still_open:
                self._snapshots.pop(turn_id, None)
        return overview

    def _send_snapshot(self, connection: LiveConnection, thread_id: ThreadId) -> None:
        for turn_id, snapshot in list(self._snapshots.items()):
            if snapshot.thread_id != thread_id:
                continue
            self._send(
                connection,
                TurnSnapshotMessage(
                    type="turn_snapshot",
                    thread_id=str(thread_id),
                    turn_id=turn_id,
                    progress_sequence=snapshot.progress_sequence,
                    messages=list(snapshot.messages),
                    tool_calls=list(snapshot.tool_calls.values()),
                    work=snapshot.work,
                    model_download=snapshot.model_download,
                ),
            )

    def _send(self, connection: LiveConnection, message: LiveModel) -> None:
        """Queue `message` for the browser, never waiting for it. Its writer starts at once
        if none runs, so a browser that keeps up has it before this returns."""
        if connection.closed:
            return
        if len(connection.outbox) >= self._policy.maximum_queued_messages_per_connection:
            self._fell_behind(connection)
            return
        connection.outbox.append(message.model_dump_json())
        if connection.writer is None or connection.writer.done():
            connection.writer = asyncio.eager_task_factory(
                asyncio.get_running_loop(), self._write(connection)
            )

    async def _write(self, connection: LiveConnection) -> None:
        """The socket's one writer: sends its queue in order and ends when it is empty."""
        try:
            while connection.outbox:
                await connection.socket.send(connection.outbox.popleft())
        except asyncio.CancelledError:
            # Only `_fell_behind` cancels a writer: the close makes the browser connect again.
            await connection.socket.close()
            raise
        except Exception:  # noqa: BLE001 - a broken browser socket ends that connection only
            _logger.info("A browser socket broke while sending")
            self.close(connection)

    def _fell_behind(self, connection: LiveConnection) -> None:
        """Close a browser further behind than its queue holds. Its queue grows only while a
        send to it waits, so its writer is waiting there; the writer stops and closes it."""
        _logger.info("A browser fell behind; its socket is closed and it connects again")
        self.close(connection)
        if connection.writer is not None:
            connection.writer.cancel()
