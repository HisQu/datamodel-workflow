"""Sending turns to the host's connector (threads.md T-11; connector-protocol.md).

A queued turn of a live Thread is dispatched when its attached connector is online: the
record moves to `dispatched` first, then `turn.start` goes out. A `fresh` or `isolated`
session gets its agent session record and a new MCP token scoped to it; a `continue`
turn gets none. Re-sending keeps the turn ID and attempt; `attempt` grows only after a
retriable rejection.

A tool turn (processes.md P-6) goes out as a `ToolTurnStart` with the tool file read from
the content repository by its reference, only to a connector that agreed to `tool_runs/1`;
to any other it fails at once with `tool_runtime_unavailable`. It names who wrote and who
reviewed the tool version (`provenance`), which the connector shows its owner before the
version first runs there (security review H-1), and, for a tool from a pinned library
version, that version's tool files (`library`), which the owner may approve in one
decision (connector.md TA-2). Built-in tool turns run on the server and are never sent.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final, Protocol, final

from pydantic import ValidationError

from dmw.content.public.process import UPLOADED_VALUE_KINDS, ToolRuntime
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.connector_hub import outbound
from dmw.threads.domain.lifecycles import AgentSessionState, ThreadState, TurnEvent, TurnState
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.events import ThreadStateChanged
from dmw.threads.frozen_scopes.versions import SOURCE_VERSION_FORMAT
from dmw.threads.persistence.sessions_offers import StoredAgentSession
from dmw.threads.protocol.tool_turns import (
    AD_HOC_TOOL_RUN_KEY,
    SOURCE_INPUTS_FEATURE,
    SOURCE_VERSIONS_FEATURE,
    TOOL_RUNS_FEATURE,
    TOOL_RUNS_IN_TURN_FEATURE,
    ToolFile,
    ToolLibrary,
    ToolLibraryTool,
    ToolOutputDeclaration,
    ToolOutputUpload,
    ToolOutputUploadDeclaration,
    ToolProvenance,
    ToolRunRequest,
    ToolRuntimeRoute,
    ToolTurnStart,
    tool_input_digest,
)
from dmw.threads.protocol.turns import (
    AgentSessionMode,
    McpAccess,
    ProviderContact,
    TurnStart,
)
from dmw.threads.protocol.values import format_timestamp

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from datetime import datetime

    from dmw.content.public.process import ValueKind
    from dmw.content.public.services import ItemReview
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId, ThreadId, TurnId
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.ports import ParticipantDirectory, SessionTokens, ToolUploadTokens
    from dmw.threads.services.turns.turn_results import TurnResults


class LibraryToolFileView(Protocol):
    @property
    def reference(self) -> VersionRef: ...
    @property
    def name(self) -> str: ...
    @property
    def runtime(self) -> ToolRuntime: ...
    @property
    def text(self) -> str: ...


class ToolLibraryView(Protocol):
    """A pinned library version and its tool files."""

    @property
    def project_id(self) -> ProjectId: ...
    @property
    def version(self) -> CollectionVersionRef: ...
    @property
    def tools(self) -> Sequence[LibraryToolFileView]: ...


class ToolFiles(Protocol):
    """Module B's tool files, by reference."""

    async def tool_file(self, reference: VersionRef) -> bytes: ...

    async def item_review(self, reference: VersionRef) -> ItemReview | None: ...

    async def tool_library(
        self, content_version: CollectionVersionRef, reference: VersionRef
    ) -> ToolLibraryView | None: ...


_KEPT_LIBRARY_OFFERS: Final = 64
"""Library offers kept per content version and tool version, the most recent first out."""


