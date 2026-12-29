"""Spec: workflows.md E-4: a prompt takes in another Run's results for one person: a preview for
its viewer, an asked step for who asked, an automatic step for the Run's host now, a plan unit
for its batch's starter. That person may read the project and the Run at that moment. The real
module A decides, by its groups, over a disposable MongoDB. Fictional people and data only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from dmw.accounts import ProjectRole, SystemGroup
from dmw.accounts.domain.permission_sets import Permission, grants_of
from dmw.api.composition.review_authority import ReviewAuthority
from dmw.api.routes.threads.conversation import read_prompt_parts
from dmw.api.routes.threads.dependencies import ThreadCaller
from dmw.api.routes.threads.prompt_part_bodies import PromptPartsRequestBody
from dmw.api.threads_people import AccountsPeoplePermissions
from dmw.api.threads_ports import AccountsProjectReaders
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId, HostOfferId, ProjectId, ThreadId
from dmw.threads.batches.domain.states import BatchItemState
from dmw.threads.batches.services.plan_execution import PlanExecution
from dmw.threads.domain.entries import ProblemPayload
from dmw.threads.preparation.earlier_results import HEADING
from dmw.threads.protocol.turns import TurnKind
from tests.accounts import support as module_a
from tests.accounts.support import principal_of
from tests.threads.batch_support import finish, settle, started_turns
from tests.threads.batches.test_plan_executor import planned, submit
from tests.threads.hub_support import connected
from tests.threads.preparation.test_earlier_results_of_the_project import (
    NAME,
    UNAVAILABLE,
    imported_with,
    store_output,
)
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.accounts import AccountsModule, GroupId, User
    from dmw.kernel.ids import UserId
    from dmw.threads.batches import BatchItemRecord, BatchRecord
    from dmw.threads.domain.turn_entries import RecordedProblem
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@dataclass
class People:
    """The world's project in module A: Ada administers it; Ben, the world's host, is its one
    contributor; Cleo is a reader, who sees others' Runs."""

    world: World
    accounts: AccountsModule
    ada: User
    ben: User
    cleo: User
    cleos_pc: ConnectorId
    contributors: GroupId

    async def let_ben_see_others_runs(self, *, allowed: bool) -> None:
        seeing = (Permission.SEE_OTHERS_RUNS,) if allowed else ()
        grants = grants_of(Permission.VIEW, Permission.PROPOSE, *seeing)
        await self.accounts.groups.set_grants(
            principal_of(self.ada), self.contributors, grants, reason=None
        )

    async def let_ben_read_the_project(self, *, allowed: bool) -> None:
        members = self.accounts.group_members
        change = members.add_member if allowed else members.remove_member
        await change(principal_of(self.ada), self.contributors, self.ben.id)

    async def previewed(self, run: ThreadId, viewer: User) -> tuple[str, RecordedProblem | None]:
        """The prompt and the earlier results' problem in the preview the route gives `viewer`:
        a refused part has no text, reference or prompt, and the other part stays."""
        caller = ThreadCaller(principal_of(viewer), self.accounts, self.world.threads)
        body = PromptPartsRequestBody(step_key="extract")
        shown = await read_prompt_parts(str(run), body, caller)
        parts = {part.use.placeholder: part for part in shown.parts}
        assert parts["document"].text
        earlier = parts["earlier"]
        if earlier.problem is not None:
            assert (earlier.text, earlier.use.references_read, shown.prompt) == (None, (), None)
        return shown.prompt or "", earlier.problem


@pytest_asyncio.fixture
async def people(
    processes_world: World,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path_factory: pytest.TempPathFactory,
) -> AsyncIterator[People]:
    world = processes_world
    settings = tmp_path_factory.mktemp("module-a")
    async with module_a.open_test_accounts(settings, module_a.ControlledClock()) as accounts:
        ada = await module_a.set_up_administrator(accounts)
        with monkeypatch.context() as patched:  # the project whose content the world holds
            patched.setattr(ProjectId, "generate", lambda: world.project_id)
            project = await module_a.create_project(accounts, ada, "Fictional project")
        ben = await module_a.invite_and_accept(accounts, ada, "ben", project=project)
        cleo = await module_a.invite_and_accept(
            accounts, ada, "cleo", project=project, role=ProjectRole.READER
        )
        group = await module_a.project_group(accounts, ada, project.id, SystemGroup.CONTRIBUTORS)
        world.host, cleos_pc = ben.id, ConnectorId.generate()
        world.identity.connectors |= {world.connector_id: ben.id, cleos_pc: cleo.id}
        authority = ReviewAuthority(accounts, world.content)
        world.threads = world.restarted(
            people_permissions=AccountsPeoplePermissions(accounts, authority),
            project_readers=AccountsProjectReaders(accounts),
        )
        yield People(world, accounts, ada, ben, cleo, cleos_pc, group)
        await world.shut_down_threads()


