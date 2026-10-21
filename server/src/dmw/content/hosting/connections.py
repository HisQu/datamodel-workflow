"""Source connections: a hosted source followed by a corpus, and the update requests its
movements cause (M3-1, ADR-0022, built provisionally, awaiting acceptance).

A connection says: this corpus is imported from this branch of this source, with this
converter, and an update starts by itself (`automatic`) or when asked (`on_demand`). Module
B watches the source's `ref_updated` events and keeps one durable **update request** per
connection and new commit. Module C starts the library Workflow "Update the source" for
each pending request and reports back; B never starts a Workflow itself. The old commit of
a request is the last merged import's commit, the new one the event's: server facts, not
anything a tool says.

State is one file beside the source repository, `dmw-connections.json`, written
atomically, with the event cursor: restarts and repeated events change nothing twice.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.content.hosting.model import RefOrigin
from dmw.content.model.collections import CollectionKind
from dmw.content.versioning.repository_layout import branch_reference
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.hosting.host import GitRepositoryHost
    from dmw.content.hosting.model import RefUpdated

CONNECTIONS_FILE_NAME: Final = "dmw-connections.json"
_EVENT_PAGE: Final = 500
_MAXIMUM_CONNECTIONS: Final = 50
_TOOL_REFERENCE: Final = re.compile(r"^[0-9a-f-]{36}@[0-9a-f]{40}$")


class UpdatePolicy(StrEnum):
    AUTOMATIC = "automatic"
    ON_DEMAND = "on_demand"


class UpdateRequestState(StrEnum):
    PENDING = "pending"
    """Waiting for module C to start the Workflow (or for the host's connector)."""
    STARTED = "started"
    PROPOSED = "proposed"
    """The Workflow proposed the corpus change set; the import is not merged yet."""
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class UpdateRequest:
    """One import of a new source commit, for one connection. Idempotent by its key."""

    new_commit: GitObjectId
    old_commit: GitObjectId | None
    """The last merged import's commit, or the event's old head if nothing was imported."""
    state: UpdateRequestState
    thread: str | None = None
    detail: str | None = None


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
    converter_tool: str | None
    """The reviewed converter tool version (`<item id>@<blob id>`), as the Workflow needs it."""
    policy: UpdatePolicy
    last_imported: GitObjectId | None
    """The source commit of the last merged import."""
    requests: tuple[UpdateRequest, ...]
    available: GitObjectId | None
    """The newest source commit seen for an `on_demand` connection with no request yet."""


class ConnectionState(StrEnum):
    UP_TO_DATE = "up_to_date"
    UPDATE_AVAILABLE = "update_available"
    UPDATE_PENDING = "update_pending"
    UPDATE_RUNNING = "update_running"


@dataclass(frozen=True, slots=True)
class ConnectionView:
    connection: SourceConnection
    upstream: GitObjectId | None
    """The source branch's head now: "upstream at B"."""
    state: ConnectionState


@dataclass(frozen=True, slots=True)
class _File:
    cursor: int
    connections: tuple[SourceConnection, ...]


@final
class SourceConnectionService:
    __slots__ = ("_host",)

    def __init__(self, host: GitRepositoryHost) -> None:
        self._host = host

    async def connect(
        self,
        *,
        source_id: CollectionId,
        corpus_id: CollectionId,
        branch: str,
        policy: UpdatePolicy,
        converter_tool: str | None,
    ) -> ConnectionView:
        """Follow `branch` of the source with the corpus (same project, `automatic` by default
        in the API). The corpus is imported from the source's current head only when asked or
        when the branch moves."""
        source = await self._host.writable(source_id)
        corpus = await self._host.describe(corpus_id)
        if (
            source.kind is not CollectionKind.SOURCE
            or corpus.kind is not CollectionKind.CORPUS
            or source.project_id != corpus.project_id
        ):
            raise _invalid(_Reason.OWN_PROJECT)
        if converter_tool is not None and _TOOL_REFERENCE.fullmatch(converter_tool) is None:
            raise _invalid(_Reason.CONVERTER)
        branch_reference(branch)  # plain branch names only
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
            connection = SourceConnection(
                connection_id=str(CollectionId.generate()),
                source_id=source_id,
                corpus_id=corpus_id,
                branch=branch,
                converter_tool=converter_tool,
                policy=policy,
                last_imported=None,
                requests=(),
                available=None,
            )
            # What the branch holds now needs an import too: ask for it by policy.
            connection = self._after_head(connection, None, head, origin=RefOrigin.API)
            await self._store(source_id, replace(data, connections=(*data.connections, connection)))
        return self._view(connection, head)

    async def process_all(self) -> int:
        """`process_events` for every source that has connections; how many requests."""
        files = await asyncio.to_thread(
            lambda: sorted(self._host.root_directory.glob(f"*.git/{CONNECTIONS_FILE_NAME}"))
        )
        return sum(
            [
                await self.process_events(CollectionId.parse(file.parent.name.removesuffix(".git")))
                for file in files
            ]
        )

    async def views(self, source_id: CollectionId) -> list[ConnectionView]:
        await self._host.describe(source_id)
        data = await self._load(source_id)
        return [
            self._view(connection, await self._head(source_id, connection.branch))
            for connection in data.connections
        ]

    async def request_update(self, source_id: CollectionId, connection_id: str) -> ConnectionView:
        """Ask for the import of the branch's current head (the `on_demand` path, or a retry
        after a failure). Nothing new is created if that commit has a request already."""
        async with self._host.write_lock(source_id):
            data = await self._load(source_id)
            connection = _find(data, connection_id)
            head = await self._head(source_id, connection.branch)
            if head is None:
                raise _invalid(_Reason.NO_COMMIT)
            updated = _with_request(connection, head, connection.last_imported)
            await self._store(source_id, _replace(data, updated))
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

    async def mark(
        self, source_id: CollectionId, connection_id: str, progress: RequestProgress
    ) -> None:
        """Module C reports a request's progress. A request only moves forward."""
        new_commit, state = progress.new_commit, progress.state
        thread, detail = progress.thread, progress.detail
        async with self._host.write_lock(source_id):
            data = await self._load(source_id)
            connection = _find(data, connection_id)
            requests = tuple(
                replace(request, state=state, thread=thread or request.thread, detail=detail)
                if request.new_commit == new_commit and _forward(request.state, state)
                else request
                for request in connection.requests
            )
            await self._store(source_id, _replace(data, replace(connection, requests=requests)))

    async def imported(
        self, source_id: CollectionId, connection_id: str, source_commit: GitObjectId
    ) -> None:
        """A merged import of `source_commit` is now the corpus's last: the next request's
        old commit, and what "imported A" shows."""
        async with self._host.write_lock(source_id):
            data = await self._load(source_id)
            connection = _find(data, connection_id)
            kept = tuple(r for r in connection.requests if r.new_commit != source_commit)
            await self._store(
                source_id,
                _replace(data, replace(connection, last_imported=source_commit, requests=kept)),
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

    async def _advance(self, source_id: CollectionId, data: _File) -> tuple[_File, int]:
        """`data` with every event after its cursor applied."""
        created = 0
        while True:
            events = await self._host.events_after(source_id, data.cursor, _EVENT_PAGE)
            connections = data.connections
            for event in events:
                connections, count = self._apply(connections, event)
                created += count
            if events:
                data = _File(events[-1].cursor, connections)
            if len(events) < _EVENT_PAGE:
                return data, created

    def _apply(
        self, connections: tuple[SourceConnection, ...], event: RefUpdated
    ) -> tuple[tuple[SourceConnection, ...], int]:
        created = 0
        updated: list[SourceConnection] = []
        for connection in connections:
            followed = event.ref == str(branch_reference(connection.branch)) and event.new
            after = (
                self._after_head(connection, event.old, event.new, origin=event.origin)
                if followed
                else connection
            )
            created += len(after.requests) - len(connection.requests)
            updated.append(after)
        return tuple(updated), created

    @staticmethod
    def _after_head(
        connection: SourceConnection,
        old: GitObjectId | None,
        head: GitObjectId | None,
        *,
        origin: RefOrigin,
    ) -> SourceConnection:
        """The branch moved to `head`. `automatic`: a request. `on_demand`: just note it.
        The service's own reconcile events change nothing a person did not already cause."""
        if head is None or head == connection.last_imported or origin is RefOrigin.RECONCILE:
            return connection
        if connection.policy is UpdatePolicy.AUTOMATIC:
            return _with_request(connection, head, connection.last_imported or old)
        return replace(connection, available=head)

    def _view(self, connection: SourceConnection, head: GitObjectId | None) -> ConnectionView:
        if head is None or head == connection.last_imported:
            state = ConnectionState.UP_TO_DATE
        else:
            matching = next((r for r in connection.requests if r.new_commit == head), None)
            if matching is None:
                state = ConnectionState.UPDATE_AVAILABLE
            elif matching.state is UpdateRequestState.PENDING:
                state = ConnectionState.UPDATE_PENDING
            else:
                state = ConnectionState.UPDATE_RUNNING
        return ConnectionView(connection, head, state)

    async def _head(self, source_id: CollectionId, branch: str) -> GitObjectId | None:
        return (await self._host.references(source_id)).get(str(branch_reference(branch)))

    async def _load(self, source_id: CollectionId) -> _File:
        return await asyncio.to_thread(_read, self._host.directory_of(source_id))

    async def _store(self, source_id: CollectionId, data: _File) -> None:
        await asyncio.to_thread(_write, self._host.directory_of(source_id), data)


def _with_request(
    connection: SourceConnection, head: GitObjectId, old: GitObjectId | None
) -> SourceConnection:
    if any(request.new_commit == head for request in connection.requests):
        return connection
    request = UpdateRequest(head, old, UpdateRequestState.PENDING)
    return replace(connection, requests=(*connection.requests, request), available=None)


_ORDER: Final = {
    UpdateRequestState.PENDING: 0,
    UpdateRequestState.STARTED: 1,
    UpdateRequestState.PROPOSED: 2,
    UpdateRequestState.FAILED: 2,
}


def _forward(current: UpdateRequestState, new: UpdateRequestState) -> bool:
    """Pending to started to proposed or failed; a failed request may be asked again."""
    return _ORDER[new] > _ORDER[current] or (
        current is UpdateRequestState.FAILED and new is UpdateRequestState.PENDING
    )


def _find(data: _File, connection_id: str) -> SourceConnection:
    for connection in data.connections:
        if connection.connection_id == connection_id:
            return connection
    raise DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No source connection has this ID.",
        details={"resource_kind": "source_connection"},
    )


def _replace(data: _File, connection: SourceConnection) -> _File:
    return replace(
        data,
        connections=tuple(
            connection if c.connection_id == connection.connection_id else c
            for c in data.connections
        ),
    )


class _Reason(StrEnum):
    OWN_PROJECT = "A corpus follows a source of its own project."
    CONVERTER = "A converter is a tool version, '<item id>@<blob id>'."
    NO_COMMIT = "The source branch has no commit to import."


def _invalid(reason: _Reason) -> DmwError:
    return DmwError(ErrorCode.INVALID_VALUE, reason.value, details={"field": "connection"})


def _commit(text: str | None) -> GitObjectId | None:
    return None if text is None else GitObjectId(text)


def _read(directory: Path) -> _File:
    path = directory / CONNECTIONS_FILE_NAME
    if not path.exists():
        return _File(0, ())
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        return _File(
            document["cursor"],
            tuple(
                SourceConnection(
                    connection_id=item["connection_id"],
                    source_id=CollectionId.parse(item["source_id"]),
                    corpus_id=CollectionId.parse(item["corpus_id"]),
                    branch=item["branch"],
                    converter_tool=item["converter_tool"],
                    policy=UpdatePolicy(item["policy"]),
                    last_imported=_commit(item["last_imported"]),
                    available=_commit(item["available"]),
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


def _write(directory: Path, data: _File) -> None:
    def text(commit: GitObjectId | None) -> str | None:
        return None if commit is None else str(commit)

    document = {
        "cursor": data.cursor,
        "connections": [
            {
                "connection_id": c.connection_id,
                "source_id": str(c.source_id),
                "corpus_id": str(c.corpus_id),
                "branch": c.branch,
                "converter_tool": c.converter_tool,
                "policy": c.policy.value,
                "last_imported": text(c.last_imported),
                "available": text(c.available),
                "requests": [
                    {
                        "new_commit": str(r.new_commit),
                        "old_commit": text(r.old_commit),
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
    path = directory / CONNECTIONS_FILE_NAME
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8", newline="\n")
    temporary.replace(path)
