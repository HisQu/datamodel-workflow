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

PART: Final = "Annotate the entry"
ANNOTATION_MODE: Final = "Annotation mode: annotate the entry"
MODELLING_MODE: Final = "Modelling mode: annotate and model"
PARENTS: Final = {ANNOTATION_MODE, MODELLING_MODE}
"""The library's Workflows that run Annotation mode's part as their own part (Johannes, 2 Nov: "a
'subworkflow' that can then be reused as part of the overall workflow"; the sweep, 3 Nov)."""
SIMILAR_EXAMPLES: Final = "Select similar examples"
"""A part the part runs in turn."""
PROPOSED_UPSTREAM: Final = "Data modelling, proposed upstream"
"""Runs Modelling mode as its part (M6; Johannes, 3 Dec: "Draft PR now")."""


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
    part = everything[PART]
    assert part["library"] == library
    assert part["from_basis"] is False
    assert _parent_names(part) == PARENTS
    assert PART in _parent_names(everything[SIMILAR_EXAMPLES]), "a part of a part"
    assert _parent_names(everything[ANNOTATION_MODE]) == set()
    assert _parent_names(everything[MODELLING_MODE]) == {PROPOSED_UPSTREAM}
    # Filtered to the part, it still names the Workflows that run it, Modelling mode among
    # them, which the filter leaves out.
    filtered = listed(PART)
    assert MODELLING_MODE not in filtered
    assert _parent_names(filtered[PART]) == PARENTS


def _parent_names(entry: dict[str, JsonValue]) -> set[str]:
    parents = entry["part_of"]
    assert isinstance(parents, list)
    return {str(parent["name"]) for parent in parents if isinstance(parent, dict)}
