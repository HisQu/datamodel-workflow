"""Messages of the browser socket `GET /threads/live` (threads.md T-15, T-17).

Exported as JSON Schema to `schema/thread-live/` by `dmw-export-schemas`. The browser
only subscribes and unsubscribes here; every write is HTTP. Entries arrive contiguous and
in order after the number the browser named; a reconnect is the same `subscribe` with the
last number seen.

A project subscription (Q-62) answers with the project's Thread list, then pushes each
Thread's new list line whenever it changes, in order; a reconnect is the same
`subscribe_project`, which sends the list again. The list line is the same model as
`GET /projects/{p}/threads` returns (Q-61). It also tells the person when their own
placements in the project changed (F44: settled, snoozed, woken); the browser reads them
again over HTTP, and does so after a new list too, as a reconnect may have missed one.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from dmw.kernel.problem_details import ProblemDetails
from dmw.threads.domain.entries import ThreadEntry
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.status_projection import ThreadFacts, ThreadProjection
from dmw.threads.domain.viewer_actions import ThreadViewer
from dmw.threads.protocol.progress import (
    ModelDownloadEvent,
    ProgressEvent,
    ToolCallStatus,
    ToolKind,
    WorkProgressEvent,
)

MAXIMUM_LISTED_THREADS: Final = 200


class LiveModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", use_attribute_docstrings=True)


# ---------------------------------------------------------------- browser to server


class Subscribe(LiveModel):
    type: Literal["subscribe"]
    thread_id: str
    after_entry: Annotated[int, Field(ge=0)]
    """The last entry number the browser has; 0 for none."""


class Unsubscribe(LiveModel):
    type: Literal["unsubscribe"]
    thread_id: str


class SubscribeProject(LiveModel):
    """Follow a project's Thread list: the list first, then each changed line."""

    type: Literal["subscribe_project"]
    project_id: str
    limit: Annotated[int, Field(ge=1, le=MAXIMUM_LISTED_THREADS)]
    """How many of the most recently active Threads the first list holds."""


class UnsubscribeProject(LiveModel):
    type: Literal["unsubscribe_project"]
    project_id: str


type BrowserToServerMessage = Annotated[
    Subscribe | Unsubscribe | SubscribeProject | UnsubscribeProject,
    Field(discriminator="type"),
]


# ---------------------------------------------------------------- server to browser


class EntriesMessage(LiveModel):
    """Contiguous entries of the Thread's path, in order, right after the last one sent."""

    type: Literal["entries"]
    thread_id: str
    entries: list[ThreadEntry]


class ResyncRequired(LiveModel):
    """The backlog is larger than the server sends on a socket: page over HTTP, then
    subscribe again with the last number read."""

    type: Literal["resync_required"]
    thread_id: str
    last_entry_number: int


class ThreadStateMessage(LiveModel):
    """What the Thread's overview says of it now (`ThreadFacts`), sent after each change:
    entries, a turn's record, the connector's presence."""

    type: Literal["thread_state"]
    thread_id: str
    facts: ThreadFacts
    viewer: ThreadViewer
    """What this follower may do now (W-22 slice 2); built for each connection, never shared."""


class TurnProgressMessage(LiveModel):
    """Ephemeral: kept in memory only; the result is the entry."""

    type: Literal["turn_progress"]
    thread_id: str
    turn_id: str
    progress_sequence: int
    events: list[ProgressEvent]


class ToolCallSnapshot(LiveModel):
    tool_call_id: str
    title: str
    tool_kind: ToolKind
    status: ToolCallStatus


class TurnSnapshotMessage(LiveModel):
    """The running turn so far, for a browser that subscribes mid-turn."""

    type: Literal["turn_snapshot"]
    thread_id: str
    turn_id: str
    progress_sequence: int
    messages: list[str]
    tool_calls: list[ToolCallSnapshot]
    work: WorkProgressEvent | None = None
    """A tool's latest count of its work, for its progress bar (F67)."""
    model_download: ModelDownloadEvent | None = None
    """The bytes of the local model fetched for a tool run before its work starts (V-4)."""


class ThreadListing(LiveModel):
    """One Thread's line in its project's list: enough for its status and unread marker
    without reading the Thread (Q-61)."""

    thread_id: str
    project_id: str
    title: str
    subject: str | None = None
    parent: str | None
    """The fork point `<thread id>#<number>`, or `None` for a started Thread."""
    state: ThreadState
    host: str
    attached_connector: str | None = None
    created_at: datetime
    """When the Thread was started or forked; the Thread list's order counts it (F44)."""
    last_entry_number: int
    last_entry_at: datetime
    latest_turn_requested_at: datetime | None
    latest_turn_finished_at: datetime | None
    latest_person_written_at: datetime | None
    """A person's message or answer; with the turn times, the list's order (F44, T3 Code)."""
    projection: ThreadProjection
    """Its status, as its overview and live state say it (W-22)."""
    can_settle: bool
    """Not working (F44): a person may settle it, also while it waits for their input.
    Module C's own rule, so the web app offers what the server accepts."""
    can_snooze: bool
    """Neither working nor waiting for a person's input: a person may snooze it."""
    edited_item: str | None = None
    """What an "Edit an item" Thread edits, as its edit step's `item` input names it
    (`<item id>@<version>`, or `<module id>@<version>#<term IRI>` for a term): the list files
    it under that item (ADR-0031 D2); `None` for any other Thread."""


class ThreadListMessage(LiveModel):
    """The answer to `subscribe_project`: the most recently active Threads first."""

    type: Literal["thread_list"]
    project_id: str
    threads: list[ThreadListing]


class ThreadListedMessage(LiveModel):
    """A Thread of a followed project was started, forked or changed."""

    type: Literal["thread_listed"]
    project_id: str
    thread: ThreadListing


class ThreadUnlistedMessage(LiveModel):
    """A Thread of a followed project was removed (F158 part 3's erasure): its line goes."""

    type: Literal["thread_unlisted"]
    project_id: str
    thread_id: str


class ThreadPlacementsChangedMessage(LiveModel):
    """The person's settled and snoozed Threads in a followed project changed (F44); read
    them again: `GET /projects/{p}/thread-placements`."""

    type: Literal["thread_placements_changed"]
    project_id: str


class LiveErrorMessage(LiveModel):
    type: Literal["error"]
    thread_id: str | None
    project_id: str | None = None
    """Set when a project subscription failed."""
    problem: ProblemDetails


type ServerToBrowserMessage = Annotated[
    EntriesMessage
    | ResyncRequired
    | ThreadStateMessage
    | TurnProgressMessage
    | TurnSnapshotMessage
    | ThreadListMessage
    | ThreadListedMessage
    | ThreadUnlistedMessage
    | ThreadPlacementsChangedMessage
    | LiveErrorMessage,
    Field(discriminator="type"),
]
