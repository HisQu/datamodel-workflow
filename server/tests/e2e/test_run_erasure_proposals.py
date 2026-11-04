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

from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.resources import ApplicationResources
from dmw.content.public.project import CreateItem, OntologyModuleContent
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
from dmw.kernel.refs import ThreadEntryRef
from tests.e2e.test_library_redesign_knowledge_runs import (
    test_extraction_new_plans_runs_its_unit_and_accepts_the_vita_in_one_decision as extract_a_vita,
)
from tests.e2e.test_run_erasure import _confirmed, _erasure, _root
from tests.fictional_ontologies import CORE_TURTLE
from tests.support import admit_any_pins, at, each

if TYPE_CHECKING:
    from tests.api.companion_captures_setup import SeededLibrary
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
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    change_set = _proposed(library_world, _unit_entry(library_world, root))
    _scrapped(library_world, change_set)
    dry, confirmed = _confirmed(library_world, root)
    assert at(dry, "inventory", "kept") == {}
    assert at(dry, "inventory", "proposals") == [change_set]

    status, erased = _erasure(library_world, confirmed)

    assert status == 200, erased
    assert _change_set_status(library_world, change_set) == 404, "the scrapped proposal went"
    gone = library_world.client.get(f"/api/threads/{root}", headers=library_world.headers)
    assert gone.status_code == 404, gone.text


def test_a_change_set_the_run_proposed_that_is_still_open_keeps_it(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    change_set = _proposed(library_world, _unit_entry(library_world, root))

    status, dry = _erasure(library_world, {"thread_ids": [root], "dry_run": True})

    assert status == 200, dry
    assert at(dry, "erasable") is False
    [kept] = each(at(dry, "inventory", "kept", "change_sets"))
    assert str(kept).startswith(change_set), kept
    assert _change_set_status(library_world, change_set) == 200


def test_a_scrapped_change_set_that_draws_on_another_run_keeps_the_run(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """Built from another Run's entry too, it is not the erased Runs' own."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    change_set = _proposed(
        library_world, _unit_entry(library_world, root), f"{library_world.thread_id}#1"
    )
    _scrapped(library_world, change_set)

    status, dry = _erasure(library_world, {"thread_ids": [root], "dry_run": True})

    assert status == 200, dry
    assert at(dry, "erasable") is False
    assert each(at(dry, "inventory", "kept", "change_sets")), at(dry, "inventory", "kept")
    assert _change_set_status(library_world, change_set) == 200


def test_a_proposal_reopened_after_the_dry_run_refuses_and_stays(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """Scrapped can be reopened (module B's REOPEN): the erasure checks again, and module B's
    own conditional delete refuses a change set no longer scrapped."""
    extract_a_vita(library_world, seeded_library)
    root = _root(library_world)
    change_set = _proposed(library_world, _unit_entry(library_world, root))
    _scrapped(library_world, change_set)
    _dry, confirmed = _confirmed(library_world, root)
    _reopened(library_world, change_set)

    status, refused = _erasure(library_world, confirmed)

    assert status == 409, refused
    assert _change_set_status(library_world, change_set) == 200, "the reopened one stays"
    stays = library_world.client.get(f"/api/threads/{root}", headers=library_world.headers)
    assert stays.status_code == 200, stays.text
