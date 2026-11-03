"""Spec (F158 part 3, Johannes, 3 Nov: "remove the failed example of 3/1482 from existance and
that that workflow run ever ran"; the shape agreed with the orchestrator, and its state machine,
3 Nov 17:59): a dry run lists, by kind and ID, what an extraction Run and its sub-Runs hold and
what keeps them, with a digest; the erasure takes that digest and leaves no record of the Runs,
their results or their batches; another Run stays as it was. A changed list erases nothing. A
refusal after the Runs are closed erases nothing and names the Runs it closed. An erasure
stopped part way is finished by the same call, once.

The Run is the one the Extraction (new) end-to-end test makes: a root Run with one unit Run and
an accepted vita (fictional data only). The seams a person or a crash would hit inside one call
are patched at their owners' classes.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.data import RunResults
from dmw.data.knowledge.services.result_erasure import ResultErasure
from dmw.threads.run_erasure.operation import ErasureState
from dmw.threads.run_erasure.persistence.records import ErasureRecords
from dmw.threads.run_removal.service import RunRemoval
from dmw.threads.services.thread_actions.thread_control import Hosting
from tests.api.library_extraction import extractions
from tests.api.threads_setup import _ok
from tests.e2e.test_library_redesign_knowledge_runs import (
    test_extraction_new_plans_runs_its_unit_and_accepts_the_vita_in_one_decision as extract_a_vita,
)
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.kernel.ids import BatchId, ProjectId, ThreadId, UserId
    from dmw.threads.run_erasure.operation import ErasureOperation
    from dmw.threads.services.turns.runner_parts import LoadedThread
    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

ROOT_TITLE: Final = "Extract Ortwin's vita"
BACKUP: Final = "fictional-backup-before-erasure"
RELEASE: Final = "fictional-dataset/1"


def _root(world: ApiWorld) -> str:
    listed: JsonValue = world.client.get(
        f"/api/projects/{world.project_id}/threads", headers=world.headers
    ).json()
    [root] = [at(run, "thread_id") for run in each(listed) if at(run, "title") == ROOT_TITLE]
    return str(root)


def _erasure(world: ApiWorld, body: dict[str, JsonValue]) -> tuple[int, JsonValue]:
    response = world.client.post(
        f"/api/projects/{world.project_id}/threads/erasures", headers=world.headers, json=body
    )
    return response.status_code, response.json()


def _confirmed(world: ApiWorld, root: str) -> tuple[JsonValue, dict[str, JsonValue]]:
    """The dry run, and the erase call that confirms it."""
    status, dry = _erasure(world, {"thread_ids": [root], "dry_run": True})
    assert status == 200, dry
    assert at(dry, "erasable") is True, at(dry, "inventory")
    body: dict[str, JsonValue] = {
        "thread_ids": [root],
        "dry_run": False,
        "confirmed": str(at(dry, "digest")),
        "backup": BACKUP,
    }
    return dry, body


def _result_runs(world: ApiWorld) -> set[str]:
    return {str(at(record, "source")).split("#")[0] for record in extractions(world)}


def _runs_of(dry: JsonValue, root: str) -> set[str]:
    """The root and the Runs its batches started: the unit Run records the results."""
    return {root, *(str(run) for run in each(at(dry, "inventory", "sub_runs")))}


def _state(world: ApiWorld, run: str) -> str:
    found = world.client.get(f"/api/threads/{run}", headers=world.headers)
    assert found.status_code == 200, found.text
    return str(at(found.json(), "facts", "state"))


def test_an_extraction_run_is_erased_with_its_unit_runs_results_and_batches(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    other = library_world.thread_id
    dry, confirmed = _confirmed(library_world, root)
    [unit] = [str(run) for run in each(at(dry, "inventory", "sub_runs"))]
    results = each(at(dry, "inventory", "results"))
    assert results, "the accepted vita is listed"
    assert len(each(at(dry, "inventory", "batches"))) == 1, "run_units' batch"

    status, erased = _erasure(library_world, confirmed)

    assert status == 200, erased
    assert at(erased, "erased") == {"runs": 2, "results": len(results), "batches": 1}
    for run in (root, unit):
        gone = library_world.client.get(f"/api/threads/{run}", headers=library_world.headers)
        assert gone.status_code == 404, gone.text
    assert not _result_runs(library_world) & {root, unit}, "no result of theirs is left"
    assert _ok(library_world.client.get(f"/api/threads/{other}", headers=library_world.headers))
    status, again = _erasure(library_world, confirmed)
    assert (status, at(again, "erased")) == (200, at(erased, "erased")), "done is done, once"


def test_an_erasure_whose_list_changed_since_the_dry_run_erases_nothing(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    dry, confirmed = _confirmed(library_world, root)
    said = library_world.client.post(
        f"/api/threads/{root}/messages",
        json={"text": "One more word on this Run.", "client_message_id": "after-the-dry-run"},
        headers=library_world.headers,
    )
    assert said.status_code in {200, 201}, said.text

    status, refused = _erasure(library_world, confirmed)

    assert (status, at(refused, "code")) == (409, "content_version_conflict"), refused
    assert _ok(library_world.client.get(f"/api/threads/{root}", headers=library_world.headers))
    assert _runs_of(dry, root) & _result_runs(library_world), "nothing was erased"


def test_a_memory_quoting_the_run_keeps_it(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """The attack list's memory case: a memory someone kept from the Run's entries is theirs,
    so the Run is named as kept and the erasure refuses, erasing nothing."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    said = library_world.client.post(
        f"/api/threads/{root}/messages",
        json={"text": "Ortwin's vita names Bremen.", "client_message_id": "worth-keeping"},
        headers=library_world.headers,
    )
    assert said.status_code in {200, 201}, said.text
    entry = f"{root}#{at(said.json(), 'number')}"
    kept = library_world.client.post(
        f"/api/projects/{library_world.project_id}/memories",
        json={"title": "Bremen", "sources": [{"entry": entry, "quote": "Bremen"}]},
        headers=library_world.headers,
    )
    assert kept.status_code == 201, kept.text

    status, dry = _erasure(library_world, {"thread_ids": [root], "dry_run": True})

    assert status == 200, dry
    assert at(dry, "erasable") is False
    assert each(at(dry, "inventory", "kept", "memories")), at(dry, "inventory", "kept")
    status, refused = _erasure(
        library_world,
        {
            "thread_ids": [root],
            "dry_run": False,
            "confirmed": str(at(dry, "digest")),
            "backup": BACKUP,
        },
    )
    assert (status, at(refused, "code")) == (409, "illegal_state_transition"), refused
    assert _ok(library_world.client.get(f"/api/threads/{root}", headers=library_world.headers))
    assert _runs_of(dry, root) & _result_runs(library_world), "nothing was erased"


