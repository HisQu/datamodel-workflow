"""`ThreadsModule`: everything other code may ask of module C, as `build_threads_module`
(`composition.py`) wires it."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.background_tasks import ended_or_logged
from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import log_fields
from dmw.threads.persistence.thread_projection import PROJECTION_VERSION
from dmw.threads.persistence.turns import TURN_RECORD_VERSION
from dmw.threads.services.thread_actions.settling import RunSettling

if TYPE_CHECKING:
    from dmw.kernel.config import ThreadsSettings
    from dmw.threads.batches import BatchRuns
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.connector_hub.maintenance import HubMaintenance
    from dmw.threads.connector_hub.tool_approvals import ToolApprovals
    from dmw.threads.frozen_scopes.file_sets import FileSets
    from dmw.threads.frozen_scopes.service import SourceInputs
    from dmw.threads.import_retirements.service import ImportRetirements
    from dmw.threads.knowledge_recording.wiring import KnowledgeRecording
    from dmw.threads.live.hub import LiveHub
    from dmw.threads.memories import ThreadMemories
    from dmw.threads.memories.services.memory_threads import MemoryThreads
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ToolUploadTokens
    from dmw.threads.run_erasure.service import RunErasure
    from dmw.threads.screening import SecretScreening
    from dmw.threads.services.mcp_calls.mcp_tool_calls import ToolSupport
    from dmw.threads.services.mcp_calls.tool_runs import AgentToolRuns
    from dmw.threads.services.thread_actions.auto_settle import AutoSettle
    from dmw.threads.services.thread_actions.change_set_reviews import ChangeSetReviewAnswers
    from dmw.threads.services.thread_actions.conversation import Conversation
    from dmw.threads.services.thread_actions.imports import ThreadImports
    from dmw.threads.services.thread_actions.maintained_rebuilds import MaintainedRebuilds
    from dmw.threads.services.thread_actions.offers import Offers
    from dmw.threads.services.thread_actions.placements import ThreadPlacements
    from dmw.threads.services.thread_actions.review_outcomes import ReviewOutcomes
    from dmw.threads.services.thread_actions.source_updates import SourceUpdates
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.thread_actions.workflow_switches import WorkflowSwitches
    from dmw.threads.services.thread_reads.automatic_hosting import AutomaticHosting
    from dmw.threads.services.thread_reads.reads import ThreadReads
    from dmw.threads.services.thread_reads.route_options import RouteOptions
    from dmw.threads.services.tool_turns.tool_uploads import ToolUploads
    from dmw.threads.services.turns.presence import ConnectorPresence
    from dmw.threads.services.turns.runner import Runner
    from dmw.threads.services.turns.turn_results import TurnResults
    from dmw.threads.services.turns.wakes import RunnerWakes
    from dmw.threads.workflow_saving.service import WorkflowSaving

_logger: Final = logging.getLogger(__name__)
SHUTDOWN_ADVANCE_SECONDS: Final = 30.0
"""How long shutdown lets woken advances finish before it cancels them; what they left due
stays in the log for the next start's recovery."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadsModule:
    """Everything other code may ask of Threads. Call `recover` once at startup, after
    `ensure_storage_ready`, `maintenance.sweep` every few seconds, and `shut_down` once
    the sweeps have stopped, before the database closes. `recover` also upgrades stored
    memories (`memories.personal_only`) and stored problems
    (`batches.problems_kept_whole`)."""

    settings: ThreadsSettings
    storage: ThreadsStorage
    screening: SecretScreening
    """The one check for known key forms, also for the routes a person writes through (T-16)."""
    starts: ThreadStarts
    conversation: Conversation
    hosting: Hosting
    switches: WorkflowSwitches
    """Starting a Workflow on a Thread that exists: attaching or switching (F126)."""
    offers: Offers
    reads: ThreadReads
    placements: ThreadPlacements
    """Where each person keeps a Thread in their list: settled or snoozed (F44)."""
    auto_settle: AutoSettle
    """Settles, in a person's list, the Threads quiet for longer than they chose (F69)."""
    route_options: RouteOptions
    automatic_hosting: AutomaticHosting
    """Where a Thread runs without asking (F55): the server's one decision (BA12-02)."""
    tool_support: ToolSupport
    tool_runs: AgentToolRuns
    tool_approvals: ToolApprovals
    """The host's answers in the web app to a tool version waiting on their PC (TA-6)."""
    connector_hub: ConnectorHub
    live: LiveHub
    presence: ConnectorPresence
    maintenance: HubMaintenance
    runner: Runner
    wakes: RunnerWakes
    """When the runner advances a Thread: in the background, after the append (F162)."""
    results: TurnResults
    tool_uploads: ToolUploads
    source_inputs: SourceInputs
    """Large tool outputs a connector uploads (processes.md P-7)."""
    file_sets: FileSets
    """A running tool run's frozen inputs as files, for its connector (`tool_runs/2`)."""
    tool_upload_tokens: ToolUploadTokens
    workflow_saving: WorkflowSaving
    imports: ThreadImports
    """Recorded Threads imported as saved example runs."""
    import_retirements: ImportRetirements
    """Imported example Runs a seed retired, removed unless people built on them."""
    run_erasure: RunErasure | None
    """Runs erased with everything they produced, on a confirmed list (F158 part 3);
    `None` where the module was built without module D's results."""
    knowledge: KnowledgeRecording
    """Thread outputs that are data, to module D, and each result's acceptance step
    (knowledge-data.md K-2; ADR-0026 slice 3a)."""
    batches: BatchRuns
    """One Workflow over many documents, one child Thread each (FR-WF-5)."""
    memories: ThreadMemories
    """Notes and verbatim passages kept at hand (memory.md)."""
    memory_threads: MemoryThreads
    """Each memory's own small Thread, for memories kept outside one (ADR-0031 D5)."""
    change_set_reviews: ChangeSetReviewAnswers
    """Curators' answers to review steps, also for the review routes (ADR-0026-D6)."""
    review_outcomes: ReviewOutcomes
    """What became of the change sets Threads proposed or review (ADR-0026-D4)."""
    source_updates: SourceUpdates
    """Corpora that follow hosted sources are updated by Workflows (M3-1)."""
    maintained_rebuilds: MaintainedRebuilds
    """Maintained items rebuild by themselves on their host's PC (ADR-0044)."""

    @property
    def settling(self) -> RunSettling:
        """The one Settle: it ends a Run waiting for its host's input where they chose so."""
        return RunSettling(self.hosting, self.placements)

    async def ensure_storage_ready(self) -> None:
        await self.storage.ensure_ready()
        await self.memories.storage.ensure_ready()

    async def recover(self) -> None:
        """Write the turn records an older shape stored in this one (`TURN_RECORD_VERSION`),
        then again the Thread records an older shape projected (`PROJECTION_VERSION`), open
        Threads first; complete turn records whose result entry exists or whose result is
        kept, finish the built-in turns whose lease ran out (the rest once it runs out, at a
        later sweep), then wake the runner for every open Thread: a step due before a stop is
        requested once (T-11), in the background, so one Thread's long preparation holds up
        no other's recovery (F162)."""
        storage = self.storage
        await storage.ensure_ready()
        upgraded = await storage.turns.upgrade()
        _logger.info("%s turn records written in shape %s", upgraded.upgraded, TURN_RECORD_VERSION)
        if upgraded.leases:
            _logger.warning(
                "%s built-in turns claimed without a lease got one that ran out", upgraded.leases
            )
        older = await storage.threads.list_projected_before(PROJECTION_VERSION)
        written = 0
        for thread_id in older:
            try:
                await self.runner.refresh(thread_id)
            except DmwError as error:  # a start cut off before its first entry (BA15D-01)
                _logger.warning(
                    "Could not write a Thread's status in its current shape",
                    extra=log_fields(thread_id=str(thread_id), error_code=error.code.identifier),
                )
            else:
                written += 1
        _logger.info("%s Threads written in shape %s", written, PROJECTION_VERSION)
        await self.memories.personal_only.run()
        await self.batches.problems_kept_whole.run()
        await self.results.recover()
        taking_over = self.runner.take_over_server_turns()
        await ended_or_logged(taking_over, _logger, "Taking over built-in turns at the start")
        outcomes = self.review_outcomes.sweep()
        await ended_or_logged(outcomes, _logger, "Delivering review outcomes at the start")
        for thread in await storage.threads.list_not_closed():
            reconciling = self.review_outcomes.reconcile(thread.thread_id)
            run = str(thread.thread_id)
            await ended_or_logged(reconciling, _logger, "A Run's recovery", thread_id=run)
            self.wakes.wake(thread.thread_id)
        batches = self.batches.scheduler.sweep()
        await ended_or_logged(batches, _logger, "The batches' round at the start")

    async def shut_down(self) -> None:
        """Close the connector connections, then let the built-in turns being taken over and
        the work batch rounds left in the background finish, so that none of it meets a
        closed database. What they wake still advances; then the runner takes no more wakes,
        its woken advances get `SHUTDOWN_ADVANCE_SECONDS`, and the batch work they started
        finishes too. A wake dropped here stays due in the log for the next start (F162)."""
        await self.connector_hub.shut_down()
        await self.runner.recoveries.wait()
        await self.batches.background.wait()
        self.wakes.close()
        await self.wakes.settled(SHUTDOWN_ADVANCE_SECONDS)
        await self.batches.background.wait()
