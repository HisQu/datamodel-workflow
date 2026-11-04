"""A Workflow the DMW library retires leaves the library's next version, and work already
running on it finishes on the versions it pinned (process-governance.md PG-6: "work already
running finishes on its pinned versions and its results stay valid"). The library retires an
item through `seed.json`'s `retired`, which the loader applies at every start after the layers
(`seed_processes`); the project then pins that next version, as a release's start pins it
(ADR-0037 Amendment 3). The Workflow retired here is the seeded library's "Edit an item", whose
person step keeps the Run open across both. The project names in its bindings the Workflows it
runs, as a live project names its library starter's, and not this one: bindings that name a
Workflow the pinned version lacks fail the library's shape "An item has at least one version in
the graph", so such a project's update waits for its curators. MongoDB; fictional data only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import ProjectItemKind, read_item_file
from dmw.seeding import DmwApiClient, seed_processes
from dmw.seeding.process_seed import RetiredItem
from tests.api.library_extraction import current_library, merge_reviewed
from tests.e2e.acceptance_demo import answer, as_object, completed, merge_in_review, person_request
from tests.e2e.library_project import pinned_project
from tests.e2e.test_library_authoring_runs import EDIT
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.library_project import PinnedProject

pytestmark = pytest.mark.mongo_integration


def test_a_run_finishes_on_a_workflow_the_library_retired_while_it_waited(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    library = seeded_library.library_project_id
    project = pinned_project(library_world, library)
    demo = project.demo
    named = _bindings(project)[1].content
    assert isinstance(named, dict)
    runs: list[JsonValue] = [str(item) for item in each(named, "workflows") if item != EDIT]
    _write_bindings(project, "Name the Workflows the project runs", {**named, "workflows": runs})
    edited = project.own("corpus_description")
    started_on = project.library_reference(EDIT)
    assert "Edit an item" in _workflow_names(project), "offered from the pinned library"
    thread = project.start(EDIT, "Edit the corpus description", item=edited)
    person_request(demo, thread, "edit")

    _retire(library_world, library, EDIT)
    latest = demo.api.project_content(library).latest_version
    pinned = _bindings(project)[1].content
    assert isinstance(pinned, dict)
    # Only the pin changes, as in the update a release's start applies (module B's `pin_edit`).
    _write_bindings(
        project, "Pin the library's latest version", {**pinned, "libraries": {library: latest}}
    )

    assert demo.api.item_reference(library, EDIT) is None, "the library's next version lacks it"
    assert "Edit an item" not in _workflow_names(project), "the project offers it no more"
    content: JsonValue = {
        **as_object(at(demo.get(f"/content/items/{edited}"), "definition")),
        "text": "An invented register of clerics, one entry per petition.",
    }
    saved = demo.post(
        f"/projects/{demo.project_id}/content/change-sets",
        {
            "title": "Describe the register's entries",
            "edits": [
                {
                    "operation": "replace",
                    "item_id": project.roles["corpus_description"],
                    "content": content,
                }
            ],
        },
    )
    change_set = str(at(saved, "change_set", "change_set_id"))
    result: JsonValue = {
        "output_kind": "change_set",
        "change_set_id": change_set,
        "head": str(saved["head"]),
    }
    answer(demo, thread, "edit", result=result)
    merge_in_review(demo, thread, change_set, "The description is right.")
    done = completed(demo, thread)

    assert at(done, "workflow") == started_on, "it ran on the version it started on"
    assert at(demo.get(f"/content/change-sets/{change_set}"), "change_set", "state") == "merged"


def _retire(world: ApiWorld, library: str, workflow: str) -> None:
    """The library's loader at start, with the Workflow in its seed's `retired`."""
    api = DmwApiClient(TestClientTransport(world.client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    retired = RetiredItem(kind=ProjectItemKind.WORKFLOW, item_id=workflow)
    seed = replace(current_library(), retired=(retired,))
    seed_processes(
        api,
        seed,
        project_name="Fictional library",
        project_id=library,
        user=user,
        installation=True,
    )


def _bindings(project: PinnedProject) -> tuple[str, ArtifactContent]:
    """The project's bindings artifact: its latest version's reference, and its content."""
    demo = project.demo
    listing = demo.get(f"/projects/{demo.project_id}/content/items")
    (reference,) = (
        str(at(item, "reference"))
        for item in each(listing, "items")
        if at(item, "name") == "Fictional bindings"
    )
    bindings = read_item_file(demo.api.item_file(reference)).content
    assert isinstance(bindings, ArtifactContent)
    return reference, bindings


def _write_bindings(project: PinnedProject, title: str, content: dict[str, JsonValue]) -> None:
    """The project's curator merges its bindings with `content`."""
    reference, bindings = _bindings(project)
    item_id, version = reference.split("@")
    edit: JsonValue = {
        "operation": "replace",
        "item_id": item_id,
        "based_on": version,
        "content": bindings.model_copy(update={"content": content}).model_dump(
            mode="json", by_alias=True
        ),
    }
    merge_reviewed(project.demo.world, title, [edit])


def _workflow_names(project: PinnedProject) -> set[str]:
    demo = project.demo
    listed = demo.get(f"/projects/{demo.project_id}/content/workflows")
    return {str(at(item, "name")) for item in each(listed, "workflows")}
