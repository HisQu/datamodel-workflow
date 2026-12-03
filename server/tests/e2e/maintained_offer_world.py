"""A change that leaves a tool-built guideline out of date, for the walk of "Keep it up to date"
(ADR-0044; part 3 of #250), staged for `just sandbox walk`.

    python -m tests.e2e.maintained_offer_world --sandbox-stage

A second fictional project of the stage's administrator, Ada Fictional, holds the reviewed tool
and the step that builds its guideline (`maintained_support.fictional_world`), and a guideline
once built from its label list and ontology module that the project does not keep up to date.
A proposed change of that module leaves the guideline out of date, so its review offers to keep
it up to date. Fictional content only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.api.resources import ApplicationResources
from dmw.content.public.project import OntologyModuleContent, ReplaceItem
from dmw.kernel.ids import ProjectId
from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import _ok, build_api_world
from tests.content.fictional_definitions import LABELS
from tests.content.process.maintained_support import (
    EXTRA_MODULE,
    artifact,
    fictional_world,
    new_version,
)
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.fictional_ontologies import CORE_TURTLE, PREFIXES

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from dmw.content import ContentModule
    from dmw.kernel.ids import ChangeSetId


async def _changed_module(content: ContentModule, project: ProjectId) -> ChangeSetId:
    """The project's world, its guideline built from the label list and the module and merged,
    then the module's change proposed: the change set its review shows."""
    world = await fictional_world(content, maintained=False, project=project)
    sources = tuple(str(new_version(world.setup, name)) for name in (LABELS.name, "Core"))
    built = artifact("Fictional guideline", "# Built from the first label list")
    rebuilt = await world.propose(
        [ReplaceItem(world.items["guideline"], built.model_copy(update={"derived_from": sources}))]
    )
    await world.merge(rebuilt)
    changed = await world.propose(
        [
            ReplaceItem(
                world.items["module"],
                OntologyModuleContent(
                    kind="ontology_module",
                    name="Core",
                    turtle=CORE_TURTLE + EXTRA_MODULE[len(PREFIXES) :],
                ),
            )
        ]
    )
    return changed.record.change_set_id


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    project = _ok(
        client.post("/api/projects", json={"name": "Fictional guidelines"}, headers=world.headers),
        201,
    )
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    change_set = client.portal.call(
        _changed_module, resources.content, ProjectId.parse(str(project["id"]))
    )
    pages = {"review": f"/reviews/{change_set}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the review
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
