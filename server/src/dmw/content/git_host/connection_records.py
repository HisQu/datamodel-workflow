"""The values of source connections and their state file `dmw-connections.json` (M3-1).

One file beside each source repository holds its connections, their update requests and
the cursor of the `ref_updated` events already read. It is written atomically.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.git_host.sidecars import write_sidecar
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, UserId
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.git_host.model import FetchFailure

CONNECTIONS_FILE_NAME: Final = "dmw-connections.json"


class UpdatePolicy(StrEnum):
    AUTOMATIC = "automatic"
    ON_DEMAND = "on_demand"


class UpdateRequestState(StrEnum):
    PENDING = "pending"
    """Waiting for module C to start the Workflow."""
    STARTED = "started"
    """A Thread runs the Workflow; it may wait for the host's connector."""
    PROPOSED = "proposed"
    """The Workflow proposed the corpus change set; the import is not merged yet."""
    FAILED = "failed"
    """Module C found that its work can never go on by itself (`detail`: an `UpdateFailure`).
    A person's "Update now" asks for it again."""


class UpdateFailure(StrEnum):
    """Why an update request failed: what it needs and is gone. Safe to show; the web app
    words each one."""

    WORKFLOW_UNAVAILABLE = "workflow_unavailable"
    """The connection's Workflow version is gone or no longer usable in the project."""
    CORPUS_MISSING = "corpus_missing"
    SOURCE_COMMIT_MISSING = "source_commit_missing"
    HOST_MAY_NOT_RELEASE = "host_may_not_release"
    """The connection's host may not make releases in the project, which its Workflow needs;
    once they may, "Update now" asks again."""


@dataclass(frozen=True, slots=True)
class UpdateRequest:
    """One import of a new source commit, for one connection. Idempotent by its commit."""

    new_commit: GitObjectId
    old_commit: GitObjectId | None
    """The last merged import's commit, or the event's old head if nothing was imported."""
    state: UpdateRequestState
    thread: str | None = None
    """The Thread that runs it; while a request asked again is pending, the one before."""
    detail: str | None = None

    @property
    def failure(self) -> UpdateFailure | None:
        if self.state is not UpdateRequestState.FAILED or self.detail is None:
            return None
        try:
            return UpdateFailure(self.detail)
        except ValueError:
            return None


@dataclass(frozen=True, slots=True)
class RequestProgress:
    """How far module C got with the request for `new_commit`."""

    new_commit: GitObjectId
    state: UpdateRequestState
    thread: str | None = None
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class SourceConnection:
    connection_id: str
    source_id: CollectionId
    corpus_id: CollectionId
    branch: str
    workflow: str
    """The library Workflow version ("Update the source") each update runs, `<item>@<blob>`;
    it pins the converter tool."""
    host: UserId
    """Whose Threads run the updates: the person who connected the source (Q-124 (a)).
    Built provisionally, awaiting acceptance."""
    policy: UpdatePolicy
    last_imported: GitObjectId | None
    """The source commit of the last merged import."""
    requests: tuple[UpdateRequest, ...]
    available: GitObjectId | None
    """A source commit seen with no request that waits for a person's "Update now": an
    `on_demand` connection's newest, or one whose update Run was removed (`withdraw`)."""
    imported_selection: tuple[str, ...] | None = None
    """None: a full import; selected keys: a partial seed, never a full baseline."""

    @property
    def full_baseline(self) -> GitObjectId | None:
        """The source commit a next import diffs from; none after a partial seed."""
        return self.last_imported if self.imported_selection is None else None


@dataclass(frozen=True, slots=True)
class SourceBaseline:
    commit: GitObjectId
    selection: tuple[str, ...] | None


class ConnectionState(StrEnum):
    UP_TO_DATE = "up_to_date"
    UPDATE_AVAILABLE = "update_available"
    UPDATE_PENDING = "update_pending"
    UPDATE_RUNNING = "update_running"
    UPDATE_FAILED = "update_failed"
    FETCHING = "fetching"
    """Its source's upstream is being fetched, and no update of it is pending or runs (a
    failed one is asked again once the fetch ends)."""
    FETCH_FAILED = "fetch_failed"
    """Its source's last fetch failed (`fetch_failure`), and no update is pending or runs."""


@dataclass(frozen=True, slots=True)
class ConnectionView:
    connection: SourceConnection
    upstream: GitObjectId | None
    """The source branch's head now: "upstream at B"."""
    state: ConnectionState
    fetch_failure: FetchFailure | None = None


_FETCH_SPEAKS: Final = frozenset(
    {ConnectionState.UP_TO_DATE, ConnectionState.UPDATE_AVAILABLE, ConnectionState.UPDATE_FAILED}
)


def view_of(
    connection: SourceConnection,
    head: GitObjectId | None,
    *,
    fetching: bool,
    failure: FetchFailure | None,
) -> ConnectionView:
    """The connection's state at the source branch's `head`. Its source's fetch, running or
    failed, speaks for it while no update of it is pending or runs."""
    if head is None or head == connection.full_baseline:
        state = ConnectionState.UP_TO_DATE
    else:
        matching = next((r for r in connection.requests if r.new_commit == head), None)
        if matching is None:
            state = ConnectionState.UPDATE_AVAILABLE
        elif matching.state is UpdateRequestState.PENDING:
            state = ConnectionState.UPDATE_PENDING
        elif matching.state is UpdateRequestState.FAILED:
            state = ConnectionState.UPDATE_FAILED
        else:
            state = ConnectionState.UPDATE_RUNNING
    if state in _FETCH_SPEAKS and fetching:
        return ConnectionView(connection, head, ConnectionState.FETCHING)
    if state in _FETCH_SPEAKS and failure is not None:
        return ConnectionView(connection, head, ConnectionState.FETCH_FAILED, failure)
    return ConnectionView(connection, head, state)


