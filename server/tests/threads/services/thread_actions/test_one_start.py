"""Spec: threads.md, "Invariants": a Run has one start, entry 1 of its path. Everything that asks a
Run's path for its project gets that start's: the results its tools read, its agent's memory index,
the rule for the server's keys, its forks and its facts as a run. A recording that starts twice is
refused before anything is stored. Real services; fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.content.versioning.pygit2_store import Pygit2VersionStoreProvider
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.ids import CollectionId, ProjectId
from dmw.threads.domain.entries import ForkOriginPayload, ThreadStartedPayload
from dmw.threads.protocol.turns import TurnKind
from dmw.threads.server_keys.hosts import ServerKeyHosts
from dmw.threads.services.thread_log.log import EntryDraft, ThreadLog
from tests.content.process.test_project_libraries import fictional_library
from tests.support import at, each
from tests.threads.hub_support import connected
from tests.threads.memories.test_memories import _draft, _passage, _thread
from tests.threads.services.thread_actions.test_thread_import import (
    _finished_thread,
    _recording,
    _request,
)
from tests.threads.services.tool_turns.test_html_page_turns import _page_workflow, _start

if TYPE_CHECKING:
    from dmw.content.versioning.ports import VersionStore
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _starts_again(world: World, run: LoadedThread, **named: object) -> LoadedThread:
    """The Run with a start entry as its path's last: it names `named`, else another project."""
    storage = world.threads.storage
    log = ThreadLog(storage, events=EventBus(), now=world.clock.now, retry_limit=3)
    first = run.path[0]
    assert isinstance(first.payload, ThreadStartedPayload)
    changed = named or {"project_id": str(ProjectId.generate())}
    draft = EntryDraft(author=first.author, payload=first.payload.model_copy(update=changed))
    await log.append(run.thread, draft, expected_last=None)
    return await world.threads.runner.load(run.thread.thread_id)


async def test_the_readers_of_a_runs_project_get_the_one_it_started_in(world: World) -> None:
    pipeline, version = await _page_workflow(world)
    run = await _starts_again(world, await _start(world, pipeline, version))
    thread_id, runner = run.thread.thread_id, world.threads.runner

    plan = runner.plan(
        run, turn_kind=TurnKind.STEP, step_key="render", covers=(), requested_by=world.host
    )
    await runner.turn_draft(run, plan)
    server_hosts = cast("ServerKeyHosts", SimpleNamespace(_threads=world.threads))
    _, of_the_keys = await ServerKeyHosts.host_and_project(server_hosts, thread_id)
    fork = await world.threads.starts.fork(
        thread_id,
        project_id=world.project_id,
        at_entry=run.view.last_number,
        title="A fictional fork",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="fork",
    )
    origin = fork.path[-1].payload
    assert isinstance(origin, ForkOriginPayload)
    facts = world.threads.knowledge.handoff.run_facts

    asked = {
        "accepted results": str(world.knowledge.asked_projects[-1]),
        "server keys": str(of_the_keys),
        "fork": origin.project_id,
        "run facts": (await facts(thread_id)).project_id,
        "run facts of the fork": (await facts(fork.thread.thread_id)).project_id,
    }
    assert asked == dict.fromkeys(asked, str(world.project_id))


async def test_an_agent_is_sent_the_memories_of_the_project_its_run_started_in(
    world: World,
) -> None:
    run = await _thread(world, tools=("read_memories",))
    draft = _draft(await _passage(world, run))
    kept = await world.threads.memories.memories.keep(world.project_id, draft, world.host)
    thread_id = (await _starts_again(world, run)).thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _passage(world, run, "How do we model the petitioner?")
        await socket.wait_for("turn.start")
        blocks = each(at(socket.of_type("turn.start")[0], "payload"), "input")
    assert str(kept.memory_id) in str(at(blocks[-1], "text"))


@pytest.mark.parametrize("named", ["workflow", "content version", "content version alone"])
async def test_a_later_start_is_opened_for_the_project_its_run_started_in(
    world: World, monkeypatch: pytest.MonkeyPatch, named: str
) -> None:
    """Another project's Workflow or content version is refused, and nothing of it is opened."""
    run = await _finished_thread(world)
    _, version, _, flow = await fictional_library(world.content)
    bound = run.view.bindings.model_copy(update={"content_version": str(version)})
    theirs: dict[str, object] = {"workflow": flow} if named == "workflow" else {"bindings": bound}
    if named == "content version alone":
        theirs["workflow"] = None
    opened, real = set[CollectionId](), Pygit2VersionStoreProvider.open

    def opening(provider: Pygit2VersionStoreProvider, collection: CollectionId) -> VersionStore:
        opened.add(collection)
        return real(provider, collection)

    monkeypatch.setattr(Pygit2VersionStoreProvider, "open", opening)
    with pytest.raises(DmwError) as refused:
        await _starts_again(world, run, **theirs)
    assert refused.value.code in {ErrorCode.DEFINITION_INVALID, ErrorCode.INVALID_VALUE}
    assert version.collection_id not in opened


async def test_a_recording_that_starts_twice_is_refused_and_nothing_is_stored(
    world: World,
) -> None:
    recorded = await _finished_thread(world)
    recording = await _recording(world, recorded)
    first, last = recording.entries[0], recording.entries[-1]
    again = last.model_copy(update={"number": last.number + 1, "payload": first.payload})
    twice = recording.model_copy(update={"entries": (*recording.entries, again)})

    with pytest.raises(DmwError) as refused:
        await world.threads.imports.import_recording(_request(world, recorded, twice))

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["rule"] == "more_than_one_start"
    reads, reader = world.threads.reads, world.host
    (stored,) = await reads.list_threads(world.project_id, reader=reader, limit=50)
    assert stored.thread_id == str(recorded.thread.thread_id)
