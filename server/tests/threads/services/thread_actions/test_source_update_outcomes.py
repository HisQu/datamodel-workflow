"""A source update whose work can never go on settles once and leaves the sweep; one that can
still end well keeps waiting (M3-1). Removing an update's Run withdraws its request, built
provisionally, awaiting acceptance (the orchestrator's decision of 16 Nov).

All Git content, documents, identities and database records are fictional.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.git_host.connection_records import (
    CONNECTIONS_FILE_NAME,
    read_connections,
    write_connections,
)
from dmw.content.public.git_host import ConnectionState, UpdateRequestState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ThreadId
from dmw.kernel.refs import GitObjectId
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.run_removal.persistence.records import RunRecords
from dmw.threads.services.thread_actions.source_updates import WAITING_FOR_HOST
from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.services.thread_actions.test_source_updates import world
from tests.threads.source_update_support import (
    FEATURES,
    connect,
    connection_view,
    converter_workflow,
    source,
)
from tests.threads.tool_run_support import run_finished
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.content.public.git_host import ConnectionView, SourceConnection, UpdateRequest
    from dmw.threads import ThreadsModule
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

__all__ = ["world"]

SWEEPS: Final = 3
LOGGER: Final = "dmw.threads.services.thread_actions.source_updates"
MISSING_COMMIT: Final = GitObjectId("0" * 39 + "1")


def _logged(caplog: pytest.LogCaptureFixture) -> list[tuple[str, object]]:
    return [
        (record.levelname, getattr(record, "dmw_fields", None))
        for record in caplog.records
        if record.name == LOGGER
    ]


async def _sweeps(threads: ThreadsModule, count: int = SWEEPS) -> None:
    for _ in range(count):
        await threads.source_updates.sweep()


async def _started(world: World, tmp_path: Path) -> tuple[ConnectionView, UpdateRequest]:
    """A connected source whose first update Thread waits for its host's PC."""
    _, version = await source(world, tmp_path)
    initial = await connect(world, version, await converter_workflow(world))
    await world.threads.source_updates.sweep()
    (request,) = (await connection_view(world, initial)).connection.requests
    assert (request.state, request.detail) == (UpdateRequestState.STARTED, WAITING_FOR_HOST)
    assert request.thread is not None
    return initial, request


async def _remove_run(world: World, thread_id: ThreadId) -> None:
    """What the one removal of Runs does: close the Run, then remove its records."""
    await world.threads.hosting.close(thread_id, world.host, actor_administers_project=True)
    await RunRecords(world.connection).remove(thread_id)


def _stored(world: World, connection: SourceConnection) -> bytes:
    directory = world.content.hosting.directory_of(connection.source_id)
    return (directory / CONNECTIONS_FILE_NAME).read_bytes()


def _rewrite(
    world: World,
    connection: SourceConnection,
    change: Callable[[SourceConnection], SourceConnection],
) -> None:
    """Stored state a server may hold already: the connections file, written as B writes it."""
    directory = world.content.hosting.directory_of(connection.source_id)
    data = read_connections(directory)
    write_connections(
        directory, replace(data, connections=tuple(change(c) for c in data.connections))
    )


async def test_a_failed_tool_step_keeps_its_update_waiting_for_a_rerun(
    world: World, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Reproduction (a): the converter fails on the host's PC with a tool problem."""
    _, version = await source(world, tmp_path)
    initial = await connect(world, version, await converter_workflow(world))
    async with connected(world, features=FEATURES) as socket:
        await world.threads.source_updates.sweep()
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        problem: JsonValue = {
            "type": "urn:dmw:error:tool_environment_failed",
            "title": "Tool environment failed",
            "status": 502,
            "detail": "The fictional environment could not be prepared.",
            "instance": f"urn:dmw:connector-message:{at(start, 'turn_id')}",
            "code": "tool_environment_failed",
            "request_id": str(at(start, "turn_id")),
            "details": {},
        }
        finished = run_finished(start, {}, outcome="failed", problem=problem)
        socket.push("turn.accepted", {"turn_id": finished["turn_id"], "attempt": 1})
        socket.push("turn.finished", finished)
        thread_id = ThreadId.parse(str(at(start, "thread_id")))

        async def failed() -> ToolTurnFinishedPayload | None:
            entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
            return next(
                (e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload)),
                None,
            )

        assert (await wait_until(failed, "the failed tool turn")).outcome.value == "failed"
        with caplog.at_level(logging.INFO, logger=LOGGER):
            await _sweeps(world.threads)
    (request,) = (await connection_view(world, initial)).connection.requests
    # A rerun of the step in the Run can still end well: the request keeps waiting, quietly.
    assert (request.state, request.thread) == (UpdateRequestState.STARTED, str(thread_id))
    assert _logged(caplog) == []


