"""One run of a change set's head at a time (`head_checks`, reviews.md R-3; the orchestrator's
decision of 8 Dec): the review page's start on a head whose commit is still being checked
joins that check instead of running a second. Pure; fictional IDs."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import CheckRun, CheckRunId
from dmw.content.services.change_sets.head_checks import HeadCheckFlights
from dmw.kernel.checks import CheckReport
from dmw.kernel.ids import ChangeSetId, CollectionId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

CHANGE_SET: Final = ChangeSetId.generate()
HEAD: Final = GitObjectId("4" * 40)


def _run() -> CheckRun:
    return CheckRun(
        check_run_id=CheckRunId.generate(),
        change_set_id=CHANGE_SET,
        version=CollectionVersionRef(CollectionId.generate(), HEAD),
        ran_at=datetime(2026, 12, 8, tzinfo=UTC),
        report=CheckReport("fictional-engine/1", 1, 1, ()),
    )


class Checks:
    """A check of the head that runs once `released` is set, counting its runs."""

    def __init__(self) -> None:
        self.released = asyncio.Event()
        self.runs = 0

    async def run(self) -> CheckRun:
        await self.released.wait()
        self.runs += 1
        return _run()

    async def release(self) -> None:
        self.released.set()


def _stored(run: CheckRun | None) -> Callable[[], Awaitable[CheckRun | None]]:
    async def lookup() -> CheckRun | None:
        return run

    return lookup


@pytest.mark.asyncio
async def test_the_pages_start_joins_the_check_its_commit_started() -> None:
    flights, checks = HeadCheckFlights(), Checks()

    after_commit, on_open, _ = await asyncio.gather(
        flights.join(CHANGE_SET, HEAD, checks.run, None),
        flights.join(CHANGE_SET, HEAD, checks.run, _stored(None)),
        checks.release(),
    )

    assert checks.runs == 1
    assert on_open is after_commit
