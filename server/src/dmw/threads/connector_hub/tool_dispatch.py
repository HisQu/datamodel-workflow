"""Sending a tool turn to the host's connector (processes.md P-6; the tool-agnostic connector).

To a connector that agreed to `tool_runs/2`, a tool turn goes out as a `ToolRunStart`: the tool
file read from the content repository by its reference, the tool SDK of this server, the
`request.json` that SDK reads, the workspace files to copy and each frozen input as a file set
by digest. The connector stages them and runs the tool; it knows no content kind, value kind,
input format or SDK function.

To a connector that agreed only to `tool_runs/1`, the turn still goes out as a `ToolTurnStart`
until that path is retired. To any other it fails at once with `tool_runtime_unavailable`,
reason `connector_outdated`, as for any feature the run needs that its connector lacks. Both
name the tool version's provenance and library (`tool_offers.py`). Built-in tool turns run on
the server and are never sent.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.public.process import UPLOADED_VALUE_KINDS, ToolRuntime
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.tool_offers import ToolOffers
from dmw.threads.connector_hub.tool_uploads import upload_declaration
from dmw.threads.connector_hub.unit_features import missing_unit_feature
from dmw.threads.events import publish_state_changed
from dmw.threads.frozen_scopes.versions import SOURCE_VERSION_FORMAT
from dmw.threads.protocol.tool_runs import (
    TOOL_RUNS_V2_FEATURE,
    SdkFile,
    ToolRun,
    ToolRunOutputDeclaration,
    ToolRunRequestFile,
    ToolRunSdk,
    ToolRunStart,
    tool_run_input_digest,
)
from dmw.threads.protocol.tool_turns import (
    AD_HOC_TOOL_RUN_KEY,
    SOURCE_INPUTS_FEATURE,
    SOURCE_VERSIONS_FEATURE,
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
    from dmw.threads.ports import ParticipantDirectory, ToolUploadTokens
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
        if TOOL_RUNS_V2_FEATURE in connection.features and isinstance(route, ToolRuntimeRoute):
            await self._send_tool_run(connection, turn, request, route)
            return
        await self._send_tool_turn(connection, turn, request)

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
        text = (await self._tool_files.tool_file(reference)).decode()
        run = await self._run(request, route, reference, text)
        # Before the record grants the frame, so nothing after it can fail on them.
        provenance = await self._offers.provenance(reference)
        library = await self._offers.library(
            CollectionVersionRef.parse(request.versions_used.content_version), reference
        )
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
        missing_unit_kind = missing_unit_feature(
            (value.value for value in run.inputs.values()), connection.features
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
