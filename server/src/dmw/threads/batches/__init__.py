"""Batch runs: one Workflow over many documents or segments, one child Thread each, on the
starter's own connector (FR-WF-5, UC-8, C-3; workflows.md, As built: batch runs).

The batch decides only which item starts when. Each child Thread runs its Workflow with
its own runner, so a batch item behaves exactly like a Thread started by hand on that
document, and every guarantee of Threads holds for it: one request per step (T-7), and
no paid call repeated by itself (T-11).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.background_tasks import BackgroundTasks
from dmw.threads.batches.domain.identity import BatchAttemptKey, BatchItemKey
from dmw.threads.batches.domain.observation import ItemProblem, StepTurn, UsageSum
from dmw.threads.batches.domain.scheduling import ItemCounts, RouteCondition
from dmw.threads.batches.domain.settings import (
    BatchSettings,
    ChangeSetGrouping,
    ChunkedChangeSets,
    HumanStepHandling,
    PerItemChangeSets,
)
from dmw.threads.batches.domain.source import BatchSource
from dmw.threads.batches.domain.states import BatchGroup, BatchItemState, BatchState, PauseReason
from dmw.threads.batches.persistence.batches import BatchRecord
from dmw.threads.batches.persistence.chunks import ChunkRecord, ChunkState
from dmw.threads.batches.persistence.items import BatchItemRecord, StoredAttempt
from dmw.threads.batches.persistence.problems_kept_whole import (
    ProblemsKeptWholeReport,
    ProblemsKeptWholeUpgrade,
)
from dmw.threads.batches.persistence.storage import BatchStorage
from dmw.threads.batches.services.acceptances import BatchAcceptances
from dmw.threads.batches.services.chunks import ChunkProposals
from dmw.threads.batches.services.controls import BatchControls
from dmw.threads.batches.services.items import BatchItems
from dmw.threads.batches.services.large_batches import LargeBatches
from dmw.threads.batches.services.plan_execution import PlanExecution
from dmw.threads.batches.services.planning import BatchPlanning, BatchRequest
from dmw.threads.batches.services.reads import BatchListing, BatchReads, BatchView, ProjectBatches
from dmw.threads.batches.services.route_budget import RouteBudget, UnlimitedRouteBudget
from dmw.threads.batches.services.scheduler import BatchScheduler, ParentFollower

if TYPE_CHECKING:
    from dmw.kernel.config import BatchRunSettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.frozen_scopes.service import SourceInputs
    from dmw.threads.preparation.earlier_results import EarlierResults
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.run_visibility import RunVisibility
    from dmw.threads.services.thread_actions.conversation import Conversation
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts


@dataclass(frozen=True, slots=True, kw_only=True)
class BatchRuns:
    """Everything other code may ask of batch runs."""

    storage: BatchStorage
    planning: BatchPlanning
    controls: BatchControls
    acceptances: BatchAcceptances
    """Its items' waiting results, decided together by a curator (#100)."""
    reads: BatchReads
    scheduler: BatchScheduler
    chunks: ChunkProposals
    execution: PlanExecution
    """Each plan unit's final output, as the batch reads it (W-15)."""
    background: BackgroundTasks
    """Step skips a round defers until the child's append has returned; shutdown waits
    for them before the database closes."""
    problems_kept_whole: ProblemsKeptWholeUpgrade
    """Rewrites reduced stored problems whole at every start (M1-4)."""
    large_batches: LargeBatches
    """Module A's rule on which batches need their pins first (R10), attached once built."""


def build_batch_runs(  # noqa: PLR0913 - the services a batch drives
    connection: DatabaseConnection,
    policy: BatchRunSettings,
    *,
    context: ServiceContext,
    starts: ThreadStarts,
    visibility: RunVisibility,
    source_inputs: SourceInputs,
    hosting: Hosting,
    conversation: Conversation,
    earlier_results: EarlierResults,
) -> BatchRuns:
    storage = BatchStorage(connection)
    planning = BatchPlanning(
        context, starts, storage, policy, source_inputs=source_inputs, visibility=visibility
    )
    chunks = ChunkProposals(context, storage)
    background = BackgroundTasks()
    execution = PlanExecution(context, storage, earlier_results)
    scheduler = BatchScheduler(
        context,
        storage,
        items=BatchItems(
            context, starts, hosting, storage, policy, execution=execution, background=background
        ),
        execution=execution,
        chunks=chunks,
        policy=policy,
        budget=UnlimitedRouteBudget(),
    )
    return BatchRuns(
        storage=storage,
        planning=planning,
        controls=BatchControls(
            context,
            storage,
            planning=planning,
            scheduler=scheduler,
            conversation=conversation,
            chunks=chunks,
        ),
        acceptances=BatchAcceptances(storage, conversation),
        reads=BatchReads(context, storage, scheduler),
        scheduler=scheduler,
        chunks=chunks,
        execution=execution,
        background=background,
        problems_kept_whole=ProblemsKeptWholeUpgrade(connection),
        large_batches=LargeBatches(),
    )


__all__ = [
    "BatchAttemptKey",
    "BatchGroup",
    "BatchItemKey",
    "BatchItemRecord",
    "BatchItemState",
    "BatchListing",
    "BatchRecord",
    "BatchRequest",
    "BatchRuns",
    "BatchSettings",
    "BatchSource",
    "BatchState",
    "BatchView",
    "ChangeSetGrouping",
    "ChunkRecord",
    "ChunkState",
    "ChunkedChangeSets",
    "HumanStepHandling",
    "ItemCounts",
    "ItemProblem",
    "LargeBatches",
    "ParentFollower",
    "PauseReason",
    "PerItemChangeSets",
    "ProblemsKeptWholeReport",
    "ProblemsKeptWholeUpgrade",
    "ProjectBatches",
    "RouteBudget",
    "RouteCondition",
    "StepTurn",
    "StoredAttempt",
    "UsageSum",
    "build_batch_runs",
]
