"""Sending a tool turn to the host's connector (processes.md P-6; the tool-agnostic connector).

To a connector that agreed to `tool_runs/2`, a tool turn goes out as a `ToolRunStart`: the tool
file read from the content repository by its reference, the tool SDK of this server, the
`request.json` that SDK reads, the workspace files to copy and each frozen input as a file set
by digest. The connector stages them and runs the tool; it knows no content kind, value kind,
input format or SDK function.

To any other connector it fails at once with `tool_runtime_unavailable`, reason
`connector_outdated`, as for any feature the run needs that its connector lacks: a connector
of `tool_runs/1` gets no tool turn from this server (decision O-1, 3 Nov). The start names the
tool version's provenance and library (`tool_offers.py`). Built-in tool turns run on the server
and are never sent.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.public.process import ToolRuntime
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.tool_offers import ToolOffers
from dmw.threads.connector_hub.tool_uploads import upload_declaration
from dmw.threads.events import publish_state_changed
from dmw.threads.protocol.tool_runs import (
    TOOL_RUNS_V2_FEATURE,
    SdkFile,
    ToolApproval,
    ToolRun,
    ToolRunOutputDeclaration,
    ToolRunRequestFile,
    ToolRunSdk,
    ToolRunStart,
    tool_run_input_digest,
)
from dmw.threads.protocol.tool_turns import (
    AD_HOC_TOOL_RUN_KEY,
    TOOL_MODEL_PROVISIONING_FEATURE,
    TOOL_RUNS_IN_TURN_FEATURE,
    ToolFile,
    ToolModelLocation,
    ToolOutputUpload,
    ToolRuntimeRoute,
)
from dmw.threads.tool_runs.request_document import request_text, workspace_file_inputs
from dmw.threads.tool_runs.sdk_files import tool_sdk

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.tool_offers import ToolFiles
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.frozen_scopes.file_sets import FileSets
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ConnectorIdentity, ParticipantDirectory, ToolUploadTokens
    from dmw.threads.services.tool_turns.tool_uploads import UploadLimits
    from dmw.threads.services.turns.turn_results import TurnResults

    type Grant = Callable[
        [ConnectorConnection, TurnRecord], Awaitable[tuple[TurnRecord, str] | None]
    ]
    """The turn's record granting its `turn.start` frame, with that frame's message ID."""


@final
class ToolTurnSender:
    """Sends one tool turn to the connector that runs it, in the turn's lane (`TurnSender`)."""

    __slots__ = (
        "_connectors",
        "_events",
        "_file_sets",
        "_grant",
        "_now",
        "_offers",
        "_results",
        "_storage",
        "_tool_files",
        "_upload_limits",
        "_upload_tokens",
        "_upload_url",
    )

    def __init__(  # noqa: PLR0913 - collaborators, then the rest by keyword
        self,
        storage: ThreadsStorage,
        events: EventBus,
        *,
        tool_files: ToolFiles,
        participants: ParticipantDirectory,
        connectors: ConnectorIdentity,
        file_sets: FileSets,
        upload_tokens: ToolUploadTokens,
        upload_url: str,
        upload_limits: UploadLimits,
        results: TurnResults,
        grant: Grant,
        now: Callable[[], datetime],
    ) -> None:
        self._storage = storage
        self._events = events
        self._connectors = connectors
        self._tool_files = tool_files
        self._offers = ToolOffers(tool_files, participants)
        self._file_sets = file_sets
        self._upload_tokens = upload_tokens
        self._upload_url = upload_url
        self._upload_limits = upload_limits
        self._results = results
        self._grant = grant
        self._now = now

    async def send(
        self, connection: ConnectorConnection, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> None:
        route = request.route
        if TOOL_RUNS_V2_FEATURE not in connection.features or not isinstance(
            route, ToolRuntimeRoute
        ):
            await self._refuse_older_connector(
                turn,
                connection,
                TOOL_RUNS_V2_FEATURE,
                "The host's connector does not run tools from this server; update it to a "
                "version that speaks tool_runs/2.",
            )
            return
        # An older connector can't fetch the tool's model, so it is told apart from a fetch
        # that failed (`tool_model_unavailable`, vector-search.md V-4).
        model = request.run.model
        if (
            model is not None
            and model.location is ToolModelLocation.LOCAL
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
        await self._send_tool_run(connection, turn, request, route)

    async def _send_tool_run(
        self,
        connection: ConnectorConnection,
        turn: TurnRecord,
        request: ToolTurnRequestedPayload,
        route: ToolRuntimeRoute,
    ) -> None:
        """`tool_runs/2`: everything the run needs, as files and limits."""
        profile = request.permission_profile
        if request.run.limits is None or profile is None:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID, "An item tool turn names no limits or profile."
            )
        reference = VersionRef.parse(request.run.tool)
        if reference.item_id in await self._connectors.switched_off_tools(connection.connector_id):
            await self._refuse_switched_off(turn, connection)
            return
        text = (await self._tool_files.tool_file(reference)).decode()
        run = await self._run(request, route, reference, text)
        # Before the record grants the frame, so nothing after it can fail on them.
        provenance = await self._offers.provenance(reference)
        library = await self._offers.library(
            CollectionVersionRef.parse(request.versions_used.content_version), reference
        )
        approval = ToolApproval(await self._connectors.tool_approval(connection.connector_id))
        granted = await self._grant(connection, turn)
        if granted is None:
            return
        turn, start_message = granted
        uploads = any(output.upload is not None for output in run.outputs.values())
        access = await self._output_upload(turn, connection) if uploads or run.file_sets else None
        start = ToolRunStart(
            turn_id=str(turn.turn_id),
            attempt=turn.attempt,
            thread_id=str(turn.thread_id),
            project_id=str(turn.project_id),
            request_entry_number=turn.request_entry,
            based_on_entry_number=request.based_on_entry,
            step_key=request.step_key or AD_HOC_TOOL_RUN_KEY,
            route=route,
            permission_profile=profile,
            run=run,
            input_digest=tool_run_input_digest(run),
            approval=approval,
            called_in=request.called_in
            if TOOL_RUNS_IN_TURN_FEATURE in connection.features
            else None,
            output_upload=access if uploads else None,
            file_read=ToolOutputUpload(url=f"{access.url}/files", token=access.token)
            if run.file_sets and access is not None
            else None,
            provenance=provenance,
            library=library,
        )
        await connection.send(outbound.turn_start(self._now(), start, start_message))
        await publish_state_changed(self._events, self._storage.threads, turn.thread_id)

    async def _run(
        self,
        request: ToolTurnRequestedPayload,
        route: ToolRuntimeRoute,
        reference: VersionRef,
        text: str,
    ) -> ToolRun:
        plan = request.run
        if plan.limits is None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "An item tool turn names no limits.")
        suffix = ToolRuntime(route.runtime.value).file_suffix
        file_sets = {
            name: found
            for name, value in plan.inputs.items()
            if (found := await self._file_sets.reference(value.value)) is not None
        }
        sdk = tool_sdk(suffix)
        return ToolRun(
            tool=ToolFile(
                ref=plan.tool,
                blob_id=str(reference.version),
                name=plan.tool_name,
                file_name=f"{plan.tool_name}{suffix}",
                text=text,
            ),
            runtime=route.runtime,
            model_use=plan.model_use,
            model=plan.model,
            limits=plan.limits,
            run_digest=plan.run_digest,
            outputs={
                name: ToolRunOutputDeclaration(upload=upload_declaration(kind, self._upload_limits))
                for name, kind in plan.outputs.items()
            },
            sdk=ToolRunSdk(
                version=sdk.version,
                files=[SdkFile(name=file.name, text=file.text) for file in sdk.files],
            ),
            request=ToolRunRequestFile(text=request_text(plan, file_set_inputs=file_sets)),
            workspace_files=workspace_file_inputs(plan),
            file_sets=file_sets,
        )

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
        await publish_state_changed(self._events, self._storage.threads, turn.thread_id)

    async def _refuse_switched_off(self, turn: TurnRecord, connection: ConnectorConnection) -> None:
        """Fails a tool turn whose tool the PC's owner switched off there, unstarted: their own
        choice in the PC's settings, never a prompt (Johannes, 14 Dec 13:20)."""
        await self._results.fail(
            turn,
            DmwError(
                ErrorCode.ITEM_TOOLS_DENIED,
                "This tool is switched off on the host's PC. Its owner switches it back on in the "
                "PC's settings, or the step runs on another PC.",
                details={
                    "reason": "switched_off_on_pc",
                    "connector_id": str(connection.connector_id),
                },
            ),
        )
        await publish_state_changed(self._events, self._storage.threads, turn.thread_id)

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
