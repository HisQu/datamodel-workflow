"""Spec: a batch without its own concurrency runs as many children at once as its connector
reports agents at once (`maximum_concurrent_turns`), never above the server's cap; where the
PC owner set no limit (`null`, connector.md CN-14) the cap alone decides (PK-2)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.threads.batches.services.scheduler import BatchScheduler

if TYPE_CHECKING:
    from dmw.kernel.config import BatchRunSettings
    from dmw.threads.batches.persistence.batches import BatchRecord
    from dmw.threads.batches.persistence.storage import BatchStorage
    from dmw.threads.batches.services.chunks import ChunkProposals
    from dmw.threads.batches.services.items import BatchItems
    from dmw.threads.batches.services.route_budget import RouteBudget
    from dmw.threads.services.dependencies import ServiceContext

CAP = 8


def _scheduler(reported: int | None, *, has_report: bool = True) -> BatchScheduler:
    report = SimpleNamespace(
        capability_report=lambda: SimpleNamespace(maximum_concurrent_turns=reported)
    )

    async def find(_connector_id: object) -> object:
        return report if has_report else None

    context = SimpleNamespace(storage=SimpleNamespace(reports=SimpleNamespace(find=find)))
    return BatchScheduler(
        cast("ServiceContext", context),
        cast("BatchStorage", None),
        items=cast("BatchItems", None),
        chunks=cast("ChunkProposals", None),
        policy=cast("BatchRunSettings", SimpleNamespace(maximum_concurrency=CAP)),
        budget=cast("RouteBudget", None),
    )


def _batch(own: int | None = None) -> BatchRecord:
    return cast(
        "BatchRecord", SimpleNamespace(settings=SimpleNamespace(concurrency=own), connector_id="c")
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("reported", "expected"),
    [(3, 3), (20, CAP), (None, CAP)],
    ids=["the connector's limit", "never above the cap", "no limit: the cap"],
)
async def test_a_batch_follows_its_connectors_agents_at_once(
    reported: int | None, expected: int
) -> None:
    assert await _scheduler(reported).concurrency(_batch()) == expected


@pytest.mark.asyncio
async def test_a_batchs_own_limit_and_a_connector_without_report_stay_as_they_were() -> None:
    assert await _scheduler(None).concurrency(_batch(own=2)) == 2
    assert await _scheduler(5, has_report=False).concurrency(_batch()) == 1
