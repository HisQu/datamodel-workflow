"""M3-1: a corpus follows a hosted source; upstream movements become update requests."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.content.domain.collections import CollectionKind
from dmw.content.public.git_host import (
    ConnectionState,
    MirrorIn,
    RequestProgress,
    UpdatePolicy,
    UpdateRequestState,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.source_control.git_harness import GitHostHarness, GitUpstream

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.public.git_host import ConnectionView
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import GitObjectId

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
WORKFLOW = "01a15e50-0000-7000-8000-000000000009@" + "a" * 40
HOST = UserId.generate()


class _Fixture:
    def __init__(self, harness: GitHostHarness) -> None:
        self.harness = harness
        self.service = harness.connections()
        self.upstream: GitUpstream = harness.upstream()
        self.source: CollectionId
        self.corpus: CollectionId

    async def prepare(self) -> GitObjectId:
        host = self.harness.host
        self.source = (
            await host.create(
                project_id=PROJECT,
                kind=CollectionKind.SOURCE,
                name="Register",
                actor=UserId.generate(),
            )
        ).collection_id
        self.corpus = await self.harness.adopt(PROJECT, CollectionKind.CORPUS)
        first = self.upstream.commit("main", {"entries/1.txt": b"A\n"})
        await host.configure_mirror(self.source, MirrorIn(self.upstream.remote, ("main",), None))
        await host.fetch_mirror(self.source)
        return first

    async def update_now(self, connection_id: str) -> ConnectionView:
        """A person's "Update now": answered at once while the upstream is asked for; the
        mirror loop's job fetches once however often it was asked, then asks for the import
        of what it brought."""
        asked = await self.service.request_update(self.source, connection_id)
        assert asked.state is ConnectionState.FETCHING
        await self.service.request_update(self.source, connection_id)
        assert await self.harness.jobs.run_due() == 1
        (view,) = [
            v
            for v in await self.service.views(self.source)
            if v.connection.connection_id == connection_id
        ]
        return view

    async def upstream_moves(self, text: bytes) -> GitObjectId:
        commit = self.upstream.commit("main", {"entries/1.txt": text})
        await self.harness.host.fetch_mirror(self.source)
        return commit


@pytest_asyncio.fixture
async def fixture(tmp_path: Path) -> _Fixture:
    prepared = _Fixture(GitHostHarness(tmp_path))
    prepared.first = await prepared.prepare()  # type: ignore[attr-defined]
    return prepared


async def test_an_automatic_connection_requests_each_new_commit_once(fixture: _Fixture) -> None:
    first: GitObjectId = fixture.first  # type: ignore[attr-defined]
    view = await fixture.service.connect(
        source_id=fixture.source,
        corpus_id=fixture.corpus,
        branch="main",
        policy=UpdatePolicy.AUTOMATIC,
        workflow=WORKFLOW,
        host=HOST,
    )
    connection_id = view.connection.connection_id
    # The commit the branch held when it was connected needs its first import.
    assert [r.new_commit for r in view.connection.requests] == [first]
    assert view.state is ConnectionState.UPDATE_PENDING

    second = await fixture.upstream_moves(b"B\n")
    assert await fixture.service.process_events(fixture.source) == 1
    assert await fixture.service.process_events(fixture.source) == 0, "events are read once"

    (found,) = await fixture.service.views(fixture.source)
    assert found.upstream == second
    assert [(r.old_commit, r.new_commit) for r in found.connection.requests] == [
        (None, first),
        (first, second),
    ]

    # The first import is merged: the next request's old commit is the imported one.
    await fixture.service.imported(fixture.source, connection_id, first)
    third = await fixture.upstream_moves(b"C\n")
    await fixture.service.process_events(fixture.source)
    (found,) = await fixture.service.views(fixture.source)
    assert found.connection.last_imported == first
    assert [(r.old_commit, r.new_commit) for r in found.connection.requests] == [
        (first, second),
        (first, third),
    ]
    assert [r.new_commit for _, r in await fixture.service.pending(fixture.source)] == [
        second,
        third,
    ]


async def test_an_on_demand_connection_only_notes_news_until_asked(fixture: _Fixture) -> None:
    view = await fixture.service.connect(
        source_id=fixture.source,
        corpus_id=fixture.corpus,
        branch="main",
        policy=UpdatePolicy.ON_DEMAND,
        workflow=WORKFLOW,
        host=HOST,
    )
    assert view.connection.requests == ()
    assert view.state is ConnectionState.UPDATE_AVAILABLE
    second = await fixture.upstream_moves(b"B\n")

    assert await fixture.service.process_events(fixture.source) == 0
    assert await fixture.service.pending(fixture.source) == []

    asked = await fixture.update_now(view.connection.connection_id)
    assert [r.new_commit for r in asked.connection.requests] == [second]
    again = await fixture.update_now(view.connection.connection_id)
    assert again.connection.requests == asked.connection.requests


async def test_progress_only_moves_forward_and_survives_a_restart(fixture: _Fixture) -> None:
    view = await fixture.service.connect(
        source_id=fixture.source,
        corpus_id=fixture.corpus,
        branch="main",
        policy=UpdatePolicy.AUTOMATIC,
        workflow=WORKFLOW,
        host=HOST,
    )
    (request,) = view.connection.requests
    connection_id = view.connection.connection_id

    await fixture.service.mark(
        fixture.source,
        connection_id,
        RequestProgress(request.new_commit, UpdateRequestState.STARTED, thread="thread-1"),
    )
    await fixture.service.mark(
        fixture.source,
        connection_id,
        RequestProgress(request.new_commit, UpdateRequestState.PENDING),
    )

    reopened = fixture.harness.connections()
    (found,) = await reopened.views(fixture.source)
    (stored,) = found.connection.requests
    assert (stored.state, stored.thread) == (UpdateRequestState.STARTED, "thread-1")
    assert found.state is ConnectionState.UPDATE_RUNNING
    assert await reopened.pending(fixture.source) == []


async def test_a_connection_needs_a_corpus_of_the_sources_project(fixture: _Fixture) -> None:
    elsewhere = await fixture.harness.adopt(ProjectId.generate(), CollectionKind.CORPUS)
    with pytest.raises(DmwError) as foreign:
        await fixture.service.connect(
            source_id=fixture.source,
            corpus_id=elsewhere,
            branch="main",
            policy=UpdatePolicy.AUTOMATIC,
            workflow=WORKFLOW,
            host=HOST,
        )
    assert foreign.value.code is ErrorCode.INVALID_VALUE
    with pytest.raises(DmwError):
        await fixture.service.connect(
            source_id=fixture.source,
            corpus_id=fixture.corpus,
            branch="main",
            policy=UpdatePolicy.AUTOMATIC,
            workflow="not a workflow reference",
            host=HOST,
        )
