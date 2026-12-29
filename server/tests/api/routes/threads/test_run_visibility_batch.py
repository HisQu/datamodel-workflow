"""`RunVisibility` answers for many Runs as it does for one: `among`, `readable`, `sees` and
`scope` agree for every way of being a reader, with the permissions module A really gives.
Spec: threads.md T-13, `read_others_runs`. Fictional people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts import SystemGroup
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.kernel.refs import ThreadEntryRef
from tests.api.project_groups import leave_project_group
from tests.api.routes.threads.test_own_memories_routes import _project_with_a_passage
from tests.api.routes.threads.test_run_visibility_routes import _fork, _hand_over
from tests.api.routes.threads.test_writes_name_their_reader import _online, _post, _say, _start
from tests.api.run_members import Member, switch_off
from tests.api.threads_setup import _ok, connected_connector
from tests.support import at, facts_of

if TYPE_CHECKING:
    from dmw.api.resources import ApplicationResources
    from dmw.threads import ThreadsModule
    from tests.api.threads_setup import ApiWorld

pytest_plugins = ("tests.api.routes.threads.test_run_visibility_routes",)  # its `world`
pytestmark = pytest.mark.mongo_integration


async def _answers(
    threads: ThreadsModule, reader: UserId, runs: dict[ThreadId, str]
) -> list[set[str]]:
    """The names of the Runs the reader reads, as each way of asking has it."""
    visibility = threads.reads.visibility
    records = [await threads.reads.record(run) for run in runs]
    pairs = {(record.project_id, record.thread_id) for record in records}
    scope = await visibility.scope(reader, {project for project, _ in pairs})
    readable = await visibility.readable(pairs, reader)
    assert {pair: record.thread_id for pair, record in readable.items()} == {
        pair: pair[1] for pair in readable
    }
    return [
        {runs[run] for run in await visibility.among(records, reader)},
        {runs[run] for _, run in readable},
        {runs[record.thread_id] for record in records if await visibility.sees(reader, record)},
        {runs[run] for project, run in pairs if scope.covers(project, run)},
    ]


def test_every_way_of_asking_agrees_for_every_way_of_being_a_reader(world: ApiWorld) -> None:
    """Cleo starts the Run, Eve writes in it, Fay hosts it now, Bea forked it; Dan curates and
    so sees others' Runs; Pia administers the project, Ada only the installation. Ada started
    the reading and the Run elsewhere, where nobody else is a member."""
    contributors, administrators = SystemGroup.CONTRIBUTORS, SystemGroup.PROJECT_ADMINISTRATORS
    names = ("Bea", "Cleo", "Eve", "Fay")
    bea, cleo, eve, fay = (Member(world, name, contributors) for name in names)
    dan = Member(world, "Dan", contributors, SystemGroup.CURATORS)
    pia = Member(world, "Pia", administrators)
    cleos, run = _online(world, cleo), _start(world, cleo)
    with connected_connector(cleos):
        _ok(_post(world, cleo, f"/threads/{run}/attach", connector_id=cleos.connector_id))
        _ok(_say(world, eve, run), 201)
    _hand_over(cleos, run, fay)
    fork = _fork(world, bea.headers, "Fictional fork", run)
    other_project, entry, _quote = _project_with_a_passage(world, "Fictional elsewhere")
    elsewhere = entry.partition("#")[0]
    session = _ok(world.client.get("/api/accounts/sessions/current", headers=world.headers))
    ada = str(at(session, "user", "id"))
    leave_project_group(world.client, world.headers, world.project_id, administrators, ada)

    threads = cast(
        "ApplicationResources", world.client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    ).threads
    portal = world.client.portal
    assert portal is not None
    named = {run: "run", fork: "fork", world.thread_id: "reading", elsewhere: "elsewhere"}
    runs = {ThreadId.parse(thread_id): name for thread_id, name in named.items()}
    everything = {"run", "fork", "reading"}
    by_right = {dan.user_id: everything, pia.user_id: everything, ada: {*everything, "elsewhere"}}
    taking_part = {
        bea.user_id: {"fork"},
        cleo.user_id: {"run"},
        eve.user_id: {"run"},
        fay.user_id: {"run"},
    }
    own_runs = ("view", "propose")
    for permissions, expected in (
        (own_runs, by_right | taking_part),
        ((*own_runs, "see_others_runs"), by_right | dict.fromkeys(taking_part, everything)),
    ):
        switch_off(world, contributors, *permissions)
        for person, reads in expected.items():
            answers = portal.call(_answers, threads, UserId.parse(person), runs)
            assert answers == [reads] * 4, person

    project, elsewhere_project = (ProjectId.parse(p) for p in (world.project_id, other_project))
    readable = threads.reads.visibility.readable
    crossed = {
        (elsewhere_project, ThreadId.parse(run)),
        (project, ThreadId.parse(elsewhere)),
    }
    assert portal.call(readable, crossed, UserId.parse(ada)) == {}, "each in the other's project"

    # The Workflow a Run followed is told to its readers, in its own project.
    started = ThreadEntryRef(ThreadId.parse(world.thread_id), 1)
    followed = {started: str(facts_of(world.thread_body)["workflow"])}
    at_entries = threads.reads.workflows_at
    switch_off(world, contributors, *own_runs)
    assert portal.call(at_entries, project, [started], UserId.parse(dan.user_id)) == followed
    assert portal.call(at_entries, project, [started], UserId.parse(bea.user_id)) == {}
    assert portal.call(at_entries, elsewhere_project, [started], UserId.parse(ada)) == {}
