"""The Workflow listing marks what a chooser groups by (F97): the library a Workflow comes
from, and the listed Workflows that run it as a sub-workflow, also when a filter leaves
those out. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from tests.api.library_extraction import bind_library
from tests.api.routes.data.test_instance_data_routes import _ok

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

PREPARE_THE_ENTRY: Final = "Prepare the entry"
ANNOTATION_MODE: Final = "Annotation mode: annotate the entry"
PARENTS: Final = {ANNOTATION_MODE, "Extraction: extract instance data"}
"""The library's Workflows that run "Prepare the entry" as their own part: Annotation mode, which
Modelling mode runs in turn (Johannes, 2 Nov), and Extraction; the annotation-based extraction
that also ran it is retired (spec row E2, v1-workflow-as-processes.md)."""


def test_a_sub_workflow_names_the_workflows_that_run_it(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    world = library_world
    library = seeded_library.library_project_id
    bind_library(world, library)

    def listed(query: str | None = None) -> dict[str, dict[str, JsonValue]]:
        path = f"/api/projects/{world.project_id}/content/workflows"
        body = _ok(
            world.client.get(
                path, headers=world.headers, params={"query": query} if query else None
            )
        )
        workflows = body["workflows"]
        assert isinstance(workflows, list)
        return {str(item["name"]): item for item in workflows if isinstance(item, dict)}

    everything = listed()
    prepare = everything[PREPARE_THE_ENTRY]
    assert prepare["library"] == library
    assert prepare["from_basis"] is False
    assert _parent_names(prepare) == PARENTS
    modelling = "Modelling mode: annotate and model"
    assert _parent_names(everything[ANNOTATION_MODE]) == {modelling}, "a part of a part"
    assert _parent_names(everything[modelling]) == set()
    # Filtered to the part alone, it still names the Workflows that run it.
    filtered = listed("Prepare the entry")
    assert set(filtered) == {PREPARE_THE_ENTRY}
    assert _parent_names(filtered[PREPARE_THE_ENTRY]) == PARENTS


def _parent_names(entry: dict[str, JsonValue]) -> set[str]:
    parents = entry["part_of"]
    assert isinstance(parents, list)
    return {str(parent["name"]) for parent in parents if isinstance(parent, dict)}