@final
class TurnSender:
    __slots__ = (
        "_events",
        "_hub",
        "_libraries",
        "_maximum_upload_bytes",
        "_not_before",
        "_now",
        "_participants",
        "_results",
        "_storage",
        "_tokens",
        "_tool_files",
        "_upload_tokens",
        "_upload_url",
    )

    def __init__(  # noqa: PLR0913 - collaborators, then the rest by keyword
        self,
        hub: ConnectorHub,
        storage: ThreadsStorage,
        tokens: SessionTokens,
        events: EventBus,
        *,
        tool_files: ToolFiles,
        participants: ParticipantDirectory,
        upload_tokens: ToolUploadTokens,
        upload_url: str,
        maximum_upload_bytes: int,
        results: TurnResults,
        now: Callable[[], datetime],
    ) -> None:
        self._hub = hub
        self._storage = storage
        self._tokens = tokens
        self._events = events
        self._tool_files = tool_files
        self._participants = participants
        self._upload_tokens = upload_tokens
        self._upload_url = upload_url
        self._maximum_upload_bytes = maximum_upload_bytes
        self._results = results
        self._now = now
        self._not_before: dict[TurnId, datetime] = {}
        self._libraries: dict[tuple[str, str], ToolLibrary | None] = {}

    def hold_back(self, turn_id: TurnId, until: datetime) -> None:
        """Do not send this turn again before `until` (the connector was busy)."""
        self._not_before[turn_id] = until

    async def dispatch_thread(self, thread_id: ThreadId) -> None:
        thread = await self._storage.threads.find(thread_id)
        if thread is None or thread.state is not ThreadState.LIVE:
            return
        if thread.attached_connector is None:
            return
        connection = self._hub.connection(thread.attached_connector)
        if connection is None:
            return
        for turn in await self._storage.turns.list_of_thread(thread_id, [TurnState.QUEUED]):
            if turn.runs_on_server:
                continue
            not_before = self._not_before.get(turn.turn_id)
            if not_before is not None and self._now() < not_before:
                continue
            self._not_before.pop(turn.turn_id, None)
            await self.send(connection, turn, first=True)

    async def send(self, connection: ConnectorConnection, turn: TurnRecord, *, first: bool) -> None:
        """Send `turn.start`: the first time after moving the record to `dispatched`;
        again with the same attempt for a turn already dispatched to this connector."""
        now = self._now()
        request = await self._request(turn)
        if isinstance(request, ToolTurnRequestedPayload):
            await self._send_tool_turn(connection, turn, request, first=first)
            return
        if first:
            moved = await self._storage.turns.transition(
                turn,
                TurnEvent.DISPATCH,
                now=now,
                changes={"connector_id": connection.connector_id.value, "dispatched_at": now},
            )
            if moved is None:
                return
            turn = moved
        else:
            await self._storage.turns.update_details(turn.turn_id, {"dispatched_at": now}, now)
        mcp = await self._session_access(connection, turn, request)
        start = TurnStart(
            turn_id=str(turn.turn_id),
            attempt=turn.attempt,
            thread_id=str(turn.thread_id),
            project_id=str(turn.project_id),
            request_entry_number=turn.request_entry,
            based_on_entry_number=request.based_on_entry,
            kind=request.turn_kind,
            step_key=request.step_key,
            route=request.route,
            permission_profile=request.permission_profile,
            agent_session=request.session,
            input=list(request.input),
            input_digest=request.input_digest,
            tools=request.tools,
            limits=request.limits,
            mcp=mcp,
            agent_setup=request.agent_setup,
        )
        await connection.send(outbound.turn_start(now, start))
        await self._events.publish(ThreadStateChanged(thread_id=turn.thread_id))

    async def _send_tool_turn(
        self,
        connection: ConnectorConnection,
        turn: TurnRecord,
        request: ToolTurnRequestedPayload,
        *,
        first: bool,
    ) -> None:
        now = self._now()
        if TOOL_RUNS_FEATURE not in connection.features or not isinstance(
            request.route, ToolRuntimeRoute
        ):
            await self._results.fail(
                turn,
                DmwError(
                    ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
                    "The host's connector does not run tools; update it to a version that "
                    "speaks tool_runs/1.",
                    details={"feature": TOOL_RUNS_FEATURE},
                ),
                provider_contact=ProviderContact.NONE,
            )
            await self._events.publish(ThreadStateChanged(thread_id=turn.thread_id))
            return
        reference = VersionRef.parse(request.run.tool)
        text = (await self._tool_files.tool_file(reference)).decode()
        run = request.run
        formats = {
            value.value.get("format")
            for value in run.inputs.values()
            if isinstance(value.value, dict)
        }
        has_versions = SOURCE_VERSION_FORMAT in formats
        has_scopes = "dmw-source-scope/1" in formats or has_versions
        if has_versions and SOURCE_VERSIONS_FEATURE not in connection.features:
            await self._results.fail(
                turn,
                DmwError(
                    ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
                    "Update the connector to one that supports source_versions/1 "
                    "to read a source version.",
                ),
                provider_contact=ProviderContact.NONE,
            )
            return
        if has_scopes and SOURCE_INPUTS_FEATURE not in connection.features:
            await self._results.fail(
                turn,
                DmwError(
                    ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
                    "Update the connector to one that supports source_inputs/1 "
                    "to read a source scope.",
                ),
                provider_contact=ProviderContact.NONE,
            )
            return
        if run.limits is None or request.permission_profile is None:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID, "An item tool turn names no limits or profile."
            )
        runtime = request.route.runtime
        tool = ToolRunRequest(
            tool=ToolFile(
                ref=run.tool,
                blob_id=str(reference.version),
                name=run.tool_name,
                file_name=f"{run.tool_name}{ToolRuntime(runtime.value).file_suffix}",
                text=text,
            ),
            runtime=runtime,
            model_use=run.model_use,
            model=run.model,
            parameters=dict(run.parameters),
            inputs=dict(run.inputs),
            outputs={
                name: ToolOutputDeclaration(kind=kind, upload=self._upload_of(kind))
                for name, kind in run.outputs.items()
            },
            limits=run.limits,
            run_digest=run.run_digest,
        )
        # Before the turn moves to dispatched, so nothing after the move can fail on them.
        provenance = await self._provenance(reference)
        library = await self._library(
            CollectionVersionRef.parse(request.versions_used.content_version), reference
        )
        if first:
            moved = await self._storage.turns.transition(
                turn,
                TurnEvent.DISPATCH,
                now=now,
                changes={"connector_id": connection.connector_id.value, "dispatched_at": now},
            )
            if moved is None:
                return
            turn = moved
        else:
            await self._storage.turns.update_details(turn.turn_id, {"dispatched_at": now}, now)
        access = (
            await self._output_upload(turn, connection)
            if has_scopes or any(kind in UPLOADED_VALUE_KINDS for kind in run.outputs.values())
            else None
        )
        start = ToolTurnStart(
            turn_id=str(turn.turn_id),
            attempt=turn.attempt,
            thread_id=str(turn.thread_id),
            project_id=str(turn.project_id),
            request_entry_number=turn.request_entry,
            based_on_entry_number=request.based_on_entry,
            step_key=request.step_key or AD_HOC_TOOL_RUN_KEY,
            route=request.route,
            permission_profile=request.permission_profile,
            tool=tool,
            input_digest=tool_input_digest(tool),
            output_upload=access
            if any(kind in UPLOADED_VALUE_KINDS for kind in run.outputs.values())
            else None,
            source_read=ToolOutputUpload(url=f"{access.url}/inputs", token=access.token)
            if has_scopes and access is not None
            else None,
            provenance=provenance,
            library=library,
            called_in=request.called_in
            if TOOL_RUNS_IN_TURN_FEATURE in connection.features
            else None,
        )
        await connection.send(outbound.turn_start(now, start))
        await self._events.publish(ThreadStateChanged(thread_id=turn.thread_id))

    async def _provenance(self, reference: VersionRef) -> ToolProvenance:
        review = await self._tool_files.item_review(reference)
        if review is None:
            return ToolProvenance(author=None, reviewers=[])
        names = await self._participants.display_names({review.author, *review.reviewers})
        return ToolProvenance(
            author=names.get(str(review.author), str(review.author)),
            reviewers=[names.get(str(user), str(user)) for user in review.reviewers],
        )

    async def _library(
        self, content_version: CollectionVersionRef, reference: VersionRef
    ) -> ToolLibrary | None:
        """The library version the tool comes from, kept per exact content version and tool
        version (both immutable); `None` for a project's own tool, or a library the
        protocol cannot carry, whose tools are then asked one by one."""
        key = (str(content_version), str(reference))
        if key in self._libraries:
            return self._libraries[key]
        found = await self._tool_files.tool_library(content_version, reference)
        library = None if found is None else await self._library_of(found)
        if len(self._libraries) >= _KEPT_LIBRARY_OFFERS:
            del self._libraries[next(iter(self._libraries))]
        self._libraries[key] = library
        return library

    async def _library_of(self, found: ToolLibraryView) -> ToolLibrary | None:
        name = await self._participants.project_name(found.project_id)
        provenances = await asyncio.gather(
            *(self._provenance(tool.reference) for tool in found.tools)
        )
        try:
            return ToolLibrary(
                project_id=str(found.project_id),
                name=name or str(found.project_id),
                version=str(found.version),
                tools=[
                    ToolLibraryTool(
                        tool=ToolFile(
                            ref=str(tool.reference),
                            blob_id=str(tool.reference.version),
                            name=tool.name,
                            file_name=f"{tool.name}{tool.runtime.file_suffix}",
                            text=tool.text,
                        ),
                        provenance=provenance,
                    )
                    for tool, provenance in zip(found.tools, provenances, strict=True)
                ],
            )
        except ValidationError:
            return None

    def _upload_of(self, kind: ValueKind) -> ToolOutputUploadDeclaration | None:
        upload = UPLOADED_VALUE_KINDS.get(kind)
        if upload is None:
            return None
        return ToolOutputUploadDeclaration(
            field=upload.field,
            media_type=upload.media_type,
            maximum_bytes=self._maximum_upload_bytes,
        )

    async def _output_upload(
        self, turn: TurnRecord, connection: ConnectorConnection
    ) -> ToolOutputUpload:
        """A fresh upload token for this attempt; an earlier one is revoked first."""
        await self._upload_tokens.revoke_turn(turn.turn_id)
        issued = await self._upload_tokens.issue(
            host=turn.host,
            project_id=turn.project_id,
            thread_id=turn.thread_id,
            turn_id=turn.turn_id,
            connector_id=connection.connector_id,
        )
        return ToolOutputUpload(url=f"{self._upload_url}/{turn.turn_id}", token=issued.token)

    async def _session_access(
        self, connection: ConnectorConnection, turn: TurnRecord, request: TurnRequestedPayload
    ) -> McpAccess | None:
        if request.session.mode is AgentSessionMode.CONTINUE:
            return None
        key = AgentSessionKey.parse(request.session.key)
        issued = await self._tokens.issue(
            host=turn.host,
            project_id=turn.project_id,
            thread_id=turn.thread_id,
            session_key=key,
            connector_id=connection.connector_id,
        )
        existing = await self._storage.sessions.find(key)
        if existing is None:
            await self._storage.sessions.insert(
                StoredAgentSession(
                    session_key=key.value,
                    thread_id=turn.thread_id.value,
                    project_id=turn.project_id.value,
                    connector_id=connection.connector_id.value,
                    route=request.route.model_dump(mode="json"),
                    permission_profile=request.permission_profile,
                    skill_servers=tuple(request.tools.skill_servers),
                    agent_setup=request.agent_setup,
                    isolated=request.session.mode is AgentSessionMode.ISOLATED,
                    state=AgentSessionState.ACTIVE,
                    opened_at=self._now(),
                    token_expires_at=issued.expires_at,
                    closed_at=None,
                    close_reason=None,
                    close_delivered=False,
                )
            )
        else:
            await self._storage.sessions.extend_token(key, issued.expires_at)
        return McpAccess(
            url=self._hub.policy.mcp_endpoint_url,
            token=issued.token,
            expires_at=format_timestamp(issued.expires_at),
        )

    async def _request(self, turn: TurnRecord) -> TurnRequestedPayload | ToolTurnRequestedPayload:
        stored = await self._storage.entries.find(turn.thread_id, turn.request_entry)
        payload = stored.entry().payload if stored is not None else None
        if not isinstance(
            payload, TurnRequestedPayload | ToolTurnRequestedPayload
        ) or payload.turn_id != str(turn.turn_id):
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's request entry is missing.")
        return payload
