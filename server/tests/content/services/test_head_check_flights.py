"""One run of a change set's head at a time (`head_checks`, reviews.md R-3; the orchestrator's
decision of 8 Dec): the review page's start on a head whose commit is still being checked
joins that check instead of running a second. A request for a run never takes the stored
run a page's start found (#281, review round 3). Pure; fictional IDs."""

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


@pytest.mark.asyncio
async def test_a_request_for_a_run_never_takes_the_stored_run_a_pages_start_found() -> None:
    flights, checks = HeadCheckFlights(), Checks()
    stored_run, found = _run(), asyncio.Event()

    async def lookup() -> CheckRun | None:
        await found.wait()  # the page's start is still reading the stored run
        return stored_run

    on_open = asyncio.ensure_future(flights.join(CHANGE_SET, HEAD, checks.run, lookup))
    await asyncio.sleep(0)
    requested = asyncio.ensure_future(flights.join(CHANGE_SET, HEAD, checks.run, None))
    await asyncio.sleep(0)
    found.set()
    await checks.release()

    assert await on_open is stored_run
    assert await requested is not stored_run
    assert checks.runs == 1


@pytest.mark.asyncio
async def test_a_request_for_a_run_never_takes_the_run_a_pages_look_got() -> None:
    # The page's start found no stored run and looked: its `run` may answer with a kept report
    # whose checks met the time limit (checks.md, reuse of a report). A request runs them.
    flights, looks, requests = HeadCheckFlights(), Checks(), Checks()

    on_open = asyncio.ensure_future(flights.join(CHANGE_SET, HEAD, looks.run, _stored(None)))
    await asyncio.sleep(0)
    requested = asyncio.ensure_future(flights.join(CHANGE_SET, HEAD, requests.run, None))
    await asyncio.sleep(0)
    await looks.release()
    looked = await on_open
    await requests.release()

    assert await requested is not looked
    assert (looks.runs, requests.runs) == (1, 1)


@pytest.mark.asyncio
async def test_a_pages_start_joins_a_requested_run_in_progress() -> None:
    flights, checks, looks = HeadCheckFlights(), Checks(), Checks()

    requested = asyncio.ensure_future(flights.join(CHANGE_SET, HEAD, checks.run, None))
    await asyncio.sleep(0)
    on_open = asyncio.ensure_future(flights.join(CHANGE_SET, HEAD, looks.run, _stored(None)))
    await asyncio.sleep(0)
    await checks.release()

    assert await on_open is await requested
    assert (checks.runs, looks.runs) == (1, 0)
