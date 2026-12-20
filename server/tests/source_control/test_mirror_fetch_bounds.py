"""Every mirror fetch is bounded and runs outside the source's write lock, so a stuck
upstream holds up neither the source's writers nor the Threads sweep (SC-23; rule: every
remote call is bounded). All data is fictional; the upstreams are a local repository and a
loopback stand-in."""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import socket
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.git_processes import GitNotStarted, git_process_environment, run_git
from dmw.content.git_host.upstream_git import FetchLimits
from dmw.content.public.git_host import ConnectionState, FetchFailure, MirrorIn, UpdatePolicy
from dmw.kernel.child_processes import OWN_PROCESS_GROUP
from dmw.kernel.ids import ProjectId, UserId
from tests.source_control.git_harness import TEST_FETCH_LIMITS, GitHostHarness
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.kernel.ids import CollectionId

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
WORKFLOW = "01a15e50-0000-7000-8000-000000000009@" + "a" * 40


@contextlib.contextmanager
def _silent_upstream() -> Iterator[tuple[str, threading.Event]]:
    """A loopback upstream that accepts each connection, reads the request and never
    answers, until the test ends; the event is set once a request arrived."""
    listener = socket.create_server(("127.0.0.1", 0))
    held: list[socket.socket] = []
    asked = threading.Event()
    stopped = threading.Event()

    def accept() -> None:
        listener.settimeout(0.2)
        while not stopped.is_set():
            with contextlib.suppress(TimeoutError, OSError):
                connection, _ = listener.accept()
                connection.recv(65536)
                held.append(connection)
                asked.set()

    thread = threading.Thread(target=accept, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{listener.getsockname()[1]}/fictional/letters.git", asked
    finally:
        stopped.set()
        thread.join()
        for connection in held:
            connection.close()
        listener.close()


async def _source(harness: GitHostHarness, remote: str) -> CollectionId:
    source = (
        await harness.host.create(
            project_id=PROJECT, kind=CollectionKind.SOURCE, name="Letters", actor=UserId.generate()
        )
    ).collection_id
    await harness.host.configure_mirror(source, MirrorIn(remote, ("main",), None))
    return source


async def test_a_silent_upstream_holds_up_no_writer_and_ends_as_stalled(tmp_path: Path) -> None:
    # Spec: the fetch runs outside the source's write lock, so writers and the Threads sweep
    # never wait for the network; it stops once the upstream sends nothing for the stall
    # limit, and the connection says so with its reason.
    limits = FetchLimits(TEST_FETCH_LIMITS.git_executable, deadline_seconds=60, stall_seconds=2)
    harness = GitHostHarness(tmp_path, limits)
    connections = harness.connections()
    with _silent_upstream() as (remote, asked):
        source = await _source(harness, remote)
        corpus = await harness.adopt(PROJECT, CollectionKind.CORPUS)
        connected = await connections.connect(
            source_id=source,
            corpus_id=corpus,
            branch="main",
            policy=UpdatePolicy.ON_DEMAND,
            workflow=WORKFLOW,
            host=UserId.generate(),
        )
        answered = await connections.request_update(source, connected.connection.connection_id)
        assert answered.state is ConnectionState.FETCHING
        started = time.monotonic()
        fetching = asyncio.create_task(harness.jobs.run_due())

        async def reached() -> bool | None:
            return True if asked.is_set() else None

        await wait_until(reached, "the fetch to reach the upstream", within=10)

        assert not harness.host.write_lock(source).locked()
        await asyncio.wait_for(connections.process_all(), timeout=1)
        await asyncio.wait_for(fetching, timeout=30)

    assert time.monotonic() - started < 30
    (view,) = await connections.views(source)
    assert (view.state, view.fetch_failure) == (ConnectionState.FETCH_FAILED, FetchFailure.STALLED)


async def test_a_fetch_past_its_deadline_keeps_nothing(tmp_path: Path) -> None:
    # Spec: a fetch still running at its deadline stops there; the source keeps what it had,
    # and nothing of the fetch is left beside it.
    limits = FetchLimits(TEST_FETCH_LIMITS.git_executable, deadline_seconds=0, stall_seconds=30)
    harness = GitHostHarness(tmp_path, limits)
    harness.connections()
    upstream = harness.upstream()
    upstream.commit("main", {"letters/1.txt": b"Fictional letter.\n"})
    source = await _source(harness, upstream.remote)

    await harness.jobs.ask(source)
    assert await harness.jobs.run_due() == 1

    assert harness.jobs.failure(source) is FetchFailure.DEADLINE
    assert not harness.jobs.fetching(source)
    assert await harness.host.branch_head(source, "main") is None
    directory = harness.host.root_directory / f"{source}.git"
    assert list(directory.glob("dmw-quarantine-*")) == []

    # A source that no longer follows an upstream shows no fetch failure.
    await harness.host.configure_mirror(source, None)
    await harness.jobs.run_due()
    assert harness.jobs.failure(source) is None


def _running(pid: int) -> bool:
    """Whether `pid` still runs: neither gone nor a zombie waiting for its reaper."""
    try:
        state = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()[0]
    except (FileNotFoundError, ProcessLookupError, IndexError):  # gone, also mid-read
        return False
    return state != "Z"


@pytest.mark.skipif(
    not OWN_PROCESS_GROUP or not Path("/proc").is_dir(),
    reason="process groups exist on POSIX; the check reads a child's state in /proc (Linux)",
)
async def test_a_cancellation_while_git_starts_stops_what_it_started(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: every remote call is bounded; a deadline (a cancellation) that comes while `git`
    # is still being started stops it with what it started, as one that comes later does.
    real = asyncio.create_subprocess_exec
    started, proceed = asyncio.Event(), asyncio.Event()

    async def slow_start(*arguments: object, **options: object) -> asyncio.subprocess.Process:
        process = await real(*arguments, **options)  # type: ignore[arg-type]
        started.set()
        await proceed.wait()  # started, but not yet handed to `run_git`
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", slow_start)
    pid_file = tmp_path / "child.pid"
    script = f"sleep 300 & echo $! > '{pid_file}'; wait"
    running = asyncio.create_task(
        run_git("sh", ("-c", script), environment=git_process_environment())
    )

    async def child_started() -> bool | None:
        written = pid_file.exists() and pid_file.read_text(encoding="utf-8").strip()
        return True if started.is_set() and written else None

    pid: int | None = None

    async def child_ended() -> bool | None:
        return None if pid is not None and _running(pid) else True

    try:
        await wait_until(child_started, "`git` to start its child", within=10)
        pid = int(pid_file.read_text(encoding="utf-8"))
        running.cancel()
        proceed.set()
        with pytest.raises(asyncio.CancelledError):
            await running
        await wait_until(child_ended, "the child of `git` to stop", within=5)
    finally:
        proceed.set()  # a failed wait above still lets `run_git` stop what it started
        running.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await running
        if pid is not None:
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGTERM)


async def test_a_stop_that_comes_while_git_is_scheduled_starts_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Spec: once the server stops, no `git` starts (the Sol re-checks of 22aa32874 and
    # 4a7846cd9, P2): the stop is checked in the step that would start it, so a stop that
    # comes after `run_git` was entered, while the start is scheduled, still starts none.
    launched: list[object] = []

    async def counted(*arguments: object, **_options: object) -> object:
        launched.append(arguments)
        message = "fictional: no git here"
        raise OSError(message)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", counted)
    stop = asyncio.Event()
    environment = git_process_environment()

    running = asyncio.create_task(
        run_git("git", ("--version",), environment=environment, stop=stop)
    )
    await asyncio.sleep(0)  # `run_git` is entered and has scheduled the start
    stop.set()

    with pytest.raises(GitNotStarted):
        await running
    with pytest.raises(OSError, match="no git here"):  # unstopped, the same call starts `git`
        await run_git("git", ("--version",), environment=environment)
    assert len(launched) == 1
