"""Sending turns to the host's connector (threads.md T-11; connector-protocol.md).

A queued turn of a live Thread is dispatched when its attached connector is online: the
turn's record grants each `turn.start` first (`Offer`, moving it to `dispatched` the first
time), then the frame goes out, named by the message ID the record keeps. A `fresh`,
`isolated` or `resume` session gets its agent session record and a new MCP token scoped to
it; a `continue` turn gets none. Re-sending keeps the turn ID and attempt; `attempt` grows
only after a retriable rejection.

A tool run an agent turn called (`called_in`) goes to that turn's connector, not to the
Thread's current one, while that turn runs; once it has ended, the run fails unstarted.

A tool turn (processes.md P-6) goes out as a `ToolTurnStart` with the tool file read from
the content repository by its reference, only to a connector that agreed to `tool_runs/1`;
to any other it fails at once with `tool_runtime_unavailable`, reason `connector_outdated`,
as for any feature the run needs that its connector lacks. It names the tool version's
provenance and library (`tool_offers.py`). Built-in tool turns run on the server and are
never sent.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import UPLOADED_VALUE_KINDS, ToolRuntime
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, TurnId, generate_uuid7
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.input_features import unagreed_input
from dmw.threads.connector_hub.tool_offers import ToolOffers
from dmw.threads.connector_hub.tool_uploads import upload_declaration
from dmw.threads.domain.lifecycles import AgentSessionState, ThreadState, TurnState
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_control import Offer, Verdict
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.events import publish_state_changed
from dmw.threads.frozen_scopes.models import holds_record_units, holds_statements
from dmw.threads.frozen_scopes.versions import SOURCE_VERSION_FORMAT
from dmw.threads.persistence.sessions_offers import StoredAgentSession
from dmw.threads.protocol.tool_turns import (
    AD_HOC_TOOL_RUN_KEY,
    RECORD_UNITS_FEATURE,
    SOURCE_INPUTS_FEATURE,
    SOURCE_VERSIONS_FEATURE,
    STATEMENT_UNITS_FEATURE,
    TOOL_MODEL_PROVISIONING_FEATURE,
    TOOL_RUNS_FEATURE,
    TOOL_RUNS_IN_TURN_FEATURE,
    ToolFile,
    ToolModelLocation,
    ToolOutputDeclaration,
    ToolOutputUpload,
    ToolRunRequest,
    ToolRuntimeRoute,
    ToolTurnStart,
    tool_input_digest,
)
from dmw.threads.protocol.turns import McpAccess, TurnStart
from dmw.threads.protocol.values import format_timestamp

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ThreadId
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.connector_hub.tool_offers import ToolFiles
    from dmw.threads.connector_hub.tool_uploads import UploadLimits
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import (
        ParticipantDirectory,
        SessionTokens,
        ToolUploadTokens,
    )
    from dmw.threads.services.turns.turn_access import TurnAccess
    from dmw.threads.services.turns.turn_results import TurnResults


_CALLER_RUNNING: Final = frozenset({TurnState.DISPATCHED, TurnState.RUNNING})
"""States of an agent turn whose `run_tool` runs still start: on its connector, in its slot."""

_UNIT_KIND_FEATURES: Final = (
    (holds_statements, STATEMENT_UNITS_FEATURE, "accepted instance data"),
    (holds_record_units, RECORD_UNITS_FEATURE, "derived records"),
)
"""Frozen unit kinds an older connector refuses, the feature that reads each, and what it is."""


@final
class TurnSender:
    __slots__ = (
        "_access",
        "_events",
        "_hub",
        "_not_before",
        "_now",
        "_offers",
        "_results",
        "_storage",
        "_tokens",
        "_tool_files",
        "_upload_limits",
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
        upload_limits: UploadLimits,
        results: TurnResults,
        access: TurnAccess,
        now: Callable[[], datetime],
    ) -> None:
        self._access = access
        self._hub = hub
        self._storage = storage
        self._tokens = tokens
        self._events = events
        self._tool_files = tool_files
        self._offers = ToolOffers(tool_files, participants)
        self._upload_tokens = upload_tokens
        self._upload_url = upload_url
        self._upload_limits = upload_limits
        self._results = results
        self._now = now
        self._not_before: dict[TurnId, datetime] = {}

    def hold_back(self, turn_id: TurnId, until: datetime) -> None:
        """Do not send this turn again before `until` (the connector was busy)."""
        self._not_before[turn_id] = until

    async def dispatch_thread(self, thread_id: ThreadId) -> None:
        """Send a live Thread's queued turns: each to the connector the Thread is attached
        to, except a tool run an agent turn called, which goes to that turn's connector."""
        thread = await self._storage.threads.find(thread_id)
        if thread is None or thread.state is not ThreadState.LIVE:
            return
        # A deleted project's queued turns stay queued until a restore (F121).
        if await self._access.held(thread.project_id):
            return
        attached = (
            self._hub.connection(thread.attached_connector)
            if thread.attached_connector is not None
            else None
        )
        for turn in await self._storage.turns.list_of_thread(thread_id, [TurnState.QUEUED]):
            if turn.runs_on_server:
                continue
            not_before = self._not_before.get(turn.turn_id)
            if not_before is not None and self._now() < not_before:
                continue
            request = await self._request(turn)
            connection = attached
            if isinstance(request, ToolTurnRequestedPayload) and request.called_in is not None:
                connection = await self._caller_connection(turn, request.called_in)
            if connection is None:
                continue
            self._not_before.pop(turn.turn_id, None)
            await self._send(connection, turn, request)

    async def _caller_connection(
        self, turn: TurnRecord, called_in: str
    ) -> ConnectorConnection | None:
        """The connector of the agent turn that called the run, which runs it in that turn's
        slot, whatever the Thread is attached to now; `None` while it is offline. A run whose
        calling turn is no longer running in this Thread fails here, and goes nowhere else."""
        caller = await self._storage.turns.find(TurnId.parse(called_in))
        if (
            caller is not None
            and caller.thread_id == turn.thread_id
            and caller.project_id == turn.project_id
            and caller.state in _CALLER_RUNNING
            and caller.connector_id is not None
        ):
            return self._hub.connection(caller.connector_id)
        await self._results.fail(
            turn,
            DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The agent turn that asked for this tool run is no longer running, so the "
                "run does not start.",
                details={"called_in": called_in},
            ),
        )
        await publish_state_changed(self._events, self._storage.threads, turn.thread_id)
        return None

    async def offer(self, connection: ConnectorConnection, turn: TurnRecord) -> None:
        """Send `turn.start` if the turn's record grants it: the first time from `queued`, or
        again with the same attempt from `dispatched` to the same connector before it answered.
        The record decides, so a resend read before a cancel, an acceptance or a requeue
        sends nothing (T-11)."""
        await self._send(connection, turn, await self._request(turn))

    async def _send(
        self,
        connection: ConnectorConnection,
        turn: TurnRecord,
        request: TurnRequestedPayload | ToolTurnRequestedPayload,
    ) -> None:
        # In the turn's lane from the access check through the frame, so a cancel the record
        # decides meanwhile sends its frame after this one.
        async with self._hub.lane(turn.turn_id):
            await self._send_in_lane(connection, turn, request)

    async def _send_in_lane(
        self,
        connection: ConnectorConnection,
        turn: TurnRecord,
        request: TurnRequestedPayload | ToolTurnRequestedPayload,
    ) -> None:
        # Every send passes here, a retry and a reconnect's too (`TurnAccess`).
        sent_before = turn.state is TurnState.DISPATCHED
        if await self._access.refusal(turn.turn_id, sent_before=sent_before) is not None:
            return
        if isinstance(request, ToolTurnRequestedPayload):
            await self._send_tool_turn(connection, turn, request)
            return
        unagreed = unagreed_input(request, connection.features)
        if unagreed is not None:
            await self._results.fail(turn, unagreed)
            await publish_state_changed(self._events, self._storage.threads, turn.thread_id)
            return
        granted = await self._grant(connection, turn)
        if granted is None:
            return
        turn, start_message = granted
        now = self._now()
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
        await connection.send(outbound.turn_start(now, start, start_message))
        await publish_state_changed(self._events, self._storage.threads, turn.thread_id)

    async def _grant(
        self, connection: ConnectorConnection, turn: TurnRecord
    ) -> tuple[TurnRecord, str] | None:
        """The record as it grants the `turn.start` frame, with that frame's message ID;
        `None` if it grants none."""
        start_message = str(generate_uuid7())
        offer = Offer(
            connection.connector_id,
            turn.attempt,
            resend=turn.state is TurnState.DISPATCHED,
            start_message=start_message,
        )
        decision = await self._storage.turns.apply(turn.turn_id, offer, now=self._now())
        if decision.verdict is not Verdict.APPLIED:
            return None
        return decision.record, start_message

    async def _send_tool_turn(
        self,
        connection: ConnectorConnection,
        turn: TurnRecord,
        request: ToolTurnRequestedPayload,
    ) -> None:
        if TOOL_RUNS_FEATURE not in connection.features or not isinstance(
            request.route, ToolRuntimeRoute
        ):
            await self._refuse_older_connector(
                turn,
                connection,
                TOOL_RUNS_FEATURE,
                "The host's connector does not run tools; update it to a version that "
                "speaks tool_runs/1.",
            )
            await publish_state_changed(self._events, self._storage.threads, turn.thread_id)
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
            await self._refuse_older_connector(
                turn,
                connection,
                SOURCE_VERSIONS_FEATURE,
                "Update the connector to one that supports source_versions/1 "
                "to read a source version.",
            )
            return
        if has_scopes and SOURCE_INPUTS_FEATURE not in connection.features:
            await self._refuse_older_connector(
                turn,
                connection,
                SOURCE_INPUTS_FEATURE,
                "Update the connector to one that supports source_inputs/1 to read a source scope.",
            )
            return
        missing_unit_kind = next(
            (
                (feature, what)
                for holds, feature, what in _UNIT_KIND_FEATURES
                if feature not in connection.features
                and any(holds(value.value) for value in run.inputs.values())
            ),
            None,
        )
        if missing_unit_kind is not None:
            feature, what = missing_unit_kind
            await self._refuse_older_connector(
                turn,
                connection,
                feature,
                f"Update the connector to one that supports {feature} to read {what}.",
            )
            return
        # An older connector can't fetch the tool's model, so it is told apart from a fetch
        # that failed (`tool_model_unavailable`, vector-search.md V-4).
        if (
            run.model is not None
            and run.model.location is ToolModelLocation.LOCAL
            and TOOL_MODEL_PROVISIONING_FEATURE not in connection.features
        ):
            await self._refuse_older_connector(
                turn,
                connection,
                TOOL_MODEL_PROVISIONING_FEATURE,
                "This connector is older than the tool needs: once updated, it fetches "
                "the tool's embedding model by itself.",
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
                name: ToolOutputDeclaration(
                    kind=kind, upload=upload_declaration(kind, self._upload_limits)
                )
                for name, kind in run.outputs.items()
            },
            limits=run.limits,
            run_digest=run.run_digest,
        )
        # Before the record grants the frame, so nothing after it can fail on them.
        provenance = await self._offers.provenance(reference)
        library = await self._offers.library(
            CollectionVersionRef.parse(request.versions_used.content_version), reference
        )
        granted = await self._grant(connection, turn)
        if granted is None:
            return
        turn, start_message = granted
        now = self._now()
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
        await connection.send(outbound.turn_start(now, start, start_message))
        await publish_state_changed(self._events, self._storage.threads, turn.thread_id)

    async def _refuse_older_connector(
        self, turn: TurnRecord, connection: ConnectorConnection, feature: str, detail: str
    ) -> None:
        """Fails a tool turn its connector lacks `feature` for, unstarted. Its reason names the
        one remedy, an update (PK2-T1), and the connector the PC where it is due."""
        await self._results.fail(
            turn,
            DmwError(
                ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
                detail,
                details={
                    "reason": "connector_outdated",
                    "feature": feature,
                    "connector_id": str(connection.connector_id),
                },
            ),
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
        if not request.session.mode.opens_session:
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
                    isolated=request.session.mode.closes_after_turn,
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
