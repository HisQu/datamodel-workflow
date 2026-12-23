"""A source's fetch jobs (SC-23): "Update now" is answered at once, a job carries the asks
made before it started and answers them itself, and a fetch publishes against the settings
as they are when it ends. All data is fictional; the upstreams are local repositories."""

from __future__ import annotations

import asyncio
import threading
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host import host as host_module
from dmw.content.git_host import mirror_jobs, upstream_fetch, upstream_git
from dmw.content.git_host.mirror import read_host_state, write_host_state
from dmw.content.public.git_host import (
    ConnectionState,
    MirrorIn,
    RequestProgress,
    UpdatePolicy,
    UpdateRequestState,
)
from dmw.kernel.ids import ProjectId, UserId
from tests.source_control.git_harness import GitHostHarness, GitUpstream

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from dmw.content.git_host.mirror import HostState
    from dmw.content.git_host.upstream_git import FetchLimits
    from dmw.content.public.git_host import (
        ConnectionView,
        SourceConnectionService,
        UpstreamLease,
    )
    from dmw.kernel.data_volume import DataVolume
    from dmw.kernel.ids import CollectionId

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
WORKFLOW = "01a15e50-0000-7000-8000-000000000009@" + "a" * 40


class _HeldFetches:
    """Each fetch waits at its start until `release` is set; `count` says how many began."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.count = 0
        real = upstream_git.fetch_into

        async def held(
            quarantine: Path,
            remote: str,
            branches: Sequence[str],
            lease: UpstreamLease | None,
            limits: FetchLimits,
            *,
            volume: DataVolume,
        ) -> None:
            self.count += 1
            self.started.set()
            await self.release.wait()
            await real(quarantine, remote, branches, lease, limits, volume=volume)

        monkeypatch.setattr(upstream_fetch, "fetch_into", held)


class _Setup:
    def __init__(self, tmp_path: Path) -> None:
        self.harness = GitHostHarness(tmp_path)
        self.connections: SourceConnectionService = self.harness.connections()
        self.upstream: GitUpstream = self.harness.upstream()
        self.source: CollectionId

    async def prepare(self) -> None:
        self.source = (
            await self.harness.host.create(
                project_id=PROJECT,
                kind=CollectionKind.SOURCE,
                name="Letters",
                actor=UserId.generate(),
            )
        ).collection_id
        self.upstream.commit("main", {"letters/1.txt": b"Fictional letter.\n"})
        await self.harness.host.configure_mirror(
            self.source, MirrorIn(self.upstream.remote, ("main",), None)
        )

    async def connect(self) -> str:
        corpus = await self.harness.adopt(PROJECT, CollectionKind.CORPUS)
        view = await self.connections.connect(
            source_id=self.source,
            corpus_id=corpus,
            branch="main",
            policy=UpdatePolicy.ON_DEMAND,
            workflow=WORKFLOW,
            host=UserId.generate(),
        )
        return view.connection.connection_id

    async def view(self, connection_id: str) -> ConnectionView:
        return next(
            view
            for view in await self.connections.views(self.source)
            if view.connection.connection_id == connection_id
        )


async def test_asks_during_a_fetch_queue_one_next_job_that_answers_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: one queued and one running job per source; a job answers the asks made before it
    # started, and the asks made while it ran wait for the one next job.
    setup = _Setup(tmp_path)
    await setup.prepare()
    first, second = await setup.connect(), await setup.connect()
    fetches = _HeldFetches(monkeypatch)

    answered = await setup.connections.request_update(setup.source, first)
    assert answered.state is ConnectionState.FETCHING
    running = asyncio.create_task(setup.harness.jobs.run_due())
    await asyncio.wait_for(fetches.started.wait(), timeout=10)
    await setup.connections.request_update(setup.source, second)
    await setup.connections.request_update(setup.source, first)
    fetches.release.set()
    await asyncio.wait_for(running, timeout=30)

    head = await setup.harness.host.branch_head(setup.source, "main")
    assert head is not None
    assert [r.new_commit for r in (await setup.view(first)).connection.requests] == [head]
    waiting = await setup.view(second)
    assert (waiting.state, waiting.connection.requests) == (ConnectionState.FETCHING, ())

    assert await setup.harness.jobs.run_due() == 1
    assert fetches.count == 2
    assert [r.new_commit for r in (await setup.view(second)).connection.requests] == [head]
    assert not setup.harness.jobs.fetching(setup.source)


async def test_a_settings_change_during_a_fetch_survives_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: the fetch publishes onto the settings as they are when it ends; an interval set
    # meanwhile is kept, and the fetch's time is written beside it.
    setup = _Setup(tmp_path)
    await setup.prepare()
    fetches = _HeldFetches(monkeypatch)

    await setup.harness.jobs.ask(setup.source)
    running = asyncio.create_task(setup.harness.jobs.run_due())
    await asyncio.wait_for(fetches.started.wait(), timeout=10)
    await setup.harness.host.configure_mirror(
        setup.source, MirrorIn(setup.upstream.remote, ("main",), 3600)
    )
    fetches.release.set()
    await asyncio.wait_for(running, timeout=30)

    state = read_host_state(setup.harness.host.root_directory / f"{setup.source}.git")
    assert state.mirror_in is not None
    assert state.mirror_in.interval_seconds == 3600
    assert state.last_fetched_at is not None
    assert await setup.harness.host.branch_head(setup.source, "main") is not None


async def test_a_remote_changed_during_a_fetch_gets_nothing_from_the_old_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: if remote, branches or binding changed during the fetch, nothing is published,
    # and the asks are kept for the next job, which fetches the new remote.
    setup = _Setup(tmp_path)
    await setup.prepare()
    connection = await setup.connect()
    moved = setup.harness.upstream()
    new_head = moved.commit("main", {"letters/2.txt": b"Another fictional letter.\n"})
    fetches = _HeldFetches(monkeypatch)

    await setup.connections.request_update(setup.source, connection)
    running = asyncio.create_task(setup.harness.jobs.run_due())
    await asyncio.wait_for(fetches.started.wait(), timeout=10)
    await setup.harness.host.configure_mirror(setup.source, MirrorIn(moved.remote, ("main",), None))
    fetches.release.set()
    await asyncio.wait_for(running, timeout=30)

    assert await setup.harness.host.branch_head(setup.source, "main") is None
    assert setup.harness.jobs.failure(setup.source) is None
    assert (await setup.view(connection)).state is ConnectionState.FETCHING

    assert await setup.harness.jobs.run_due() == 1
    assert await setup.harness.host.branch_head(setup.source, "main") == new_head
    assert [r.new_commit for r in (await setup.view(connection)).connection.requests] == [new_head]


async def test_a_queued_job_runs_though_the_scan_read_no_upstream(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: an accepted ask is never dropped: a scan that read the settings before the
    # upstream was set still runs the job, whose fetch reads them afresh.
    setup = _Setup(tmp_path)
    await setup.prepare()
    connection = await setup.connect()
    real = read_host_state
    monkeypatch.setattr(
        mirror_jobs, "read_host_state", lambda directory: replace(real(directory), mirror_in=None)
    )

    await setup.connections.request_update(setup.source, connection)
    assert await setup.harness.jobs.run_due() == 1

    head = await setup.harness.host.branch_head(setup.source, "main")
    assert head is not None
    assert [r.new_commit for r in (await setup.view(connection)).connection.requests] == [head]


async def test_update_now_after_a_failed_import_shows_the_fetch(tmp_path: Path) -> None:
    # Spec: "Update now" on a failed import is answered with its fetch, which speaks for the
    # connection until it ends; then the failed request is pending again.
    setup = _Setup(tmp_path)
    await setup.prepare()
    connection = await setup.connect()
    await setup.connections.request_update(setup.source, connection)
    await setup.harness.jobs.run_due()
    (request,) = (await setup.view(connection)).connection.requests
    await setup.connections.mark(
        setup.source, connection, RequestProgress(request.new_commit, UpdateRequestState.FAILED)
    )
    assert (await setup.view(connection)).state is ConnectionState.UPDATE_FAILED

    asked = await setup.connections.request_update(setup.source, connection)
    assert asked.state is ConnectionState.FETCHING
    await setup.harness.jobs.run_due()

    (again,) = (await setup.view(connection)).connection.requests
    assert again.state is UpdateRequestState.PENDING


async def test_a_failed_fetch_of_a_remote_left_meanwhile_fails_for_nobody(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: if the remote changed during the fetch, the asks wait for the next job, also
    # when the fetch of the old remote failed: that is no failure of the source.
    setup = _Setup(tmp_path)
    await setup.prepare()
    connection = await setup.connect()
    empty = setup.harness.upstream()  # no branch "main": its fetch fails
    await setup.harness.host.configure_mirror(setup.source, MirrorIn(empty.remote, ("main",), None))
    fetches = _HeldFetches(monkeypatch)

    await setup.connections.request_update(setup.source, connection)
    running = asyncio.create_task(setup.harness.jobs.run_due())
    await asyncio.wait_for(fetches.started.wait(), timeout=10)
    await setup.harness.host.configure_mirror(
        setup.source, MirrorIn(setup.upstream.remote, ("main",), None)
    )
    fetches.release.set()
    await asyncio.wait_for(running, timeout=30)

    assert setup.harness.jobs.failure(setup.source) is None
    assert setup.harness.jobs.fetching(setup.source)
    assert await setup.harness.jobs.run_due() == 1
    head = await setup.harness.host.branch_head(setup.source, "main")
    assert head is not None
    assert [r.new_commit for r in (await setup.view(connection)).connection.requests] == [head]


async def test_a_cancelled_settings_change_holds_the_lock_until_it_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: a setting a person saved is never lost. A configure request cancelled while its
    # settings are written keeps the source's write lock until the write ends, so no
    # publication can read the old settings meanwhile and write them back.
    setup = _Setup(tmp_path)
    await setup.prepare()
    entered, release = threading.Event(), threading.Event()
    real = write_host_state

    def held_write(directory: Path, state: HostState) -> None:
        entered.set()
        release.wait(10)
        real(directory, state)

    monkeypatch.setattr(host_module, "write_host_state", held_write)
    lock = setup.harness.host.write_lock(setup.source)
    changing = asyncio.create_task(
        setup.harness.host.configure_mirror(
            setup.source, MirrorIn(setup.upstream.remote, ("main",), 3600)
        )
    )
    assert await asyncio.to_thread(entered.wait, 10)
    changing.cancel()
    await asyncio.wait({changing}, timeout=0.5)

    assert not changing.done()
    assert lock.locked()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await changing
    assert not lock.locked()
    state = read_host_state(setup.harness.host.root_directory / f"{setup.source}.git")
    assert state.mirror_in is not None
    assert state.mirror_in.interval_seconds == 3600
