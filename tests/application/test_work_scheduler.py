"""Independent durable work sources share fair slots and one worker lifecycle."""

import asyncio

import pytest

from datamodel_workflow.runtime.work_scheduler import WorkScheduler, WorkSource


@pytest.mark.asyncio
async def test_two_durable_sources_alternate_when_both_have_work() -> None:
    executed: list[str] = []

    def source(name: str) -> WorkSource:
        remaining = 2

        async def claim():
            nonlocal remaining
            if not remaining:
                return None
            remaining -= 1

            async def run() -> None:
                executed.append(name)

            return run()

        return WorkSource(name, claim, 1)

    await WorkScheduler(
        (source("threads"), source("imports")), concurrency=1, poll_seconds=0.01
    ).run(stop=asyncio.Event(), until_idle=True)
    assert executed == ["threads", "imports", "threads", "imports"]


@pytest.mark.asyncio
async def test_shutdown_cancels_both_sources_without_exceeding_caps() -> None:
    started = {"threads": asyncio.Event(), "imports": asyncio.Event()}
    cancelled: list[str] = []
    claims = {"threads": 0, "imports": 0}

    def source(name: str) -> WorkSource:
        async def claim():
            claims[name] += 1

            async def run() -> None:
                started[name].set()
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    cancelled.append(name)
                    raise

            return run()

        return WorkSource(name, claim, 1)

    stop = asyncio.Event()
    task = asyncio.create_task(
        WorkScheduler(
            (source("threads"), source("imports")),
            concurrency=3,
            poll_seconds=0.01,
        ).run(stop=stop)
    )
    await asyncio.wait_for(
        asyncio.gather(*(event.wait() for event in started.values())), 1
    )
    stop.set()
    await asyncio.wait_for(task, 1)
    assert sorted(cancelled) == ["imports", "threads"]
    assert claims == {"threads": 1, "imports": 1}


@pytest.mark.asyncio
async def test_execution_failure_stops_worker_and_cancels_peer() -> None:
    peer_cancelled = asyncio.Event()
    failure = RuntimeError("storage failed")

    async def failed_claim():
        async def fail() -> None:
            raise failure

        return fail()

    async def peer_claim():
        async def wait() -> None:
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                peer_cancelled.set()
                raise

        return wait()

    scheduler = WorkScheduler(
        (WorkSource("threads", failed_claim, 1), WorkSource("imports", peer_claim, 1)),
        concurrency=2,
        poll_seconds=0.01,
    )
    with pytest.raises(RuntimeError) as rejected:
        await asyncio.wait_for(scheduler.run(stop=asyncio.Event()), 1)
    assert rejected.value is failure
    assert peer_cancelled.is_set()