def test_an_erasure_in_another_project_never_touches_this_projects_runs(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """The attack list's other-project case: another project the same person administers
    does not hold the Run, so it lists it as missing and erases nothing, with that project's
    digest or with this one's."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    dry, confirmed = _confirmed(library_world, root)
    created = library_world.client.post(
        "/api/projects", json={"name": "Fictional other project"}, headers=library_world.headers
    )
    assert created.status_code == 201, created.text
    other = f"/api/projects/{at(created.json(), 'id')}/threads/erasures"

    listed = library_world.client.post(
        other, json={"thread_ids": [root], "dry_run": True}, headers=library_world.headers
    )
    assert listed.status_code == 200, listed.text
    assert at(listed.json(), "inventory", "missing") == [root]
    assert at(listed.json(), "erasable") is False
    for digest in (str(at(listed.json(), "digest")), str(confirmed["confirmed"])):
        refused = library_world.client.post(
            other, json={**confirmed, "confirmed": digest}, headers=library_world.headers
        )
        assert refused.status_code == 409, refused.text
    assert _ok(library_world.client.get(f"/api/threads/{root}", headers=library_world.headers))
    assert _runs_of(dry, root) & _result_runs(library_world), "nothing was erased"


def test_a_refusal_after_the_runs_are_closed_erases_nothing_and_names_them(
    library_world: ApiWorld, seeded_library: SeededLibrary, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A release that holds a result, frozen after the list was confirmed (Sol r1 S5): the
    check after the fence refuses; the Runs it closed stay closed, nothing is erased, and the
    same call refuses again."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    dry, confirmed = _confirmed(library_world, root)
    [unit] = [str(run) for run in each(at(dry, "inventory", "sub_runs"))]
    frozen: list[str] = []
    start, results_of_runs = ErasureRecords.start, ResultErasure.results_of_runs

    async def stored(records: ErasureRecords, operation: ErasureOperation) -> ErasureOperation:
        stored_operation = await start(records, operation)
        frozen.append(operation.digest)
        return stored_operation

    async def released(
        erasure: ResultErasure, project_id: ProjectId, runs: Sequence[ThreadId]
    ) -> RunResults:
        found = await results_of_runs(erasure, project_id, runs)
        if not frozen:
            return found
        return RunResults(results=found.results, released=(RELEASE,), built_on=())

    monkeypatch.setattr(ErasureRecords, "start", stored)
    monkeypatch.setattr(ResultErasure, "results_of_runs", released)

    status, refused = _erasure(library_world, confirmed)

    assert (status, at(refused, "code")) == (409, "illegal_state_transition"), refused
    assert at(refused, "details", "kept", "releases") == [RELEASE]
    assert set(each(at(refused, "details", "closed"))) == {root, unit}
    for run in (root, unit):
        assert _state(library_world, run) == "closed", "it stays closed for the operator"
    assert {root, unit} & _result_runs(library_world), "nothing was erased"
    status, again = _erasure(library_world, confirmed)
    assert (status, at(again, "details", "kept")) == (409, at(refused, "details", "kept"))


def test_an_entry_newer_than_the_confirmed_list_refuses_at_the_fence(
    library_world: ApiWorld, seeded_library: SeededLibrary, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r2 S7: the fence closes each Run on exactly the last entry the list holds. Here
    the root has one more entry than its confirmed boundary, as when a host writes between the
    confirmation and the fence: it refuses, the unit Run it closed is named, nothing goes."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    dry, confirmed = _confirmed(library_world, root)
    [unit] = [str(run) for run in each(at(dry, "inventory", "sub_runs"))]
    start = ErasureRecords.start

    async def written_since(
        records: ErasureRecords, operation: ErasureOperation
    ) -> ErasureOperation:
        earlier = {
            run: number - 1 if str(run) == root else number
            for run, number in operation.boundary.items()
        }
        return await start(records, replace(operation, boundary=earlier))

    monkeypatch.setattr(ErasureRecords, "start", written_since)

    status, refused = _erasure(library_world, confirmed)

    assert (status, at(refused, "code")) == (409, "illegal_state_transition"), refused
    assert at(refused, "details", "kept", "written since the list") == [root]
    assert each(at(refused, "details", "closed")) == [unit]
    assert _state(library_world, root) != "closed"
    assert {root, unit} & _result_runs(library_world), "nothing was erased"


def test_a_resumed_erasure_checks_again_before_any_result_goes(
    library_world: ApiWorld, seeded_library: SeededLibrary, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r2 S8: a call stops right after the fence; before it is resumed, a release comes to
    hold one of the Runs' results. The resumed call reads everything again first and refuses,
    so no result goes. (A message to the root would start a turn and keep it as running.)"""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    dry, confirmed = _confirmed(library_world, root)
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
        status, _stopped = _erasure(library_world, confirmed)
        assert status == 500, "the app answers an unexpected stop with a 500"
    monkeypatch.setattr(ResultErasure, "results_of_runs", released)

    status, refused = _erasure(library_world, confirmed)

    assert (status, at(refused, "code")) == (409, "illegal_state_transition"), refused
    assert at(refused, "details", "kept", "releases") == [RELEASE]
    assert _runs_of(dry, root) & _result_runs(library_world), "no result went"


def test_a_close_cut_short_admits_only_its_own_entry_on_resume(
    library_world: ApiWorld, seeded_library: SeededLibrary, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r3 S10: a call stops after its close, before it recorded the fence. On resume the
    unit Run holds one entry more than its own close, as when its host wrote and closed it
    again meanwhile: the resume refuses instead of taking that entry as fenced."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    dry, confirmed = _confirmed(library_world, root)
    [unit] = [str(run) for run in each(at(dry, "inventory", "sub_runs"))]
    find = ErasureRecords.find

    async def stops(*_arguments: object) -> ErasureOperation:
        message = "The server stopped."
        raise RuntimeError(message)

    with monkeypatch.context() as patched:
        patched.setattr(ErasureRecords, "fenced", stops)
        status, _stopped = _erasure(library_world, confirmed)
        assert status == 500, "the app answers an unexpected stop with a 500"

    async def written_since(records: ErasureRecords, digest: str) -> ErasureOperation | None:
        found = await find(records, digest)
        if found is None:
            return None
        earlier = {run: n - 1 if str(run) == unit else n for run, n in found.boundary.items()}
        return replace(found, boundary=earlier)

    monkeypatch.setattr(ErasureRecords, "find", written_since)

    status, refused = _erasure(library_world, confirmed)

    assert (status, at(refused, "code")) == (409, "illegal_state_transition"), refused
    assert at(refused, "details", "kept", "written since the list") == [unit]
    assert {root, unit} & _result_runs(library_world), "nothing was erased"


def test_a_run_that_moved_on_after_the_fence_is_kept_at_its_removal(
    library_world: ApiWorld, seeded_library: SeededLibrary, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r3 S11: the removal's own check, before any close and again under the Run's lock,
    holds each Run to its fence. Here the root is no longer as fenced when its turn comes,
    as when its host reopened it and wrote while the unit Run was being removed: the root
    stays and is named; the unit Run before it went."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    dry, confirmed = _confirmed(library_world, root)
    [unit] = [str(run) for run in each(at(dry, "inventory", "sub_runs"))]
    move = ErasureRecords.move

    async def moved_on(
        records: ErasureRecords,
        operation: ErasureOperation,
        to: ErasureState,
        *,
        kept: dict[str, tuple[str, ...]] | None = None,
    ) -> ErasureOperation:
        moved = await move(records, operation, to, kept=kept)
        if to is not ErasureState.REMOVING_RUNS:
            return moved
        shifted = {run: n - 1 if str(run) == root else n for run, n in moved.fenced.items()}
        return replace(moved, fenced=shifted)

    monkeypatch.setattr(ErasureRecords, "move", moved_on)

    status, kept = _erasure(library_world, confirmed)

    assert (status, at(kept, "code")) == (409, "illegal_state_transition"), kept
    assert at(kept, "details", "kept", "moved on since the fence") == [root]
    assert _ok(library_world.client.get(f"/api/threads/{root}", headers=library_world.headers))
    gone = library_world.client.get(f"/api/threads/{unit}", headers=library_world.headers)
    assert gone.status_code == 404, gone.text


def test_the_fence_is_the_close_entry_not_what_the_close_reloads(
    library_world: ApiWorld, seeded_library: SeededLibrary, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r4 S12: `Hosting.close` reloads the Run after it shut its sessions, by when a host
    may have written to it again. The fence is the confirmed boundary plus the close entry,
    never that reload's number; here the reload reports three entries more than the Run
    holds, and the erasure goes on as fenced. Entries a host really wrote would then fail
    the checks (test_a_run_that_moved_on_after_the_fence_is_kept_at_its_removal)."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    _dry, confirmed = _confirmed(library_world, root)
    close = Hosting.close

    async def reloaded_later(
        hosting: Hosting,
        thread_id: ThreadId,
        actor: UserId,
        *,
        actor_administers_project: bool,
        expected_last_entry: int | None = None,
    ) -> LoadedThread:
        loaded = await close(
            hosting,
            thread_id,
            actor,
            actor_administers_project=actor_administers_project,
            expected_last_entry=expected_last_entry,
        )
        later = replace(loaded.view, last_number=loaded.view.last_number + 3)
        return replace(loaded, view=later)

    monkeypatch.setattr(Hosting, "close", reloaded_later)

    status, erased = _erasure(library_world, confirmed)

    assert status == 200, erased
    gone = library_world.client.get(f"/api/threads/{root}", headers=library_world.headers)
    assert gone.status_code == 404, gone.text


def test_an_erasure_stopped_part_way_is_finished_by_the_same_call(
    library_world: ApiWorld, seeded_library: SeededLibrary, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r1 S1: the Runs and their results are gone when the call stops; the same digest
    finishes from the stored operation, though the inventory no longer matches it."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    dry, confirmed = _confirmed(library_world, root)
    remove_batches = ErasureRecords.remove_batches

    async def stops(_records: ErasureRecords, _batches: Sequence[BatchId]) -> None:
        message = "The server stopped."
        raise RuntimeError(message)

    monkeypatch.setattr(ErasureRecords, "remove_batches", stops)
    status, _stopped = _erasure(library_world, confirmed)
    assert status == 500, "the app answers an unexpected stop with a 500"
    gone = library_world.client.get(f"/api/threads/{root}", headers=library_world.headers)
    assert gone.status_code == 404, "the Runs went before the stop"
    monkeypatch.setattr(ErasureRecords, "remove_batches", remove_batches)

    status, erased = _erasure(library_world, confirmed)

    assert status == 200, erased
    assert at(erased, "erased", "batches") == len(each(at(dry, "inventory", "batches")))


def test_a_run_the_removal_keeps_is_never_counted_as_removed(
    library_world: ApiWorld, seeded_library: SeededLibrary, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r1 S6: only `None` from the one removal of Runs means removed; `{}` (a close that
    met an entry written since) keeps the Run, and the erasure stops before its batches."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    dry, confirmed = _confirmed(library_world, root)

    async def kept(*_arguments: object, **_keywords: object) -> dict[str, list[str]]:
        return {}

    monkeypatch.setattr(RunRemoval, "remove_unless_kept", kept)

    status, stopped = _erasure(library_world, confirmed)

    assert (status, at(stopped, "code")) == (409, "illegal_state_transition"), stopped
    assert _ok(library_world.client.get(f"/api/threads/{root}", headers=library_world.headers))
    status, listed = _erasure(library_world, {"thread_ids": [root], "dry_run": True})
    assert status == 200, listed
    assert at(listed, "inventory", "batches") == at(dry, "inventory", "batches"), "batches stay"
