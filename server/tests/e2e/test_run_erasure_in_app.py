"""Spec (Johannes, 3 Nov 23:45: "for now this is not a requirement, i jsut want that working for
me for the workshop and the demos"; F158 part 3's owner, 23:56): a project's administrator
removes a Run in the app. The Run's viewer actions say whether they may (Remove, by the route's
own guard); the dry run counts what would go by kind (`summary`); the erasure needs no backup,
and its record says none was named; every Run it removed leaves the project's live lists.

The Run is the one the Extraction (new) end-to-end test makes: a root Run with one unit Run
and an accepted vita (fictional data only). The erasure's tests beside this file are F158's.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.threads.live.project_feed import ProjectFeed
from dmw.threads.run_erasure.operation import ErasureState
from dmw.threads.run_erasure.persistence.records import ErasureRecords
from tests.api.threads_setup import _ok
from tests.e2e.test_library_redesign_knowledge_runs import (
    test_extraction_new_plans_runs_its_unit_and_accepts_the_vita_in_one_decision as extract_a_vita,
)
from tests.e2e.test_run_erasure import _erasure, _root
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ProjectId, ThreadId
    from dmw.threads.live.hub import LiveConnection
    from dmw.threads.run_erasure.operation import ErasureOperation
    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def test_an_administrator_removes_a_run_in_the_app_without_a_backup(
    library_world: ApiWorld, seeded_library: SeededLibrary, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = library_world
    extract_a_vita(world, seeded_library)
    root = _root(world)
    overview = _ok(world.client.get(f"/api/threads/{root}", headers=world.headers))
    [remove] = [
        action for action in each(overview, "viewer", "actions") if at(action, "action") == "remove"
    ]
    assert at(remove, "allowed") is True
    records: list[ErasureRecords] = []
    start = ErasureRecords.start

    async def recorded(self: ErasureRecords, operation: ErasureOperation) -> ErasureOperation:
        records.append(self)
        return await start(self, operation)

    unlisted: list[str] = []
    changed = ProjectFeed.thread_changed

    async def seen(
        self: ProjectFeed,
        connections: Sequence[LiveConnection],
        thread_id: ThreadId,
        project_id: ProjectId,
    ) -> None:
        if await self._reads.listing(thread_id) is None:
            unlisted.append(str(thread_id))
        await changed(self, connections, thread_id, project_id)

    monkeypatch.setattr(ErasureRecords, "start", recorded)
    monkeypatch.setattr(ProjectFeed, "thread_changed", seen)
    status, dry = _erasure(world, {"thread_ids": [root], "dry_run": True})
    assert status == 200, dry
    [unit] = [str(run) for run in each(at(dry, "inventory", "sub_runs"))]
    results = len(each(at(dry, "inventory", "results")))
    assert results, "the accepted vita is listed"
    assert at(dry, "summary") == {
        "runs": 2,
        "batches": 1,
        "results": results,
        "proposals": 0,
        "kept": {},
    }

    status, erased = _erasure(
        world, {"thread_ids": [root], "dry_run": False, "confirmed": str(at(dry, "digest"))}
    )

    assert status == 200, erased
    assert at(erased, "erased") == {"runs": 2, "results": results, "batches": 1}
    [stored] = records
    assert world.client.portal is not None
    operation = world.client.portal.call(stored.find, str(at(dry, "digest")))
    assert operation is not None
    assert (operation.state, operation.backup) == (ErasureState.DONE, None)
    assert sorted(unlisted) == sorted([root, unit]), "each removed Run leaves the lists once"
