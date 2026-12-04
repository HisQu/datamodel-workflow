"""Real fictional source commits and the fake converter for M3-1 acceptance tests."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.git_host.model import MirrorIn
from dmw.content.process.tools import parse_tool
from dmw.content.public.git_host import UpdatePolicy, UpdateRequestState
from dmw.content.public.versioning import CollectionKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, ConnectorId, ThreadId, TurnId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.domain.turn_entries import ChangeSetResult, StepOutputPayload
from dmw.threads.frozen_scopes.versions import FrozenSourceVersion
from dmw.threads.run_removal.persistence.records import RunRecords
from tests.source_control.live_git import commit_file, git, new_local_repository
from tests.support import at
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, use, workflow
from tests.threads.services.tool_turns.test_ingestion_turns import PYTHON_TOOL_FILE, python_runtime
from tests.threads.tool_run_support import finish_run, input_value, request_of, run_finished
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.content.public.git_host import ConnectionView
    from dmw.content.public.services import CorpusChangeSetView
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import GitObjectId
    from tests.threads.support import FakeConnectorSocket, World

FEATURES: Final = [TOOL_RUNS]
ENTRIES_A: Final = {"1": "Fabelbach, first entry.", "2": "Sonstwo, second entry."}
ENTRIES_B: Final = {**ENTRIES_A, "2": "Sonstwo, revised entry.", "3": "Nirgends, new entry."}


async def source(world: World, tmp_path: Path) -> tuple[Path, CollectionVersionRef]:
    upstream = new_local_repository(tmp_path / "upstream")
    (upstream / "rg_json").mkdir()
    (upstream / "README.md").write_text("Fictional unselected file.\n", encoding="utf-8")
    (upstream / "rg_json/rg1.json").write_text(compact_json_text(ENTRIES_A), encoding="utf-8")
    assert git("add", "-A", cwd=upstream).returncode == 0
    assert git("commit", "-q", "-m", "Fictional A", cwd=upstream).returncode == 0
    hosted = await world.content.hosting.create(
        project_id=world.project_id,
        kind=CollectionKind.SOURCE,
        name="Fictional upstream",
        actor=world.host,
    )
    source_id = hosted.collection_id
    await world.content.hosting.configure_mirror(
        source_id, MirrorIn(str(upstream), ("main",), None)
    )
    fetched = await world.content.hosting.fetch_mirror(source_id)
    assert fetched is not None
    ((_branch, _old, commit),) = fetched.moved
    return upstream, CollectionVersionRef(source_id, commit)


async def update_now(world: World, view: ConnectionView) -> None:
    """A person's "Update now" on a source that follows an upstream: the request asks for a
    fetch and answers at once; the mirror loop's job fetches, then asks for the import of
    what it brought."""
    connection = view.connection
    await world.content.source_connections.request_update(
        connection.source_id, connection.connection_id
    )
    await world.content.mirror_jobs.run_due()


async def advance(world: World, upstream: Path, version: CollectionVersionRef) -> GitObjectId:
    commit = commit_file(upstream, "rg_json/rg1.json", compact_json_text(ENTRIES_B).encode())
    fetched = await world.content.hosting.fetch_mirror(version.collection_id)
    assert fetched is not None
    ((_branch, old, new),) = fetched.moved
    assert old == version.commit
    assert str(new) == commit
    return new


async def converter_workflow(world: World) -> str:
    proposal = Proposal(world)
    tool = await proposal.add(
        parse_tool(
            PYTHON_TOOL_FILE.replace(
                'accepts = ["workspace_file"]', 'accepts = ["source_version"]'
            ).encode()
        ).content
    )
    step = await proposal.add(
        tool_step(
            tool,
            inputs={
                "source": {
                    "source": "selector",
                    "selector": {"kind": "source_version", "version": 1, "paths": ["rg_json"]},
                }
            },
            propose={
                "output": "corpus",
                "as": {"kind": "corpus", "corpus": "bound", "mode": "upsert"},
                "title": "Import the fictional source",
            },
        )
    )
    pipeline = await proposal.add(workflow([use("convert", step)]))
    await proposal.merge()
    return pipeline


async def connect(
    world: World,
    version: CollectionVersionRef,
    pipeline: str,
    *,
    corpus_id: CollectionId | None = None,
    policy: UpdatePolicy = UpdatePolicy.AUTOMATIC,
) -> ConnectionView:
    bound = CollectionVersionRef.parse(str(world.bindings.corpus_version)).collection_id
    return await world.content.source_connections.connect(
        source_id=version.collection_id,
        corpus_id=corpus_id or bound,
        branch="main",
        policy=policy,
        workflow=pipeline,
        host=world.host,
    )


async def connection_view(world: World, initial: ConnectionView) -> ConnectionView:
    return next(
        view
        for view in await world.content.source_connections.views(initial.connection.source_id)
        if view.connection.connection_id == initial.connection.connection_id
    )


async def import_a(
    world: World,
    socket: FakeConnectorSocket,
    initial: ConnectionView,
    version: CollectionVersionRef,
) -> object:
    await world.threads.source_updates.sweep()
    await socket.wait_for("turn.start")
    start = at(socket.of_type("turn.start")[0], "payload")
    first = await convert(world, socket, start, version)
    current = await connection_view(world, initial)
    assert current.connection.requests[0].state is UpdateRequestState.PROPOSED
    assert current.connection.requests[0].detail == str(first.record.change_set_id)
    assert current.connection.last_imported is None
    assert {document.key for document in first.documents} == set(ENTRIES_A)
    await world.content.corpus_change_sets.merge(
        first.record.change_set_id,
        reviewed_head=first.head,
        actor=world.host,
        reason="Curator checked the fictional documents.",
    )
    current = await connection_view(world, initial)
    assert current.connection.last_imported == version.commit
    assert current.connection.requests == ()
    return start


async def convert(
    world: World,
    socket: FakeConnectorSocket,
    start: object,
    expected: CollectionVersionRef,
) -> CorpusChangeSetView:
    """Read the authorized source version's selected file as a file set (`tool_runs/2`), upload
    JSONL, finish and find the proposal."""
    turn_id = TurnId.parse(str(at(start, "turn_id")))
    access = at(start, "file_read")
    grant = await world.upload_tokens.authenticate(str(at(access, "token")))
    assert grant is not None
    assert (grant.turn_id, grant.connector_id) == (turn_id, world.connector_id)
    reads = world.threads.source_inputs
    frozen = await reads.allowed_input(turn_id, world.connector_id, "source")
    assert isinstance(frozen, FrozenSourceVersion)
    assert frozen.source == str(expected)
    assert frozen.commit == str(expected.commit)
    assert frozen.format == "dmw-source-version/1"
    assert at(request_of(start), "inputs", "source", "files") is True, "staged as a file set"
    assert input_value(start, "source") == frozen.model_dump(mode="json")
    for connector, name in ((world.connector_id, "other"), (ConnectorId.generate(), "source")):
        with pytest.raises(DmwError) as denied:
            await reads.allowed_input(turn_id, connector, name)
        assert denied.value.code is ErrorCode.RESOURCE_NOT_FOUND
    file_sets = world.threads.file_sets
    page = await file_sets.page(turn_id, world.connector_id, "source", offset=0, limit=2000)
    assert page.next_offset is None
    assert [entry.path for entry in page.entries] == ["files/rg_json/rg1.json"], "selected only"
    with pytest.raises(DmwError) as unselected:
        await file_sets.content(turn_id, world.connector_id, "source", "files/README.md")
    assert unselected.value.code is ErrorCode.RESOURCE_NOT_FOUND
    selected = "files/rg_json/rg1.json"
    entries = json.loads(await file_sets.content(turn_id, world.connector_id, "source", selected))
    assert isinstance(entries, dict)
    documents = b"".join(
        compact_json_text({"key": key, "text": text}).encode() + b"\n"
        for key, text in entries.items()
    )

    async def chunks() -> AsyncIterator[bytes]:
        yield documents

    stored = await world.threads.tool_uploads.receive(
        turn_id=turn_id,
        connector_id=world.connector_id,
        output="corpus",
        chunks=chunks(),
    )
    value: JsonValue = {
        "documents": {"sha256": stored.sha256, "size_bytes": stored.size_bytes},
        "document_count": len(entries),
        "segmentation": None,
    }
    await finish_run(
        socket,
        start,
        {"corpus": value, "findings": "Fictional conversion."},
        runtime=python_runtime(start),
    )
    thread_id = ThreadId.parse(str(at(start, "thread_id")))

    async def proposed() -> list[ChangeSetResult] | None:
        recorded = await world.threads.reads.entries(thread_id, after=0, limit=200)
        finished = [e.payload for e in recorded if isinstance(e.payload, ToolTurnFinishedPayload)]
        if finished:
            assert finished[0].outcome.value == "completed", finished[0].problem
        results = [
            e.payload.output
            for e in recorded
            if isinstance(e.payload, StepOutputPayload)
            and isinstance(e.payload.output, ChangeSetResult)
        ]
        return results or None

    results = await wait_until(proposed, f"source import proposal in Thread {thread_id}")
    await world.threads.source_updates.sweep()
    return await world.content.corpus_change_sets.view(ChangeSetId.parse(results[0].change_set_id))


async def fail_conversion(world: World, socket: FakeConnectorSocket) -> ThreadId:
    """The first update Run's converter fails on the host's PC with a tool problem, as a
    connector whose setup went wrong reports it; the Run whose step failed."""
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
    return thread_id


async def remove_run(world: World, thread_id: ThreadId) -> None:
    """What the one removal of Runs does: close the Run, then remove its records."""
    await world.threads.hosting.close(thread_id, world.host, actor_administers_project=True)
    await RunRecords(world.connection).remove(thread_id)