async def recorded_problem(world: World, run: ThreadId) -> tuple[str, dict[str, object]]:
    """The code and details of the one problem in the Run's log, once it is there."""

    async def found() -> list[RecordedProblem] | None:
        path = (await world.threads.runner.load(run)).path
        assert "turn_requested" not in {entry.payload.kind for entry in path}
        return [
            entry.payload.problem for entry in path if isinstance(entry.payload, ProblemPayload)
        ] or None

    (problem,) = await wait_until(found, "the step's problem")
    return problem.code, dict(problem.details)


async def ask(world: World, run: ThreadId, asker: User, *, again: str = "") -> None:
    """The person's Run or Try again of the step."""
    await world.threads.conversation.request_turn(
        run,
        turn_kind=TurnKind.STEP,
        step_key="extract",
        step=None,
        input_entries={},
        client_key=f"asked-by-{asker.id}{again}",
        actor=asker.id,
    )


@pytest.mark.parametrize(
    ("of_the_project", "problem"),
    [
        (False, ("invalid_value", UNAVAILABLE)),
        (True, ("permission_denied", {"reason": "project_access_ended"})),
    ],
)
async def test_access_given_back_takes_effect_by_run_never_by_itself(
    people: People, *, of_the_project: bool, problem: tuple[str, dict[str, str]]
) -> None:
    """The host of an automatic step lost Ada's Run, or lost the project, where not even his own
    result is read for him: the step records the problem and sends nothing. Access given back
    starts nothing by itself; Run then sends the result."""
    world = people.world
    owner, change = (
        (people.ben, people.let_ben_read_the_project)
        if of_the_project
        else (people.ada, people.let_ben_see_others_runs)
    )
    (run,) = await imported_with(
        world, await store_output(world, world.project_id, NAME, by=owner.id)
    )
    await change(allowed=False)
    async with connected(world) as socket:
        await world.threads.hosting.attach(run, world.connector_id, people.ben.id)
        assert await recorded_problem(world, run) == problem
        assert NAME not in str((await world.threads.runner.load(run)).path)

        await change(allowed=True)
        assert NAME in (await people.previewed(run, people.ben))[0]
        await world.threads.runner.advance(run)
        await settle(world, socket)
        assert started_turns(socket) == []

        await ask(world, run, people.ben)
        await socket.wait_for("turn.start")
        assert NAME in str(started_turns(socket))


async def test_an_automatic_step_reads_for_the_host_now(people: People) -> None:
    """Cleo started the Run and may read Ada's result. Handed to Ben, who may not, its step
    stops; handed back to her, it goes on by itself."""
    world = people.world
    adas = await store_output(world, world.project_id, NAME, by=people.ada.id)
    (run,) = await imported_with(world, adas, by=people.cleo.id)
    await people.let_ben_see_others_runs(allowed=False)

    async def hand_over(giver: User, taker: User, pc: ConnectorId) -> None:
        offer = await world.threads.offers.offer_host(run, taker.id, giver.id)
        seen = (await world.threads.runner.load(run)).view.last_number
        await world.threads.offers.accept(
            HostOfferId(offer.offer_id), connector_id=pc, expected_last_entry=seen, actor=taker.id
        )

    async with connected(world) as bens, connected(world, connector_id=people.cleos_pc) as cleos:
        await hand_over(people.cleo, people.ben, world.connector_id)
        assert await recorded_problem(world, run) == ("invalid_value", UNAVAILABLE)
        await hand_over(people.ben, people.cleo, people.cleos_pc)
        await cleos.wait_for("turn.start")
        assert NAME in str(started_turns(cleos))
        assert started_turns(bens) == []


