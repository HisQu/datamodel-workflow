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
version first runs there (security review H-1). Built-in tool turns run on the server and
are never sent.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, final

from dmw.content import UPLOADED_VALUE_KINDS, ToolRuntime
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey
from dmw.kernel.refs import VersionRef
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.protocol.tool_turns import (
    SOURCE_INPUTS_FEATURE,
    TOOL_RUNS_FEATURE,
    ToolFile,
    ToolOutputDeclaration,
    ToolOutputUpload,
    ToolOutputUploadDeclaration,
    ToolProvenance,
    ToolRunRequest,
    ToolRuntimeRoute,
    ToolTurnStart,
    tool_input_digest,
)
from dmw.threads.connector_hub.protocol.turns import (
    AgentSessionMode,
    McpAccess,
    ProviderContact,
    TurnStart,
)
from dmw.threads.connector_hub.protocol.values import format_timestamp
from dmw.threads.domain.lifecycles import AgentSessionState, ThreadState, TurnEvent, TurnState
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.events import ThreadStateChanged
from dmw.threads.persistence.hosting import StoredAgentSession

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.content import ItemReview, ValueKind
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ThreadId, TurnId
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.ports import ParticipantDirectory, SessionTokens, ToolUploadTokens
    from dmw.threads.service.turn_results import TurnResults


class ToolFiles(Protocol):
    """Module B's tool files, by reference."""

    async def tool_file(self, reference: VersionRef) -> bytes: ...

    async def item_review(self, reference: VersionRef) -> ItemReview | None: ...


@final
class TurnSender:
    __slots__ = (
        "_events",
        "_hub",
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
        has_scopes = any(
            isinstance(value.value, dict) and value.value.get("format") == "dmw-source-scope/1"
            for value in run.inputs.values()
        )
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
            step_key=request.step_key,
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
            provenance=await self._provenance(reference),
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
