"""Spec (Johannes, 3 Nov 23:42: "remove that accident of a run completely"; the orchestrator's
assignment, 4 Nov 08:06): a change set a Run itself proposed, and that is scrapped, goes with the
Run. A change set it proposed that is still open, or that also draws on another Run's entries,
keeps the Run, as does one reopened after the dry run. Module B erases the change set; the
erasure of Runs lists, freezes and calls it.

The Run is the one the Extraction (new) end-to-end test makes (fictional data only). The change
set is opened at module B's own service with the Run's entry as its origin, as a tool turn's
proposal records it.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.resources import ApplicationResources
from dmw.content.public.project import CreateItem, OntologyModuleContent
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.data import RunResults
from dmw.data.knowledge.services.result_erasure import ResultErasure
from dmw.kernel.ids import ChangeSetId, ProjectId, ThreadId, UserId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.persistence.entries import ENTRIES_COLLECTION_NAME
from tests.e2e.test_run_erasure import RELEASE, _confirmed, _erasure, _root
from tests.fictional_ontologies import CORE_TURTLE
from tests.support import admit_any_pins, at, each

if TYPE_CHECKING:
    from collections.abc import Sequence

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

SCRAP_REASON: Final = "A try-out's output, scrapped before its Run goes."


def _resources(world: ApiWorld) -> ApplicationResources:
    resources = world.client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    return resources


def _actor(world: ApiWorld) -> UserId:
    current = world.client.get("/api/accounts/sessions/current", headers=world.headers)
    assert current.status_code == 200, current.text
    return UserId.parse(str(at(current.json(), "user", "id")))


def _proposed(world: ApiWorld, *origins: str) -> str:
    """A change set saved from these Run entries (`<thread>#<number>`), as a tool turn saves it."""
    content = _resources(world).content
    actor = _actor(world)

    async def propose() -> str:
        view = await content.project_change_sets.propose(
            project_id=ProjectId.parse(world.project_id),
            title="Fictional annotations from a try-out",
            edits=[
                CreateItem(
                    OntologyModuleContent(
                        kind="ontology_module", name="Fictional try-out", turtle=CORE_TURTLE
                    )
                )
            ],
            actor=actor,
            origin=ChangeSetOrigin(
                thread_entries=tuple(ThreadEntryRef.parse(origin) for origin in origins)
            ),
            admit_pins=admit_any_pins,
        )
        return str(view.record.change_set_id)  # type: ignore[union-attr]

    assert world.client.portal is not None
    return world.client.portal.call(propose)


def _scrapped(world: ApiWorld, change_set_id: str) -> None:
    content = _resources(world).content
    actor = _actor(world)

    async def scrap() -> None:
        await content.change_sets.scrap_change_set(
            ChangeSetId.parse(change_set_id), actor=actor, reason=SCRAP_REASON
        )

    assert world.client.portal is not None
    world.client.portal.call(scrap)


def _reopened(world: ApiWorld, change_set_id: str) -> None:
    content = _resources(world).content
    actor = _actor(world)

    async def reopen() -> None:
        await content.change_sets.reopen_change_set(
            ChangeSetId.parse(change_set_id), actor=actor, reason="Needed after all."
        )

    assert world.client.portal is not None
    world.client.portal.call(reopen)


def _change_set_status(world: ApiWorld, change_set_id: str) -> int:
    return world.client.get(
        f"/api/content/change-sets/{change_set_id}", headers=world.headers
    ).status_code


def _unit_entry(world: ApiWorld, root: str) -> str:
    status, dry = _erasure(world, {"thread_ids": [root], "dry_run": True})
    assert status == 200, dry
    [unit] = [str(run) for run in each(at(dry, "inventory", "sub_runs"))]
    return f"{unit}#1"


def test_a_change_set_the_run_proposed_and_was_scrapped_goes_with_it(
    extracted_world: ApiWorld,
) -> None:
    root = _root(extracted_world)
    change_set = _proposed(extracted_world, _unit_entry(extracted_world, root))
    _scrapped(extracted_world, change_set)
    dry, confirmed = _confirmed(extracted_world, root)
    assert at(dry, "inventory", "kept") == {}
    assert at(dry, "inventory", "proposals") == [change_set]

    status, erased = _erasure(extracted_world, confirmed)

    assert status == 200, erased
    assert _change_set_status(extracted_world, change_set) == 404, "the scrapped proposal went"
    gone = extracted_world.client.get(f"/api/threads/{root}", headers=extracted_world.headers)
    assert gone.status_code == 404, gone.text


def test_a_change_set_the_run_proposed_that_is_still_open_keeps_it(
    extracted_world: ApiWorld,
) -> None:
    root = _root(extracted_world)
    change_set = _proposed(extracted_world, _unit_entry(extracted_world, root))

    status, dry = _erasure(extracted_world, {"thread_ids": [root], "dry_run": True})

    assert status == 200, dry
    assert at(dry, "erasable") is False
    [kept] = each(at(dry, "inventory", "kept", "change_sets"))
    assert str(kept).startswith(change_set), kept
    assert _change_set_status(extracted_world, change_set) == 200


def test_a_scrapped_change_set_that_draws_on_another_run_keeps_the_run(
    extracted_world: ApiWorld,
) -> None:
    """Built from another Run's entry too, it is not the erased Runs' own."""
    root = _root(extracted_world)
    change_set = _proposed(
        extracted_world, _unit_entry(extracted_world, root), f"{extracted_world.thread_id}#1"
    )
    _scrapped(extracted_world, change_set)

    status, dry = _erasure(extracted_world, {"thread_ids": [root], "dry_run": True})

    assert status == 200, dry
    assert at(dry, "erasable") is False
    assert each(at(dry, "inventory", "kept", "change_sets")), at(dry, "inventory", "kept")
    assert _change_set_status(extracted_world, change_set) == 200


def test_a_proposal_reopened_after_the_dry_run_refuses_and_stays(extracted_world: ApiWorld) -> None:
    """Scrapped can be reopened (module B's REOPEN): the erasure checks again, and module B's
    own conditional delete refuses a change set no longer scrapped."""
    root = _root(extracted_world)
    change_set = _proposed(extracted_world, _unit_entry(extracted_world, root))
    _scrapped(extracted_world, change_set)
    _dry, confirmed = _confirmed(extracted_world, root)
    _reopened(extracted_world, change_set)

    status, refused = _erasure(extracted_world, confirmed)

    assert status == 409, refused
    assert _change_set_status(extracted_world, change_set) == 200, "the reopened one stays"
    stays = extracted_world.client.get(f"/api/threads/{root}", headers=extracted_world.headers)
    assert stays.status_code == 200, stays.text


def _read_elsewhere(world: ApiWorld, change_set: str, project_id: ProjectId) -> None:
    """Another Run's `read_change_set` call of the change set, stored in a project's log."""
    connection = _resources(world).database_connection

    async def read_elsewhere() -> None:
        await connection.document_collection(ENTRIES_COLLECTION_NAME).insert_one(
            {
                "_id": uuid.uuid4(),
                "thread_id": uuid.uuid4(),
                "project_id": project_id.value,
                "payload": {"kind": "tool_call", "arguments": {"change_set_id": change_set}},
            }
        )

    assert world.client.portal is not None
    world.client.portal.call(read_elsewhere)


def test_another_projects_record_of_the_proposal_keeps_nothing(extracted_world: ApiWorld) -> None:
    """A Run and its proposals are kept only by records of their own project."""
    root = _root(extracted_world)
    change_set = _proposed(extracted_world, _unit_entry(extracted_world, root))
    _scrapped(extracted_world, change_set)
    _read_elsewhere(extracted_world, change_set, ProjectId.generate())

    status, dry = _erasure(extracted_world, {"thread_ids": [root], "dry_run": True})

    assert status == 200, dry
    assert at(dry, "erasable") is True, at(dry, "inventory", "kept")


def test_another_runs_tool_call_that_read_the_proposal_keeps_it(extracted_world: ApiWorld) -> None:
    """Sol r1 S1 (hookup): another Run's `read_change_set` call records the change set in its
    arguments without claiming its review; that reference stays, so it keeps the Runs."""
    root = _root(extracted_world)
    change_set = _proposed(extracted_world, _unit_entry(extracted_world, root))
    _scrapped(extracted_world, change_set)
    _read_elsewhere(extracted_world, change_set, ProjectId.parse(extracted_world.project_id))

    status, dry = _erasure(extracted_world, {"thread_ids": [root], "dry_run": True})

    assert status == 200, dry
    assert at(dry, "erasable") is False
    [named] = each(at(dry, "inventory", "kept", "named_elsewhere"))
    assert str(named).startswith(f"{ENTRIES_COLLECTION_NAME}/"), named


def test_a_resume_refused_after_the_proposals_went_names_them_as_erased(
    extracted_world: ApiWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r1 S2 (hookup): a call stops after module B erased the proposals; before it is
    repeated, a release comes to hold one of the Runs' results. The refusal names the proposals
    as already erased, never "nothing was erased"."""
    root = _root(extracted_world)
    change_set = _proposed(extracted_world, _unit_entry(extracted_world, root))
    _scrapped(extracted_world, change_set)
    _dry, confirmed = _confirmed(extracted_world, root)
    results_of_runs = ResultErasure.results_of_runs
    stopped: list[bool] = []

    async def stops(*_arguments: object) -> int:
        stopped.append(True)
        message = "The server stopped."
        raise RuntimeError(message)

    async def released(
        erasure: ResultErasure, project_id: ProjectId, runs: Sequence[ThreadId]
    ) -> RunResults:
        found = await results_of_runs(erasure, project_id, runs)
        if not stopped:
            return found
        return RunResults(results=found.results, released=(RELEASE,), built_on=())

    with monkeypatch.context() as patched:
        patched.setattr(ResultErasure, "erase", stops)
        status, _stopped = _erasure(extracted_world, confirmed)
        assert status == 500, "the app answers an unexpected stop with a 500"
    assert _change_set_status(extracted_world, change_set) == 404, "module B erased it first"
    monkeypatch.setattr(ResultErasure, "results_of_runs", released)

    status, refused = _erasure(extracted_world, confirmed)

    assert (status, at(refused, "code")) == (409, "illegal_state_transition"), refused
    assert at(refused, "details", "kept", "releases") == [RELEASE]
    assert change_set in each(at(refused, "details", "kept", "already_erased"))