async def test_an_asked_step_reads_for_who_asked(people: People) -> None:
    """On a host that serves participants, asker and host with opposite rights: in Ben's Run
    the step Cleo asks for reads Ada's result, in Cleo's Run the one Ben asks for doesn't."""
    world = people.world
    adas = await store_output(world, world.project_id, NAME, by=people.ada.id)
    (bens_run,) = await imported_with(world, adas)
    (cleos_run,) = await imported_with(world, adas, by=people.cleo.id)
    await people.let_ben_see_others_runs(allowed=False)

    routes = AsyncMock()
    routes.serves_participants.return_value = True
    world.threads.runner.route_sharing.connect(routes)
    async with connected(world) as bens, connected(world, connector_id=people.cleos_pc) as cleos:
        await world.threads.hosting.attach(bens_run, world.connector_id, people.ben.id)
        assert await recorded_problem(world, bens_run) == ("invalid_value", UNAVAILABLE)
        await ask(world, bens_run, people.cleo)
        await bens.wait_for("turn.start")
        (first,) = started_turns(bens)
        assert NAME in str(first)
        await finish(bens, str(first["turn_id"]))
        # Her next one finds its session gone: the retry nobody asks for reads for Ben, the host.
        await ask(world, bens_run, people.cleo, again="-again")
        await bens.wait_for("turn.start", count=2)
        gone = str(started_turns(bens)[1]["turn_id"])
        await finish(bens, gone, outcome="failed", contact="none", code="agent_session_unavailable")
        await settle(world, bens)
        last = (await world.threads.runner.load(bens_run)).path[-1].payload
        assert isinstance(last, ProblemPayload)
        assert (last.concerns.candidate, last.problem.details) == (
            "step:extract:fresh",
            UNAVAILABLE,
        )
        assert len(started_turns(bens)) == 2

        await world.threads.hosting.attach(cleos_run, people.cleos_pc, people.cleo.id)
        await cleos.wait_for("turn.start")
        (start,) = started_turns(cleos)
        assert NAME in str(start), "the automatic step reads for Cleo, its host"
        await finish(cleos, str(start["turn_id"]), outcome="failed")
        await settle(world, cleos)
        with pytest.raises(DmwError) as refused:
            await ask(world, cleos_run, people.ben)
        assert refused.value.details == UNAVAILABLE
        assert len(started_turns(cleos)) == 1


async def test_a_preview_reads_for_its_viewer_and_every_cause_is_one_refusal(
    people: People,
) -> None:
    """Cleo, who sees others' Runs, previews Ada's result in Ben's Run. For Ben, its host, one
    problem, word for word: Ada's result, a damaged one of hers (nothing of her Run is read), a
    Run that never was, one of another project, an entry of his own that is no result, and
    Ada's named after one he reads."""
    world = people.world
    adas = await store_output(world, world.project_id, NAME, by=people.ada.id)
    damaged = await store_output(world, world.project_id, NAME, by=people.ada.id)
    await world.connection.document_collection("threads_entries").update_many(
        {"thread_id": ThreadId.parse(damaged.split("#")[0]).value}, {"$set": {"payload": {}}}
    )
    bens = await store_output(world, world.project_id, NAME)
    *refused, allowed = await imported_with(
        world,
        adas,
        damaged,
        f"{ThreadId.generate()}#3",
        await store_output(world, ProjectId.generate(), NAME),
        f"{bens.split('#')[0]}#1",
        f"{bens} {adas}",
        bens,
    )
    await people.let_ben_see_others_runs(allowed=False)

    assert NAME in (await people.previewed(refused[0], people.cleo))[0]
    assert NAME in (await people.previewed(allowed, people.ben))[0]
    problems = [(await people.previewed(run, people.ben))[1] for run in refused]
    assert problems == [problems[0]] * 6
    assert problems[0] is not None
    assert (problems[0].code, problems[0].details) == ("invalid_value", UNAVAILABLE)


