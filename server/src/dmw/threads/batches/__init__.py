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
from dmw.threads.batches.domain.states import BatchItemState, BatchState, PauseReason
from dmw.threads.batches.persistence.batches import BatchRecord
from dmw.threads.batches.persistence.chunks import ChunkRecord, ChunkState
from dmw.threads.batches.persistence.items import BatchItemRecord, StoredAttempt
from dmw.threads.batches.persistence.storage import BatchStorage
from dmw.threads.batches.service.chunks import ChunkProposals
from dmw.threads.batches.service.controls import BatchControls
from dmw.threads.batches.service.items import BatchItems
from dmw.threads.batches.service.planning import BatchPlanning, BatchRequest
from dmw.threads.batches.service.reads import BatchListing, BatchReads, BatchView
from dmw.threads.batches.service.route_budget import RouteBudget, UnlimitedRouteBudget
from dmw.threads.batches.service.scheduler import BatchScheduler

if TYPE_CHECKING:
    from dmw.kernel.config import BatchRunSettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.service.context import ServiceContext
    from dmw.threads.service.conversation import Conversation
    from dmw.threads.service.hosting import Hosting
    from dmw.threads.service.thread_starts import ThreadStarts


@dataclass(frozen=True, slots=True, kw_only=True)
class BatchRuns:
    """Everything other code may ask of batch runs."""

    storage: BatchStorage
    planning: BatchPlanning
    controls: BatchControls
    reads: BatchReads
    scheduler: BatchScheduler
    chunks: ChunkProposals


def build_batch_runs(  # noqa: PLR0913 - the services a batch drives
    connection: DatabaseConnection,
    policy: BatchRunSettings,
    *,
    context: ServiceContext,
    starts: ThreadStarts,
    hosting: Hosting,
    conversation: Conversation,
) -> BatchRuns:
    storage = BatchStorage(connection)
    planning = BatchPlanning(context, starts, storage, policy)
    chunks = ChunkProposals(context, storage)
    scheduler = BatchScheduler(
        context,
        storage,
        items=BatchItems(context, starts, hosting, storage, policy),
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
        reads=BatchReads(context, storage, scheduler),
        scheduler=scheduler,
        chunks=chunks,
    )


__all__ = [
    "BatchAttemptKey",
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
    "PauseReason",
    "PerItemChangeSets",
    "RouteBudget",
    "RouteCondition",
    "StepTurn",
    "StoredAttempt",
    "UsageSum",
    "build_batch_runs",
]
