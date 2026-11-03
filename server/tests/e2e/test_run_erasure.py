"""Spec (F158 part 3, Johannes, 3 Nov: "remove the failed example of 3/1482 from existance and
that that workflow run ever ran"; the shape agreed with the orchestrator): a dry run lists, by
kind and ID, what an extraction Run and its sub-Runs hold and what keeps them, with a digest;
the erasure takes that digest and leaves no record of the Runs, their results or their batches;
another Run stays as it was. A changed list erases nothing.

The Run is the one the Extraction (new) end-to-end test makes: a root Run with one unit Run and
an accepted vita (fictional data only).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from tests.api.library_extraction import extractions
from tests.api.threads_setup import _ok
from tests.e2e.test_library_redesign_knowledge_runs import (
    test_extraction_new_plans_runs_its_unit_and_accepts_the_vita_in_one_decision as extract_a_vita,
)
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

ROOT_TITLE: Final = "Extract Ortwin's vita"
BACKUP: Final = "fictional-backup-before-erasure"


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


def _result_runs(world: ApiWorld) -> set[str]:
    return {str(at(record, "source")).split("#")[0] for record in extractions(world)}


def test_an_extraction_run_is_erased_with_its_unit_runs_results_and_batches(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    other = library_world.thread_id

    status, dry = _erasure(library_world, {"thread_ids": [root], "dry_run": True})
    assert status == 200, dry
    assert at(dry, "erasable") is True, at(dry, "inventory")
    [unit] = [str(run) for run in each(at(dry, "inventory", "sub_runs"))]
    results = each(at(dry, "inventory", "results"))
    assert results, "the accepted vita is listed"
    assert len(each(at(dry, "inventory", "batches"))) == 1, "run_units' batch"
    confirmed: dict[str, JsonValue] = {
        "thread_ids": [root],
        "dry_run": False,
        "confirmed": str(at(dry, "digest")),
        "backup": BACKUP,
    }
    status, erased = _erasure(library_world, confirmed)

    assert status == 200, erased
    assert at(erased, "erased") == {"runs": 2, "results": len(results), "batches": 1}
    for run in (root, unit):
        gone = library_world.client.get(f"/api/threads/{run}", headers=library_world.headers)
        assert gone.status_code == 404, gone.text
    assert not _result_runs(library_world) & {root, unit}, "no result of theirs is left"
    assert _ok(library_world.client.get(f"/api/threads/{other}", headers=library_world.headers))
    status, again = _erasure(library_world, {"thread_ids": [root], "dry_run": True})
    assert status == 200, again
    assert at(again, "inventory", "missing") == [root]


def test_an_erasure_whose_list_changed_erases_nothing(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    status, dry = _erasure(library_world, {"thread_ids": [root], "dry_run": True})
    assert status == 200, dry
    stale: dict[str, JsonValue] = {
        "thread_ids": [root],
        "dry_run": False,
        "confirmed": "sha256-jcs:" + "0" * 64,
        "backup": BACKUP,
    }

    status, refused = _erasure(library_world, stale)

    assert status == 409, refused
    assert _ok(library_world.client.get(f"/api/threads/{root}", headers=library_world.headers))
    assert root in _result_runs(library_world)
