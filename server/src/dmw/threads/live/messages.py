"""Messages of the browser socket `GET /threads/live` (threads.md T-15, T-17).

Exported as JSON Schema to `schema/thread-live/` by `dmw-export-schemas`. The browser
only subscribes and unsubscribes here; every write is HTTP. Entries arrive contiguous and
in order after the number the browser named; a reconnect is the same `subscribe` with the
last number seen.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from dmw.kernel.errors import ProblemDetails
from dmw.threads.connector_hub.protocol.turns import ProgressEvent, ToolCallStatus, ToolKind
from dmw.threads.domain.entries import ThreadEntry
from dmw.threads.domain.lifecycles import StepProgressState, ThreadState, TurnState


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


type BrowserToServerMessage = Annotated[Subscribe | Unsubscribe, Field(discriminator="type")]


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


class OpenTurnState(LiveModel):
    turn_id: str
    state: TurnState | None
    """`None` while the turn's record is being written."""
    turn_kind: str
    step_key: str | None


class ThreadStateMessage(LiveModel):
    type: Literal["thread_state"]
    thread_id: str
    state: ThreadState
    host: str
    attached_connector: str | None
    connector_online: bool
    open_turn: OpenTurnState | None
    workflow_progress: dict[str, StepProgressState]
    last_entry_number: int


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


class LiveErrorMessage(LiveModel):
    type: Literal["error"]
    thread_id: str | None
    problem: ProblemDetails


type ServerToBrowserMessage = Annotated[
    EntriesMessage
    | ResyncRequired
    | ThreadStateMessage
    | TurnProgressMessage
    | TurnSnapshotMessage
    | LiveErrorMessage,
    Field(discriminator="type"),
]
