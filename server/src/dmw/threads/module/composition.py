"""`build_threads_module`: module C's services wired together into `ThreadsModule`, no I/O.

Module C imports B, D and the kernel only. What it needs of module A (connector
identities, scoped tokens, display names) arrives through the ports in `ports.py`, which
the composition root fills in.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.events import ChangeSetOutcomeRecorded, ConnectorRevoked, ProjectLifecycleChanged
from dmw.threads.batches import build_batch_runs
from dmw.threads.batches.services.step_runs import PlanUnitRuns
from dmw.threads.capabilities.overrides import load_installation_rules
from dmw.threads.capabilities.route_check import CapabilityChecker
from dmw.threads.connector_hub.dispatch import TurnSender
from dmw.threads.connector_hub.handlers import HandlerParts, MessageHandlers
from dmw.threads.connector_hub.hub import ConnectorHub, HubPolicy
from dmw.threads.connector_hub.maintenance import HubMaintenance, MaintenanceParts
from dmw.threads.connector_hub.tool_approvals import ToolApprovals
from dmw.threads.events import (
    ApprovedTurnStarted,
    ThreadEntryAppended,
    ThreadListingChanged,
    ThreadPlacementChanged,
    ThreadStateChanged,
    TurnProgressed,
)
from dmw.threads.frozen_scopes.file_sets import FileSets
from dmw.threads.frozen_scopes.service import SourceInputs
from dmw.threads.import_retirements.persistence.records import ImportedRunRecords
from dmw.threads.knowledge_recording.wiring import build_knowledge_recording
from dmw.threads.live.hub import LiveHub, LivePolicy
from dmw.threads.memories import MEMORY_REPLY_TOOLS, build_thread_memories
from dmw.threads.memories.services.memory_threads import MemoryThreads
from dmw.threads.memories.services.step_answers import MemoryStepAnswers
from dmw.threads.module.facade import ThreadsModule
from dmw.threads.module.run_removals import build_run_removals
from dmw.threads.persistence.storage import ThreadsStorage
from dmw.threads.preparation.preamble import check_preamble_method
from dmw.threads.preparation.selector_reads import SelectorReader
from dmw.threads.preparation.selector_values import SelectorValueReader
from dmw.threads.preparation.tool_turns import ToolPreparationPolicy, ToolTurnBuilder
from dmw.threads.preparation.turn_builder import TurnBuilder
from dmw.threads.preparation.turn_policy import PreparationPolicy
from dmw.threads.protocol.draft_messages import draft_read_limit
from dmw.threads.run_erasure.persistence.records import ErasureRecords
from dmw.threads.run_removal.persistence.records import RunRecords
from dmw.threads.screening import SecretScreening
from dmw.threads.services.dependencies import ServiceContext, ThreadsPolicy
from dmw.threads.services.mcp_calls.annotation_proposals import ContentAnnotationProposals
from dmw.threads.services.mcp_calls.mcp_tool_calls import ToolSupport
from dmw.threads.services.mcp_calls.tool_runs import AgentToolRuns
from dmw.threads.services.run_visibility import RunVisibility
from dmw.threads.services.thread_actions.change_set_reviews import ChangeSetReviewAnswers
from dmw.threads.services.thread_actions.conversation import Conversation
from dmw.threads.services.thread_actions.imports import ThreadImports
from dmw.threads.services.thread_actions.last_hosts import LastHostRecorder
from dmw.threads.services.thread_actions.maintained_rebuilds import MaintainedRebuilds
from dmw.threads.services.thread_actions.offers import Offers
from dmw.threads.services.thread_actions.placements import ThreadPlacements
from dmw.threads.services.thread_actions.review_outcomes import ReviewOutcomes
from dmw.threads.services.thread_actions.source_updates import SourceUpdates
from dmw.threads.services.thread_actions.thread_control import Hosting
from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
from dmw.threads.services.thread_actions.workflow_switches import WorkflowSwitches
from dmw.threads.services.thread_log.log import ThreadLog
from dmw.threads.services.thread_reads.automatic_hosting import AutomaticHosting
from dmw.threads.services.thread_reads.reads import ThreadReads
from dmw.threads.services.thread_reads.route_options import RouteOptions
from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaims
from dmw.threads.services.tool_turns.builtin_tools import BuiltinToolRunner
from dmw.threads.services.tool_turns.memory_cleanup_tools import MemoryCleanupTools
from dmw.threads.services.tool_turns.tool_proposals import ToolProposals
from dmw.threads.services.tool_turns.tool_turn_results import ToolTurnResults
from dmw.threads.services.tool_turns.tool_uploads import ToolUploads, UploadLimits
from dmw.threads.services.turns.outlines import OutlineReader
from dmw.threads.services.turns.presence import ConnectorPresence
from dmw.threads.services.turns.project_restores import ProjectRestores
from dmw.threads.services.turns.runner import Runner
from dmw.threads.services.turns.runner_parts import RunnerParts
from dmw.threads.services.turns.sessions import SessionPolicy
from dmw.threads.services.turns.turn_access import TurnAccess
from dmw.threads.services.turns.turn_results import TurnResults
from dmw.threads.services.turns.wakes import RunnerWakes
from dmw.threads.workflow_saving.service import WorkflowSaving

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.content import ContentModule
    from dmw.kernel.config import ThreadsSettings
    from dmw.kernel.events import EventBus
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.knowledge_recording.service import KnowledgeDataIntake
    from dmw.threads.ports import (
        AcceptedInstanceDataReads,
        AutoSettlePolicies,
        ChangeSetCuration,
        ConnectorIdentity,
        DraftPullRequests,
        LibraryPinPermission,
        MemoryPermissions,
        ParticipantDirectory,
        PeoplePermissions,
        ProjectReaders,
        ReasoningLevelPreferences,
        RemovedProjects,
        ResultCuration,
        RunPermissions,
        RunResultErasure,
        SessionTokens,
        ToolUploadTokens,
    )
    from dmw.threads.services.tool_turns.release_effects import KnowledgeReleases

TURN_MARGIN: Final = timedelta(minutes=5)
"""A continued session's token must outlive the turn's timeout by this much (T-5)."""
BUSY_RETRY_AFTER: Final = timedelta(seconds=5)


def build_threads_module(  # noqa: PLR0913, PLR0915 - the composition root: every port by keyword
    connection: DatabaseConnection,
    settings: ThreadsSettings,
    *,
    content: ContentModule,
    events: EventBus,
    identity: ConnectorIdentity,
    tokens: SessionTokens,
    upload_tokens: ToolUploadTokens,
    participants: ParticipantDirectory,
    knowledge: KnowledgeDataIntake,
    now: Callable[[], datetime],
    server_version: str,
    memory_permissions: MemoryPermissions,
    project_readers: ProjectReaders,
    run_results: RunResultErasure | None = None,
    reasoning_levels: ReasoningLevelPreferences | None = None,
    library_pin_permission: LibraryPinPermission | None = None,
    change_set_curation: ChangeSetCuration | None = None,
    result_curation: ResultCuration | None = None,
    people_permissions: PeoplePermissions | None = None,
    auto_settle: AutoSettlePolicies | None = None,
    releases: KnowledgeReleases | None = None,
    run_permissions: RunPermissions | None = None,
    draft_pull_requests: DraftPullRequests | None = None,
    accepted_instance_data: AcceptedInstanceDataReads | None = None,
    removed_projects: RemovedProjects | None = None,
) -> ThreadsModule:
    check_preamble_method(settings.default_history_preamble)
    hub_settings = settings.connector_hub
    mcp = settings.mcp_endpoint
    screening = SecretScreening(settings.secret_patterns)
    storage = ThreadsStorage(connection, screening)
    log = ThreadLog(storage, events=events, now=now, retry_limit=settings.append_retry_limit)
    results = TurnResults(storage, log, screening, events=events, now=now)
    access = TurnAccess(project_readers, storage, results, removed_projects)
    capabilities = CapabilityChecker(
        content,
        content.capability_vocabulary,
        load_installation_rules(settings.capability_overrides_file, content.capability_vocabulary),
    )
    outlines = OutlineReader(content)
    selectors = SelectorReader(content, storage)
    source_inputs = SourceInputs(
        content,
        storage,
        access=access,
        directory=Path(settings.tools.upload_directory).parent / "source-inputs",
        maximum_units=settings.tools.maximum_scope_units,
        knowledge=accepted_instance_data,
    )
    file_sets = FileSets(source_inputs, content, directory=source_inputs.manifest_directory)
    saving_permissions = memory_permissions if settings.memories.enabled else None
    builder = TurnBuilder(
        content,
        selectors,
        PreparationPolicy(
            maximum_turn_input_bytes=settings.maximum_turn_input_bytes,
            maximum_draft_bytes=draft_read_limit(hub_settings.maximum_frame_bytes),
            characters_per_token=settings.preparation.estimated_characters_per_token,
            default_timeout_seconds=settings.default_turn_timeout_seconds,
            default_maximum_tool_rounds=settings.default_maximum_tool_rounds,
            server_version=server_version,
        ),
        saving_permissions,
        reasoning_levels,
    )
    runner = Runner(
        RunnerParts(
            storage=storage,
            log=log,
            outlines=outlines,
            tool_builder=ToolTurnBuilder(
                content,
                selectors,
                SelectorValueReader(content, source_inputs),
                ToolPreparationPolicy(
                    maximum_inline_input_bytes=settings.tools.maximum_inline_input_bytes,
                    default_tool_timeout_seconds=settings.tools.default_tool_timeout_seconds,
                    server_version=server_version,
                ),
            ),
            builder=builder,
            content=content,
            capabilities=capabilities,
            participants=participants,
            session_policy=SessionPolicy(
                token_lifetime=timedelta(minutes=mcp.token_lifetime_minutes),
                turn_margin=timedelta(seconds=settings.default_turn_timeout_seconds) + TURN_MARGIN,
            ),
            events=events,
            now=now,
            maximum_skill_folder_bytes=mcp.maximum_skill_folder_bytes,
            removed_projects=removed_projects,
        )
    )
    upload_limits = UploadLimits(
        whole=settings.tools.maximum_upload_bytes,
        streamed=settings.tools.maximum_streamed_upload_bytes,
    )
    tool_uploads = ToolUploads(
        storage, directory=Path(settings.tools.upload_directory), limits=upload_limits
    )
    tool_results = ToolTurnResults(
        storage=storage,
        log=log,
        content=content,
        results=results,
        proposals=ToolProposals(content, tool_uploads, library_pin_permission),
        uploads=tool_uploads,
        upload_tokens=upload_tokens,
        screening=screening,
        maximum_output_bytes=settings.tools.maximum_inline_output_bytes,
    )
    results.connect_tool_entries(tool_results)
    builtin_claims = BuiltinTurnClaims(
        storage,
        events,
        lease=timedelta(seconds=settings.tools.builtin_lease_seconds),
        now=now,
    )
    builtin_tools = BuiltinToolRunner(
        storage=storage,
        source_inputs=source_inputs,
        content=content,
        results=tool_results,
        turn_results=results,
        log=log,
        curation=change_set_curation,
        claims=builtin_claims,
        releases=releases,
        run_permissions=run_permissions,
        draft_pull_requests=draft_pull_requests,
        server_version=server_version,
        now=now,
    )
    runner.connect_server_tools(builtin_tools)
    wakes = RunnerWakes(runner)
    presence = ConnectorPresence(started_at=now())
    context = ServiceContext(
        storage=storage,
        log=log,
        runner=runner,
        wakes=wakes,
        results=results,
        outlines=outlines,
        content=content,
        screening=screening,
        presence=presence,
        policy=ThreadsPolicy.of(
            settings, default_reply_tools=MEMORY_REPLY_TOOLS if settings.memories.enabled else ()
        ),
        events=events,
        now=now,
        removed_projects=removed_projects,
        run_permissions=run_permissions,
    )
    starts = ThreadStarts(context, visibility := RunVisibility(storage, people_permissions))
    automatic_hosting = AutomaticHosting(
        context,
        options := RouteOptions(context, capabilities, saving_permissions, reasoning_levels),
    )
    hosting = Hosting(context, starts, automatic_hosting.settings_on)
    hub = ConnectorHub(
        policy=HubPolicy(
            mcp_endpoint_url=f"{hub_settings.public_origin}{mcp.path}",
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
        storage=storage,
        presence=presence,
        now=now,
    )
    sender = TurnSender(
        hub,
        storage,
        tokens,
        events,
        tool_files=content.process_items,
        participants=participants,
        connectors=identity,
        file_sets=file_sets,
        upload_tokens=upload_tokens,
        upload_url=f"{hub_settings.public_origin}{settings.tools.upload_path}",
        upload_limits=upload_limits,
        results=results,
        access=access,
        now=now,
    )
    hub.connect(
        MessageHandlers(
            HandlerParts(
                hub=hub,
                sender=sender,
                storage=storage,
                results=results,
                tool_results=tool_results,
                runner=runner,
                hosting=hosting,
                identity=identity,
                tokens=tokens,
                events=events,
                now=now,
            )
        ),
        sender,
    )
    runner.connect_dispatcher(hub)
    access.connect(hub, runner)
    context.hub = hub
    reads = ThreadReads(context, visibility)
    memories = build_thread_memories(
        connection,
        settings.memories,
        reads=reads,
        screening=screening,
        permissions=memory_permissions,
        characters_per_token=settings.preparation.estimated_characters_per_token,
        now=now,
    )
    builder.connect_memories(memories.memories)
    builtin_tools.connect_memory_cleanup(MemoryCleanupTools(memories.cleanup, memory_permissions))
    live = LiveHub(reads, LivePolicy.of(settings), people_permissions)
    memory_answers = MemoryStepAnswers(memories.memories, storage)
    placements = ThreadPlacements(
        context,
        events,
        permissions=people_permissions,
        memory_answers=memory_answers,
        auto_settle=auto_settle,
    )
    events.subscribe(ThreadEntryAppended, LastHostRecorder(context).on_entry_appended)
    # A placement write is announced on its own (ThreadPlacementChanged), so the order of
    # these two doesn't decide what a browser sees (Sol S5).
    events.subscribe(ThreadEntryAppended, placements.on_entry_appended)
    events.subscribe(ApprovedTurnStarted, placements.on_approved_turn_started)
    events.subscribe(ThreadPlacementChanged, live.on_placement_changed)
    events.subscribe(ThreadEntryAppended, live.on_entry_appended)
    events.subscribe(ThreadStateChanged, live.on_state_changed)
    events.subscribe(ThreadListingChanged, live.on_listing_changed)
    events.subscribe(TurnProgressed, live.on_turn_progressed)
    if removed_projects is not None:
        # A restored project's Threads go on from where its deletion held them (F121).
        restores = ProjectRestores(runner, storage, removed_projects)
        events.subscribe(ProjectLifecycleChanged, restores.on_lifecycle_changed)
    events.subscribe(ConnectorRevoked, hub.on_connector_revoked)
    recording = build_knowledge_recording(
        context=context,
        content=content,
        reads=reads,
        knowledge=knowledge,
        curation=result_curation,
        starts=starts,
        events=events,
    )
    change_set_reviews = ChangeSetReviewAnswers(context, change_set_curation)
    conversation = Conversation(
        context,
        maximum_output_items=mcp.maximum_annotations_per_submission,
        reviews=change_set_reviews,
        memory_answers=memory_answers,
        acceptances=recording.acceptances,
        releases=releases,
    )
    batches = build_batch_runs(
        connection,
        settings.batches,
        context=context,
        starts=starts,
        source_inputs=source_inputs,
        hosting=hosting,
        conversation=conversation,
    )
    events.subscribe(
        ThreadEntryAppended,
        ContentAnnotationProposals(context, grouping=batches.chunks).on_entry_appended,
    )
    review_outcomes = ReviewOutcomes(context, change_set_reviews)
    events.subscribe(ChangeSetOutcomeRecorded, review_outcomes.on_outcome_recorded)
    events.subscribe(ThreadEntryAppended, batches.scheduler.on_entry_appended)
    batch_steps = PlanUnitRuns(builtin_claims)
    batch_steps.connect(batches, context, knowledge)
    builtin_tools.connect_batches(batch_steps)
    recording.acceptances.connect_batches(batch_steps)
    batches.scheduler.connect_parent(builtin_tools)
    removals = build_run_removals(
        context,
        run_records=RunRecords(connection),
        erasure_records=ErasureRecords(connection),
        imported_records=ImportedRunRecords(connection),
        hosting=hosting,
        knowledge=knowledge,
        run_results=run_results,
        uploads=tool_uploads,
    )
    tool_support = ToolSupport(context, mcp)
    results.connect_checked_drafts(tool_support.instance_data)
    return ThreadsModule(
        settings=settings,
        storage=storage,
        starts=starts,
        conversation=conversation,
        hosting=hosting,
        switches=WorkflowSwitches(context, starts, batches.reads.runs_in_batch),
        offers=Offers(context, starts),
        reads=reads,
        placements=placements,
        route_options=options,
        automatic_hosting=automatic_hosting,
        tool_support=tool_support,
        tool_runs=AgentToolRuns(context, wait_seconds=mcp.run_tool_wait_seconds),
        tool_approvals=ToolApprovals(
            hub=hub, sender=sender, storage=storage, runner=runner, now=now
        ),
        connector_hub=hub,
        live=live,
        presence=presence,
        maintenance=HubMaintenance(
            MaintenanceParts(
                hub=hub,
                sender=sender,
                storage=storage,
                presence=presence,
                hosting=hosting,
                results=results,
                runner=runner,
                now=now,
            )
        ),
        runner=runner,
        wakes=wakes,
        results=results,
        tool_uploads=tool_uploads,
        source_inputs=source_inputs,
        file_sets=file_sets,
        tool_upload_tokens=upload_tokens,
        workflow_saving=WorkflowSaving(context),
        imports=ThreadImports(context),
        import_retirements=removals.import_retirements,
        run_erasure=removals.run_erasure,
        knowledge=recording,
        batches=batches,
        memories=memories,
        memory_threads=MemoryThreads(
            content=content,
            memories=memories.memories,
            starts=starts,
            hosting=hosting,
            conversation=conversation,
            runner=runner,
        ),
        change_set_reviews=change_set_reviews,
        review_outcomes=review_outcomes,
        source_updates=SourceUpdates(
            content=content,
            starts=starts,
            hosting=hosting,
            runner=runner,
            presence=presence,
            removed_projects=removed_projects,
        ),
        maintained_rebuilds=MaintainedRebuilds(
            context, starts=starts, hosting=hosting, conversation=conversation
        ),
    )