@dataclass(frozen=True, slots=True)
class ConnectionsFile:
    cursor: int
    connections: tuple[SourceConnection, ...]


# How a request moves. `SourceConnectionService` applies these; nothing else changes its state.


def find_connection(data: ConnectionsFile, connection_id: str) -> SourceConnection:
    """The connection of this ID; `RESOURCE_NOT_FOUND` if there is none."""
    for connection in data.connections:
        if connection.connection_id == connection_id:
            return connection
    raise DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No source connection has this ID.",
        details={"resource_kind": "source_connection"},
    )


def with_connection(data: ConnectionsFile, connection: SourceConnection) -> ConnectionsFile:
    """The file with `connection` in place of the one of its ID."""
    return replace(
        data,
        connections=tuple(
            connection if c.connection_id == connection.connection_id else c
            for c in data.connections
        ),
    )


def with_request(
    connection: SourceConnection, head: GitObjectId, old: GitObjectId | None
) -> SourceConnection:
    """The connection with a pending request for `head`, unless one exists already."""
    if any(request.new_commit == head for request in connection.requests):
        return connection
    request = UpdateRequest(head, old, UpdateRequestState.PENDING)
    return replace(connection, requests=(*connection.requests, request), available=None)


def asked_again(connection: SourceConnection, head: GitObjectId) -> SourceConnection:
    """The connection with its failed request for `head` pending again, if it has one."""
    requests = tuple(
        replace(request, state=UpdateRequestState.PENDING, detail=None)
        if request.new_commit == head and request.state is UpdateRequestState.FAILED
        else request
        for request in connection.requests
    )
    return connection if requests == connection.requests else replace(connection, requests=requests)


_REQUEST_ORDER: Final = {
    UpdateRequestState.PENDING: 0,
    UpdateRequestState.STARTED: 1,
    UpdateRequestState.PROPOSED: 2,
    UpdateRequestState.FAILED: 2,
}


def moves_forward(current: UpdateRequestState, new: UpdateRequestState) -> bool:
    """Pending to started to proposed or failed; a failed request may be asked again, and a
    started one may say more about why it waits."""
    return (
        _REQUEST_ORDER[new] > _REQUEST_ORDER[current]
        or (current is UpdateRequestState.FAILED and new is UpdateRequestState.PENDING)
        or current is new is UpdateRequestState.STARTED
    )


def _commit(text: str | None) -> GitObjectId | None:
    return None if text is None else GitObjectId(text)


def _text(commit: GitObjectId | None) -> str | None:
    return None if commit is None else str(commit)


def read_connections(directory: Path) -> ConnectionsFile:
    path = directory / CONNECTIONS_FILE_NAME
    if not path.exists():
        return ConnectionsFile(0, ())
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        return ConnectionsFile(
            document["cursor"],
            tuple(
                SourceConnection(
                    connection_id=item["connection_id"],
                    source_id=CollectionId.parse(item["source_id"]),
                    corpus_id=CollectionId.parse(item["corpus_id"]),
                    branch=item["branch"],
                    workflow=item["workflow"],
                    host=UserId.parse(item["host"]),
                    policy=UpdatePolicy(item["policy"]),
                    last_imported=_commit(item["last_imported"]),
                    available=_commit(item["available"]),
                    imported_selection=None
                    if item.get("imported_selection") is None
                    else tuple(item["imported_selection"]),
                    requests=tuple(
                        UpdateRequest(
                            new_commit=GitObjectId(r["new_commit"]),
                            old_commit=_commit(r["old_commit"]),
                            state=UpdateRequestState(r["state"]),
                            thread=r["thread"],
                            detail=r["detail"],
                        )
                        for r in item["requests"]
                    ),
                )
                for item in document["connections"]
            ),
        )
    except (ValueError, KeyError, TypeError) as error:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID, "A source's connections are damaged.", cause=error
        ) from error


def write_connections(directory: Path, data: ConnectionsFile) -> None:
    document = {
        "cursor": data.cursor,
        "connections": [
            {
                "connection_id": c.connection_id,
                "source_id": str(c.source_id),
                "corpus_id": str(c.corpus_id),
                "branch": c.branch,
                "workflow": c.workflow,
                "host": str(c.host),
                "policy": c.policy.value,
                "last_imported": _text(c.last_imported),
                "available": _text(c.available),
                "imported_selection": c.imported_selection,
                "requests": [
                    {
                        "new_commit": str(r.new_commit),
                        "old_commit": _text(r.old_commit),
                        "state": r.state.value,
                        "thread": r.thread,
                        "detail": r.detail,
                    }
                    for r in c.requests
                ],
            }
            for c in data.connections
        ],
    }
    write_sidecar(directory / CONNECTIONS_FILE_NAME, document)
