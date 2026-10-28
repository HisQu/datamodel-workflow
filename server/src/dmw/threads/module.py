"""`ThreadsModule`: module C's services, wired together. Built without I/O.

Module C imports B, D and the kernel only. What it needs of module A (connector
identities, scoped tokens, display names) arrives through the ports in `ports.py`, which
the composition root fills in.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.events import ChangeSetOutcomeRecorded, ConnectorRevoked
from dmw.threads.batches import BatchRuns, build_batch_runs
from dmw.threads.capabilities.overrides import load_installation_rules
from dmw.threads.capabilities.route_check import CapabilityChecker
from dmw.threads.connector_hub.dispatch import TurnSender
from dmw.threads.connector_hub.handlers import HandlerParts, MessageHandlers
from dmw.threads.connector_hub.hub import ConnectorHub, HubPolicy
from dmw.threads.connector_hub.maintenance import HubMaintenance, MaintenanceParts
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.settings import AnsweringPolicy
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.domain.turn_entries import TurnFinishedPayload
from dmw.threads.events import (
    ThreadEntryAppended,
    ThreadListingChanged,
    ThreadPlacementChanged,
    ThreadStateChanged,
    TurnProgressed,
)
from dmw.threads.frozen_scopes.service import SourceInputs
from dmw.threads.knowledge_recording.service import KnowledgeHandoff
from dmw.threads.live.hub import LiveHub, LivePolicy
from dmw.threads.memories import MEMORY_REPLY_TOOLS, ThreadMemories, build_thread_memories
from dmw.threads.memories.services.memory_threads import MemoryThreads
from dmw.threads.memories.services.step_answers import MemoryStepAnswers
from dmw.threads.persistence.storage import ThreadsStorage
from dmw.threads.preparation.preamble import check_preamble_method
from dmw.threads.preparation.selector_reads import SelectorReader
from dmw.threads.preparation.selector_values import SelectorValueReader
from dmw.threads.preparation.tool_turns import ToolPreparationPolicy, ToolTurnBuilder
from dmw.threads.preparation.turn_builder import TurnBuilder
from dmw.threads.preparation.turn_policy import PreparationPolicy
from dmw.threads.screening import SecretScreening
from dmw.threads.services.dependencies import ServiceContext, ThreadsPolicy
from dmw.threads.services.mcp_calls.annotation_proposals import ContentAnnotationProposals
from dmw.threads.services.mcp_calls.mcp_tool_calls import ToolSupport
from dmw.threads.services.thread_actions.change_set_reviews import ChangeSetReviewAnswers
from dmw.threads.services.thread_actions.conversation import Conversation
from dmw.threads.services.thread_actions.imports import ThreadImports
from dmw.threads.services.thread_actions.last_hosts import LastHostRecorder
from dmw.threads.services.thread_actions.offers import Offers
from dmw.threads.services.thread_actions.placements import ThreadPlacements
from dmw.threads.services.thread_actions.review_outcomes import ReviewOutcomes
from dmw.threads.services.thread_actions.source_updates import SourceUpdates
from dmw.threads.services.thread_actions.thread_control import Hosting
from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
from dmw.threads.services.thread_log.log import ThreadLog
from dmw.threads.services.thread_reads.automatic_hosting import AutomaticHosting
from dmw.threads.services.thread_reads.reads import ThreadReads
from dmw.threads.services.thread_reads.route_options import RouteOptions
from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaims
from dmw.threads.services.tool_turns.builtin_tools import BuiltinToolRunner
from dmw.threads.services.tool_turns.memory_cleanup_tools import MemoryCleanupTools
from dmw.threads.services.tool_turns.tool_proposals import ToolProposals
from dmw.threads.services.tool_turns.tool_turn_results import ToolTurnResults
from dmw.threads.services.tool_turns.tool_uploads import ToolUploads
from dmw.threads.services.turns.outlines import OutlineReader
from dmw.threads.services.turns.presence import ConnectorPresence
from dmw.threads.services.turns.runner import Runner
from dmw.threads.services.turns.runner_parts import RunnerParts
from dmw.threads.services.turns.sessions import SessionPolicy
from dmw.threads.services.turns.turn_results import TurnResults, turn_finished_key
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
        AutoSettlePolicies,
        ChangeSetCuration,
        ConnectorIdentity,
        LibraryPinPermission,
        MemoryPermissions,
        ParticipantDirectory,
        PersonStepAudience,
        ReleasePermission,
        SessionTokens,
        ToolUploadTokens,
    )
    from dmw.threads.preparation.selector_values import AcceptedInstanceDataReads
    from dmw.threads.services.tool_turns.release_effects import KnowledgeReleases

TURN_MARGIN: Final = timedelta(minutes=5)
"""A continued session's token must outlive the turn's timeout by this much (T-5)."""
BUSY_RETRY_AFTER: Final = timedelta(seconds=5)
_UNFINISHED_STATES: Final = (
    TurnState.QUEUED,
    TurnState.DISPATCHED,
    TurnState.RUNNING,
    TurnState.CANCELLING,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadsModule:
    """Everything other code may ask of Threads. Call `recover` once at startup, after
    `ensure_storage_ready`, `maintenance.sweep` every few seconds, and `shut_down` once
    the sweeps have stopped, before the database closes."""

    settings: ThreadsSettings
    storage: ThreadsStorage
    starts: ThreadStarts
    conversation: Conversation
    hosting: Hosting
    offers: Offers
    reads: ThreadReads
    placements: ThreadPlacements
    """Where each person keeps a Thread in their list: settled or snoozed (F44)."""
    route_options: RouteOptions
    automatic_hosting: AutomaticHosting
    """Where a Thread runs without asking (F55): the server's one decision (BA12-02)."""
    tool_support: ToolSupport
    connector_hub: ConnectorHub
    live: LiveHub
    presence: ConnectorPresence
    maintenance: HubMaintenance
    runner: Runner
    results: TurnResults
    tool_uploads: ToolUploads
    source_inputs: SourceInputs
    """Large tool outputs a connector uploads (processes.md P-7)."""
    tool_upload_tokens: ToolUploadTokens
    workflow_saving: WorkflowSaving
    imports: ThreadImports
    """Recorded Threads imported as saved example runs."""
    knowledge_handoff: KnowledgeHandoff
    """Thread outputs that are data, to module D (knowledge-data.md K-2)."""
    batches: BatchRuns
    """One Workflow over many documents, one child Thread each (FR-WF-5)."""
    memories: ThreadMemories
    memory_threads: MemoryThreads
    """Each memory's own small Thread, for memories kept outside one (ADR-0031 D5)."""
    change_set_reviews: ChangeSetReviewAnswers
    """Curators' answers to review steps, also for the review routes (ADR-0026-D6)."""
    review_outcomes: ReviewOutcomes
    """What became of the change sets Threads proposed or review (ADR-0026-D4)."""
    source_updates: SourceUpdates
    """Corpora that follow hosted sources are updated by Workflows (M3-1)."""
    """Notes and verbatim passages kept at hand (memory.md)."""

    async def ensure_storage_ready(self) -> None:
        await self.storage.ensure_ready()
        await self.memories.storage.ensure_ready()

    async def recover(self) -> None:
        """Complete turn records whose result entry exists, finish the built-in turns whose
        lease ran out (the rest once it runs out, at a later sweep), then let the runner
        decide for every open Thread: a step due before a stop is requested once (T-11)."""
        storage = self.storage
        await storage.ensure_ready()
        for turn in await storage.turns.list_in_states(_UNFINISHED_STATES):
            stored = await storage.entries.find_by_key(
                turn.thread_id, turn_finished_key(turn.turn_id)
            )
            payload = stored.entry().payload if stored is not None else None
            if stored is not None and isinstance(
                payload, TurnFinishedPayload | ToolTurnFinishedPayload
            ):
                await self.results.finish_record(turn, payload.outcome, stored.number)
        await self.runner.take_over_server_turns()
        await self.review_outcomes.sweep()
        for thread in await storage.threads.list_not_closed():
            await self.review_outcomes.reconcile(thread.thread_id)
            await self.runner.advance(thread.thread_id)
        await self.batches.scheduler.sweep()

    async def shut_down(self) -> None:
        """Close the connector connections, then let the built-in turns being taken over and
        the work batch rounds left in the background finish, so that none of it meets a
        closed database."""
        await self.connector_hub.shut_down()
        await self.runner.recoveries.wait()
        await self.batches.background.wait()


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
    library_pin_permission: LibraryPinPermission | None = None,
    change_set_curation: ChangeSetCuration | None = None,
    person_step_audience: PersonStepAudience | None = None,
    auto_settle: AutoSettlePolicies | None = None,
    releases: KnowledgeReleases | None = None,
    release_permission: ReleasePermission | None = None,
    accepted_instance_data: AcceptedInstanceDataReads | None = None,
) -> ThreadsModule:
    check_preamble_method(settings.default_history_preamble)
    hub_settings = settings.connector_hub
    mcp = settings.mcp_endpoint
    storage = ThreadsStorage(connection)
    log = ThreadLog(storage, events=events, now=now, retry_limit=settings.append_retry_limit)
    screening = SecretScreening(settings.secret_patterns)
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
        directory=Path(settings.tools.upload_directory).parent / "source-inputs",
        maximum_units=settings.tools.maximum_scope_units,
    )
    builder = TurnBuilder(
        content,
        selectors,
        PreparationPolicy(
            maximum_turn_input_bytes=settings.maximum_turn_input_bytes,
            characters_per_token=settings.preparation.estimated_characters_per_token,
            default_timeout_seconds=settings.default_turn_timeout_seconds,
            default_maximum_tool_rounds=settings.default_maximum_tool_rounds,
            server_version=server_version,
        ),
    )
    runner = Runner(
        RunnerParts(
            storage=storage,
            log=log,
            outlines=outlines,
            tool_builder=ToolTurnBuilder(
                content,
                selectors,
                SelectorValueReader(content, source_inputs, accepted_instance_data),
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
        )
    )
    results = TurnResults(storage, log, screening, now=now)
    tool_uploads = ToolUploads(
        storage,
        directory=Path(settings.tools.upload_directory),
        maximum_bytes=settings.tools.maximum_upload_bytes,
    )
    tool_results = ToolTurnResults(
        storage=storage,
        log=log,
        content=content,
        results=results,
        proposals=ToolProposals(content, tool_uploads, library_pin_permission),
        uploads=tool_uploads,
        upload_tokens=upload_tokens,
        maximum_output_bytes=settings.tools.maximum_inline_output_bytes,
        now=now,
    )
    results.connect_tool_failures(tool_results)
    builtin_tools = BuiltinToolRunner(
        storage=storage,
        source_inputs=source_inputs,
        content=content,
        results=tool_results,
        log=log,
        curation=change_set_curation,
        claims=BuiltinTurnClaims(
            storage, lease=timedelta(seconds=settings.tools.builtin_lease_seconds), now=now
        ),
        releases=releases,
        release_permission=release_permission,
        server_version=server_version,
        now=now,
    )
    runner.connect_server_tools(builtin_tools)
    presence = ConnectorPresence(started_at=now())
    context = ServiceContext(
        storage=storage,
        log=log,
        runner=runner,
        results=results,
        outlines=outlines,
        content=content,
        screening=screening,
        presence=presence,
        policy=ThreadsPolicy(
            agent_mention=settings.agent_mention,
            default_answering_policy=AnsweringPolicy(settings.default_answering_policy),
            default_history_preamble=settings.default_history_preamble,
            maximum_message_characters=settings.maximum_message_characters,
            maximum_entries_per_page=settings.maximum_entries_per_page,
            host_offer_lifetime=timedelta(hours=settings.host_offer_lifetime_hours),
            host_request_lifetime=timedelta(minutes=settings.host_request_lifetime_minutes),
            default_reply_tools=MEMORY_REPLY_TOOLS if settings.memories.enabled else (),
        ),
        now=now,
    )
    starts = ThreadStarts(context)
    automatic_hosting = AutomaticHosting(context, options := RouteOptions(context, capabilities))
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
        upload_tokens=upload_tokens,
        upload_url=f"{hub_settings.public_origin}{settings.tools.upload_path}",
        maximum_upload_bytes=settings.tools.maximum_upload_bytes,
        results=results,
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
    context.hub = hub
    reads = ThreadReads(context)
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
    live = LiveHub(
        reads,
        LivePolicy(
            maximum_backfill_entries=settings.maximum_backfill_entries,
            maximum_subscriptions_per_connection=(
                settings.live_updates.maximum_subscriptions_per_connection
            ),
        ),
    )
    memory_answers = MemoryStepAnswers(memories.memories, storage)
    placements = ThreadPlacements(
        context,
        events,
        audience=person_step_audience,
        memory_answers=memory_answers,
        auto_settle=auto_settle,
    )
    events.subscribe(ThreadEntryAppended, LastHostRecorder(context).on_entry_appended)
    # A placement write is announced on its own (ThreadPlacementChanged), so the order of
    # these two doesn't decide what a browser sees (Sol S5).
    events.subscribe(ThreadEntryAppended, placements.on_entry_appended)
    events.subscribe(ThreadPlacementChanged, live.on_placement_changed)
    events.subscribe(ThreadEntryAppended, live.on_entry_appended)
    events.subscribe(ThreadStateChanged, live.on_state_changed)
    events.subscribe(ThreadListingChanged, live.on_listing_changed)
    events.subscribe(TurnProgressed, live.on_turn_progressed)
    events.subscribe(ConnectorRevoked, hub.on_connector_revoked)
    knowledge_handoff = KnowledgeHandoff(context, reads, knowledge)
    events.subscribe(ThreadEntryAppended, knowledge_handoff.on_entry_appended)
    change_set_reviews = ChangeSetReviewAnswers(context, change_set_curation)
    conversation = Conversation(
        context,
        maximum_output_items=mcp.maximum_annotations_per_submission,
        reviews=change_set_reviews,
        memory_answers=memory_answers,
    )
    batches = build_batch_runs(
        connection,
        settings.batches,
        context=context,
        starts=starts,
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
    return ThreadsModule(
        settings=settings,
        storage=storage,
        starts=starts,
        conversation=conversation,
        hosting=hosting,
        offers=Offers(context, starts, hosting),
        reads=reads,
        placements=placements,
        route_options=options,
        automatic_hosting=automatic_hosting,
        tool_support=ToolSupport(
            context,
            maximum_calls_per_turn=mcp.maximum_tool_calls_per_turn,
            calls_per_minute_per_token=mcp.calls_per_minute_per_token,
            maximum_annotations=mcp.maximum_annotations_per_submission,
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
        results=results,
        tool_uploads=tool_uploads,
        source_inputs=source_inputs,
        tool_upload_tokens=upload_tokens,
        workflow_saving=WorkflowSaving(context),
        imports=ThreadImports(context),
        knowledge_handoff=knowledge_handoff,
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
            content=content, starts=starts, hosting=hosting, runner=runner, presence=presence
        ),
    )