async def test_a_step_that_names_another_projects_result_sends_nothing(people: People) -> None:
    """The step records the one refusal, and nothing of the other project is in the Run."""
    world = people.world
    (run,) = await imported_with(world, await store_output(world, ProjectId.generate(), NAME))
    async with connected(world) as socket:
        await world.threads.hosting.attach(run, world.connector_id, people.ben.id)
        assert await recorded_problem(world, run) == ("invalid_value", UNAVAILABLE)
        await settle(world, socket)
        assert started_turns(socket) == []
    assert NAME not in str((await world.threads.runner.load(run)).path)


async def first_unit_done(world: World, socket: FakeConnectorSocket, batch: BatchRecord) -> None:
    """Ben's batch, paused with its first unit done, on whose result the second waits."""
    await world.threads.batches.controls.start(batch.batch_id, world.host)
    await socket.wait_for("turn.start", count=2)
    await world.threads.batches.controls.pause(batch.batch_id, world.host)
    await submit(world, socket, started_turns(socket)[0])


async def second_unit_after_a_round(world: World, batch: BatchRecord) -> BatchItemRecord:
    await world.threads.batches.controls.resume(batch.batch_id, world.host)
    await world.threads.batches.scheduler.sweep()
    return (await world.threads.batches.storage.items.all_of(batch.batch_id))[1]


async def test_a_plan_unit_reads_for_the_batchs_starter(
    people: People, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Out of the project, Ben's next unit fails before its earlier part is opened, and starts no
    Run. Back in it, his new attempt reads the earlier part."""
    world = people.world
    batch = await planned(world)  # its plan's own Run uses the connector first
    async with connected(world) as socket:
        await first_unit_done(world, socket, batch)
        await people.let_ben_read_the_project(allowed=False)
        failed = await second_unit_after_a_round(world, batch)
        assert (failed.state, failed.thread_id) == (BatchItemState.FAILED, None)
        assert failed.problem is not None
        assert failed.problem.code == "permission_denied"
        assert failed.problem.details == {"reason": "project_access_ended"}
        with monkeypatch.context() as patched:
            patched.setattr(PlanExecution, "final_output", opened := AsyncMock())
            with pytest.raises(DmwError, match="no longer read"):
                await world.threads.batches.execution.bindings(batch, failed)
        opened.assert_not_awaited()

        await people.let_ben_read_the_project(allowed=True)
        await world.threads.batches.controls.retry_item(batch.batch_id, 1, world.host)
        await socket.wait_for("turn.start", count=3)
        assert HEADING in str(started_turns(socket)[2])


async def test_a_project_deleted_during_preparation_holds_step_and_unit(
    people: People, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: F121: what a deleted project holds goes on after its restore. Deleted while module A
    is asked about Ada's Run for a step, by itself or by Ben's Run, or about the project for a
    plan unit, none records a problem, and step and unit then run by themselves."""
    world, removed = people.world, people.world.removed_projects.removed
    adas = await store_output(world, world.project_id, NAME, by=people.ada.id)
    (run,) = await imported_with(world, adas)

    async def deleted_when_asked(*_asked: object) -> frozenset[UserId]:
        removed.add(world.project_id)
        return frozenset()  # a deleted project grants nobody anything, nor admits them

    batch = await planned(world)  # its plan's own Run uses the connector first
    async with connected(world) as socket:
        await first_unit_done(world, socket, batch)
        with monkeypatch.context() as patched:
            patched.setattr(AccountsPeoplePermissions, "see_others_runs", deleted_when_asked)
            await world.threads.hosting.attach(run, world.connector_id, people.ben.id)
            assert removed == {world.project_id}
            removed.clear()
            with pytest.raises(DmwError, match="project is deleted"):
                await ask(world, run, people.ben)
            removed.clear()
            patched.setattr(AccountsProjectReaders, "may_read", deleted_when_asked)
            held = await second_unit_after_a_round(world, batch)
            assert removed == {world.project_id}
        assert (held.state, held.problem) == (BatchItemState.RUNNING, None)
        path = (await world.threads.runner.load(run)).path
        assert not {"problem", "turn_requested"} & {entry.payload.kind for entry in path}

        removed.clear()
        await world.threads.runner.advance(run)
        await world.threads.batches.scheduler.sweep()
        await socket.wait_for("turn.start", count=4)
