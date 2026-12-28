"""The connector hub, built once and connected to what sends through it: the runner's turns, the
readers' access and the services' `ServiceContext.hub`."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from dmw.threads.connector_hub.dispatch import TurnSender
from dmw.threads.connector_hub.handlers import HandlerParts, MessageHandlers
from dmw.threads.connector_hub.hub import ConnectorHub, HubPolicy
from dmw.threads.connector_hub.maintenance import HubMaintenance, MaintenanceParts
from dmw.threads.connector_hub.tool_approvals import ToolApprovals

if TYPE_CHECKING:
    from dmw.kernel.config import ThreadsSettings
    from dmw.threads.frozen_scopes.file_sets import FileSets
    from dmw.threads.ports import (
        ConnectorIdentity,
        ParticipantDirectory,
        SessionTokens,
        ToolUploadTokens,
    )
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.tool_turns.tool_turn_results import ToolTurnResults
    from dmw.threads.services.tool_turns.tool_uploads import UploadLimits
    from dmw.threads.services.turns.turn_access import TurnAccess

BUSY_RETRY_AFTER: Final = timedelta(seconds=5)


@dataclass(frozen=True, slots=True)
class ConnectorServices:
    hub: ConnectorHub
    maintenance: HubMaintenance
    tool_approvals: ToolApprovals


def build_connector_services(  # noqa: PLR0913 - the parts, by keyword
    context: ServiceContext,
    settings: ThreadsSettings,
    *,
    hosting: Hosting,
    identity: ConnectorIdentity,
    tokens: SessionTokens,
    upload_tokens: ToolUploadTokens,
    upload_limits: UploadLimits,
    participants: ParticipantDirectory,
    file_sets: FileSets,
    tool_results: ToolTurnResults,
    access: TurnAccess,
) -> ConnectorServices:
    hub_settings = settings.connector_hub
    hub = ConnectorHub(
        policy=HubPolicy(
            mcp_endpoint_url=f"{hub_settings.public_origin}{settings.mcp_endpoint.path}",
            heartbeat_interval_seconds=hub_settings.heartbeat_interval_seconds,
            missed_heartbeats_before_offline=hub_settings.missed_heartbeats_before_offline,
            authentication_timeout_seconds=hub_settings.authentication_timeout_seconds,
            maximum_frame_bytes=hub_settings.maximum_frame_bytes,
            supported_protocol_versions=hub_settings.supported_protocol_versions,
            dispatch_timeout=timedelta(seconds=hub_settings.turn_dispatch_timeout_seconds),
            host_offline_grace=timedelta(seconds=settings.host_offline_grace_seconds),
            turn_orphan_timeout=timedelta(seconds=settings.turn_orphan_timeout_seconds),
            reattach_on_reconnect=settings.reattach_on_reconnect,
            busy_retry_after=BUSY_RETRY_AFTER,
        ),
        identity=identity,
        tokens=tokens,
        storage=context.storage,
        presence=context.presence,
        now=context.now,
    )
    sender = TurnSender(
        hub,
        context.storage,
        tokens,
        context.events,
        tool_files=context.content.process_items,
        participants=participants,
        connectors=identity,
        file_sets=file_sets,
        upload_tokens=upload_tokens,
        upload_url=f"{hub_settings.public_origin}{settings.tools.upload_path}",
        upload_limits=upload_limits,
        results=context.results,
        access=access,
        now=context.now,
    )
    hub.connect(
        MessageHandlers(
            HandlerParts(
                hub=hub,
                sender=sender,
                storage=context.storage,
                results=context.results,
                tool_results=tool_results,
                runner=context.runner,
                hosting=hosting,
                identity=identity,
                tokens=tokens,
                events=context.events,
                now=context.now,
            )
        ),
        sender,
    )
    context.runner.connect_dispatcher(hub)
    access.connect(hub, context.runner)
    context.hub = hub
    return ConnectorServices(
        hub=hub,
        maintenance=HubMaintenance(
            MaintenanceParts(
                hub=hub,
                sender=sender,
                storage=context.storage,
                presence=context.presence,
                hosting=hosting,
                results=context.results,
                runner=context.runner,
                now=context.now,
            )
        ),
        tool_approvals=ToolApprovals(
            hub=hub,
            sender=sender,
            storage=context.storage,
            runner=context.runner,
            now=context.now,
        ),
    )