async def test_removing_an_update_run_withdraws_its_request_once(
    world: World, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Reproduction (b), and requests a server holds already for removed Runs, two on one
    connection as on the server: the first sweep of a started server settles them, and the
    next ones change nothing."""
    initial, request = await _started(world, tmp_path)
    removed = ThreadId.parse(str(request.thread))
    older = replace(request, new_commit=MISSING_COMMIT)
    _rewrite(world, initial.connection, lambda c: replace(c, requests=(older, request)))
    await _remove_run(world, removed)
    with caplog.at_level(logging.INFO, logger=LOGGER):
        await world.restarted().source_updates.sweep()
        settled = _stored(world, initial.connection)
        await _sweeps(world.restarted())
    assert _stored(world, initial.connection) == settled, "settled once"
    current = await connection_view(world, initial)
    assert current.connection.requests == ()
    assert current.connection.available == request.new_commit, "the branch head"
    assert current.state is ConnectionState.UPDATE_AVAILABLE, "Update now is offered again"
    assert await world.threads.storage.threads.list_of_project(world.project_id, limit=50) == []
    assert _logged(caplog) == [
        (
            "INFO",
            {
                "connection_id": initial.connection.connection_id,
                "commit": str(withdrawn.new_commit),
                "outcome": "withdrawn",
                "resource_kind": "thread",
            },
        )
        for withdrawn in (older, request)
    ]
    await world.content.source_connections.request_update(
        initial.connection.source_id, initial.connection.connection_id
    )
    await _sweeps(world.threads)
    (again,) = (await connection_view(world, initial)).connection.requests
    assert again.state is UpdateRequestState.STARTED
    assert again.thread not in {None, str(removed)}


# The reasons are stored values (`UpdateFailure`), so the tests name them as stored.
@pytest.mark.parametrize(
    ("missing", "failure", "resource_kind"),
    [
        # Opening the gone version for its agent-step stop finds no such version.
        ("workflow", "workflow_unavailable", "item_version"),
        ("corpus", "corpus_missing", "corpus"),
        ("commit", "source_commit_missing", "source_version"),
    ],
)
async def test_an_update_that_can_never_start_fails_once_with_its_reason(
    world: World,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    *,
    missing: str,
    failure: str,
    resource_kind: str,
) -> None:
    _, version = await source(world, tmp_path)
    initial = await connect(world, version, await converter_workflow(world))
    (pending,) = initial.connection.requests
    if missing == "workflow":
        gone = f"{ItemId.generate()}@{'a' * 40}"
        _rewrite(world, initial.connection, lambda c: replace(c, workflow=gone))
    elif missing == "corpus":
        _rewrite(world, initial.connection, lambda c: replace(c, corpus_id=c.source_id))
    else:
        moved = (replace(pending, new_commit=MISSING_COMMIT),)
        _rewrite(world, initial.connection, lambda c: replace(c, requests=moved))
    with caplog.at_level(logging.INFO, logger=LOGGER):
        await world.threads.source_updates.sweep()
        settled = _stored(world, initial.connection)
        await _sweeps(world.threads)
    assert _stored(world, initial.connection) == settled, "failed once, then left alone"
    (request,) = (
        read_connections(world.content.hosting.directory_of(initial.connection.source_id))
        .connections[0]
        .requests
    )
    assert (request.state, request.detail) == (UpdateRequestState.FAILED, failure)
    assert await world.threads.storage.threads.list_of_project(world.project_id, limit=50) == []
    assert _logged(caplog) == [
        (
            "WARNING",
            {
                "connection_id": initial.connection.connection_id,
                "commit": str(request.new_commit),
                "outcome": "failed",
                "reason": failure,
                "resource_kind": resource_kind,
            },
        )
    ]


async def test_retrying_a_failed_update_starts_exactly_one_new_run(
    world: World, tmp_path: Path
) -> None:
    initial, request = await _started(world, tmp_path)
    failed = str(request.thread)
    # A request a sweep failed after its Run started; its Run stays as it was.
    stuck = (replace(request, state=UpdateRequestState.FAILED, detail="workflow_unavailable"),)
    _rewrite(world, initial.connection, lambda c: replace(c, requests=stuck))
    assert (await connection_view(world, initial)).state.value == "update_failed"
    for _ in range(2):  # a second click while it is pending asks for nothing more
        await world.content.source_connections.request_update(
            initial.connection.source_id, initial.connection.connection_id
        )
    (retried,) = (await connection_view(world, initial)).connection.requests
    assert (retried.state, retried.detail) == (UpdateRequestState.PENDING, None)
    await _sweeps(world.threads)
    (again,) = (await connection_view(world, initial)).connection.requests
    assert again.state is UpdateRequestState.STARTED
    assert again.thread not in {None, failed}
    runs = await world.threads.storage.threads.list_of_project(world.project_id, limit=50)
    assert sorted(str(run.thread_id) for run in runs) == sorted([failed, str(again.thread)])


async def test_a_start_cut_off_before_its_request_said_so_goes_on_with_its_run(
    world: World, tmp_path: Path
) -> None:
    """A stop between the Run's start and the request's mark, then the project content moved
    on: the next sweep follows the Run that start made, and starts no second one."""
    initial, request = await _started(world, tmp_path)
    cut_off = (replace(request, state=UpdateRequestState.PENDING, thread=None, detail=None),)
    _rewrite(world, initial.connection, lambda c: replace(c, requests=cut_off))
    await converter_workflow(world)  # a merged change: the latest project content moved on
    await _sweeps(world.restarted())
    (resumed,) = (await connection_view(world, initial)).connection.requests
    assert (resumed.state, resumed.thread) == (UpdateRequestState.STARTED, request.thread)
    runs = await world.threads.storage.threads.list_of_project(world.project_id, limit=50)
    assert [str(run.thread_id) for run in runs] == [request.thread]


async def test_retrying_an_update_whose_resumed_start_failed_starts_a_new_run(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A start cut off before its request said so, whose recovery then finds the Workflow
    version gone: the failed request names that Run, so "Update now" starts a new one."""
    initial, request = await _started(world, tmp_path)
    made = request.thread
    cut_off = (replace(request, state=UpdateRequestState.PENDING, thread=None, detail=None),)
    _rewrite(world, initial.connection, lambda c: replace(c, requests=cut_off))

    async def gone(_starts: ThreadStarts, _actor: object, _key: str) -> None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "Fictional: the Workflow version is gone.",
            details={"resource_kind": "item_version"},
        )

    with monkeypatch.context() as patched:
        patched.setattr(ThreadStarts, "resume", gone)
        await world.threads.source_updates.sweep()
    (failed,) = (await connection_view(world, initial)).connection.requests
    assert (failed.state, failed.thread) == (UpdateRequestState.FAILED, made)
    await world.content.source_connections.request_update(
        initial.connection.source_id, initial.connection.connection_id
    )
    await _sweeps(world.threads)
    (again,) = (await connection_view(world, initial)).connection.requests
    assert again.state is UpdateRequestState.STARTED
    assert again.thread not in {None, made}
    runs = await world.threads.storage.threads.list_of_project(world.project_id, limit=50)
    assert len(runs) == 2
