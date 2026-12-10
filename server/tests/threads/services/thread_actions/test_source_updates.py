"""M3-1 acceptance: source events run a frozen, authorized import on the host's connector.

All Git content, documents, identities and database records are fictional.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.content.git_host.connection_records import read_connections, write_connections
from dmw.content.public.corpus import SourceVersionChange
from dmw.content.public.git_host import UpdatePolicy, UpdateRequestState
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads import AgentRoute
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.run_scope import RunScope
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.services.thread_actions.source_updates import WAITING_FOR_HOST
from tests.content.mongo_support import (
    mongo_test_connection,
    mongo_test_settings,
)
from tests.support import at
from tests.threads.fictional_threads import AGENT_ID
from tests.threads.hub_support import connected
from tests.threads.source_update_support import (
    ENTRIES_B,
    FEATURES,
    advance,
    connect,
    connection_view,
    convert,
    converter_workflow,
    import_a,
    source,
    update_now,
)
from tests.threads.support import World, build_world, threads_settings_toml

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.content.public.git_host import ConnectionView
    from tests.threads.support import FakeConnectorSocket

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest_asyncio.fixture
async def world(tmp_path: Path) -> AsyncIterator[World]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=threads_settings_toml()
        + "\n[content.hosting]\nallow_local_mirrors = true\n",
    )
    async with mongo_test_connection(settings) as connection:
        built = await build_world(settings, connection)
        try:
            yield built
        finally:
            await built.check_engine.stop()


async def _import_baseline(
    world: World,
    socket: FakeConnectorSocket,
    initial: ConnectionView,
    version: CollectionVersionRef,
    *,
    partial: bool,
) -> object:
    start = await import_a(world, socket, initial, version)
    if partial:
        # Spec: a sample must not become the old commit of a full import.
        directory = world.content.hosting.directory_of(version.collection_id)
        data = read_connections(directory)
        write_connections(
            directory,
            replace(
                data,
                connections=tuple(replace(c, imported_selection=("1",)) for c in data.connections),
            ),
        )
    return start


@pytest.mark.parametrize("partial_baseline", [False, True])
async def test_upstream_b_imported_a_event_runs_once_with_server_provenance(
    world: World,
    tmp_path: Path,
    *,
    partial_baseline: bool,
) -> None:
    upstream, version_a = await source(world, tmp_path)
    pipeline = await converter_workflow(world)
    initial = await connect(world, version_a, pipeline)
    assert initial.connection.requests[0].new_commit == version_a.commit
    async with connected(world, features=FEATURES) as socket:
        first_start = await _import_baseline(
            world, socket, initial, version_a, partial=partial_baseline
        )
        corpus_id = initial.connection.corpus_id
        latest_corpus = await world.content.corpora.latest_version(corpus_id)
        latest_content = await world.content.project_content.latest_version(world.project_id)

        commit_b = await advance(world, upstream, version_a)
        version_b = CollectionVersionRef(version_a.collection_id, commit_b)
        current = await connection_view(world, initial)
        assert (current.upstream, current.connection.last_imported) == (commit_b, version_a.commit)
        assert current.connection.requests == (), "views must not consume the event"
        # This sweep alone must discover B and start its Workflow on the online connector.
        await world.threads.source_updates.sweep()
        await socket.wait_for("turn.start", count=2)
        current = await connection_view(world, initial)
        (request,) = current.connection.requests
        assert request.state is UpdateRequestState.STARTED
        assert request.old_commit == (None if partial_baseline else version_a.commit)
        assert request.new_commit == commit_b
        assert request.thread is not None
        loaded = await world.threads.runner.load(ThreadId.parse(request.thread))
        # F55, F67: it went live with the connector's only ready agent, so a message runs.
        assert (loaded.view.settings.route, loaded.view.bindings.content_version) == (
            AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None),
            str(latest_content),
        )
        assert loaded.view.bindings.corpus_version == str(latest_corpus)
        assert loaded.view.bindings.source_version == str(version_b)
        await world.threads.source_updates.sweep()
        repeated = await connection_view(world, initial)
        assert repeated.connection.requests == current.connection.requests
        assert len(socket.of_type("turn.start")) == 2
        second_start = at(socket.of_type("turn.start")[1], "payload")
        assert at(second_start, "thread_id") == request.thread
        assert at(second_start, "thread_id") != at(first_start, "thread_id")
        second = await convert(world, socket, second_start, version_b)
        assert {document.key for document in second.documents} == {"2", "3"}
        provenance = second.record.corpus_import
        assert provenance is not None
        assert provenance.source_version == SourceVersionChange(
            source_id=str(version_a.collection_id),
            old=None if partial_baseline else str(version_a.commit),
            new=str(commit_b),
        )
        entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
        requested = next(
            e.payload for e in entries if isinstance(e.payload, ToolTurnRequestedPayload)
        )
        assert requested.versions_used.source_version == str(version_b)
        assert (await connection_view(world, initial)).connection.requests[
            0
        ].state is UpdateRequestState.PROPOSED
        await world.content.corpus_change_sets.merge(
            second.record.change_set_id,
            reviewed_head=second.head,
            actor=world.host,
            reason="Curator checked B.",
        )
        final = await world.content.corpora.latest_version(corpus_id)
        documents = await world.content.corpora.list_documents(final, offset=0, limit=50)
        for document in documents.documents:
            if document.key in ENTRIES_B:
                opened = await world.content.corpora.open_document_in_version(
                    final, document.reference.item_id
                )
                assert opened.document.text == ENTRIES_B[document.key]
        assert set(ENTRIES_B) <= {document.key for document in documents.documents}
        assert (await connection_view(world, initial)).connection.last_imported == commit_b


async def test_on_demand_waits_for_a_request_after_the_source_moves(
    world: World,
    tmp_path: Path,
) -> None:
    upstream, version_a = await source(world, tmp_path)
    pipeline = await converter_workflow(world)
    bound = await world.content.corpora.corpus_overview(
        CollectionVersionRef.parse(str(world.bindings.corpus_version)).collection_id
    )
    second_corpus = await world.content.corpora.create_corpus(
        project_id=world.project_id,
        name="Fictional on-demand corpus",
        segmentation=bound.segmentation,
        actor=world.host,
    )
    initial = await connect(
        world,
        version_a,
        pipeline,
        corpus_id=second_corpus.record.collection_id,
        policy=UpdatePolicy.ON_DEMAND,
    )
    commit_b = await advance(world, upstream, version_a)
    async with connected(world, features=FEATURES) as socket:
        await world.threads.source_updates.sweep()
        current = await connection_view(world, initial)
        assert current.upstream == commit_b
        assert current.connection.requests == ()
        assert (
            await world.threads.storage.threads.list_of_project(
                world.project_id, runs=RunScope.whole([world.project_id]), limit=50
            )
            == []
        )
        assert socket.of_type("turn.start") == []
        await update_now(world, initial)
        await world.threads.source_updates.sweep()
        await socket.wait_for("turn.start")
        current = await connection_view(world, initial)
        assert len(current.connection.requests) == 1
        assert current.connection.requests[0].new_commit == commit_b
        await convert(
            world,
            socket,
            at(socket.of_type("turn.start")[0], "payload"),
            CollectionVersionRef(version_a.collection_id, commit_b),
        )


async def test_an_offline_hosts_saved_thread_attaches_when_the_connector_returns(
    world: World,
    tmp_path: Path,
) -> None:
    _, version = await source(world, tmp_path)
    initial = await connect(world, version, await converter_workflow(world))
    await world.threads.source_updates.sweep()
    current = await connection_view(world, initial)
    (request,) = current.connection.requests
    assert request.state is UpdateRequestState.STARTED
    assert request.detail == WAITING_FOR_HOST
    assert request.thread is not None
    thread_id = ThreadId.parse(request.thread)
    loaded = await world.threads.runner.load(thread_id)
    assert loaded.view.state is ThreadState.SAVED
    async with connected(world, features=FEATURES) as socket:
        await world.threads.source_updates.sweep()
        await socket.wait_for("turn.start")
        current = await connection_view(world, initial)
        assert current.connection.requests[0].thread == request.thread
        assert current.connection.requests[0].detail is None
        start = at(socket.of_type("turn.start")[0], "payload")
        assert at(start, "thread_id") == request.thread
        await convert(world, socket, start, version)
