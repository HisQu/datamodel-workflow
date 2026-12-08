"""Two changes under review whose newest version no check ran on, for the walk of R-3's block
(reviews.md): the merge is refused until "Check again" runs the checks, then it merges. Staged
for `just sandbox walk`.

    python -m tests.e2e.unchecked_head_world --sandbox-stage

Each change adds a fictional class through the API, which checks it; then one more edit is
committed in process without its checks, as a server stopped between a commit and its checks
leaves it (content.md D-13). One change for each language's walk, since a walk merges its own.
The stage's administrator proposes both. Fictional people, texts and terms only.
"""

from __future__ import annotations

import sys
from functools import partial
from typing import TYPE_CHECKING, Final

from dmw.api.resources import ApplicationResources
from dmw.content.public.project import OntologyModuleContent, ReplaceItem
from dmw.kernel.ids import ChangeSetId, ItemId, UserId
from dmw.kernel.refs import GitObjectId
from tests.api.threads_setup import _ok, build_api_world
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import admit_any_pins, at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from tests.api.threads_setup import ApiWorld

PREFIXES: Final = (
    "@prefix ex: <https://example.invalid/fictional-granges#> .\n"
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
)
GRANGE: Final = 'ex:Grange a owl:Class ; rdfs:label "grange"@en , "Grangie"@de .\n'
BARN: Final = 'ex:TitheBarn a owl:Class ; rdfs:label "tithe barn"@en , "Zehntscheune"@de .\n'


def _proposed(world: ApiWorld, title: str) -> tuple[str, str, str]:
    """A checked change that adds a fictional module: its ID, head and the module's ID."""
    edit: JsonValue = {
        "operation": "create",
        "content": {"kind": "ontology_module", "name": title, "turtle": PREFIXES + GRANGE},
    }
    view = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={"title": title, "edits": [edit]},
            headers=world.headers,
        ),
        201,
    )
    [module] = [str(at(item, "item_id")) for item in each(view, "items")]
    return str(at(view, "change_set", "change_set_id")), str(at(view, "head")), module


async def _unchecked_edit(
    content: ContentModule, change_set: str, head: str, module: str, *, name: str, actor: str
) -> None:
    """One more edit, committed without its checks."""
    await content.project_change_sets.commit_item_edits(
        ChangeSetId.parse(change_set),
        expected_head=GitObjectId.parse(head),
        edits=[
            ReplaceItem(
                item_id=ItemId.parse(module),
                content=OntologyModuleContent(
                    kind="ontology_module",
                    name=name,
                    turtle=PREFIXES + GRANGE + BARN,
                ),
            )
        ],
        actor=UserId.parse(actor),
        run_checks=False,
        admit_pins=admit_any_pins,
    )


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    pages: dict[str, str] = {}
    for language, title in (("en", "Fictional granges"), ("de", "Fiktive Grangien")):
        change_set, head, module = _proposed(world, title)
        edit = partial(_unchecked_edit, name=title, actor=ada.user_id)
        client.portal.call(edit, resources.content, change_set, head, module)
        pages[f"unchecked-{language}"] = f"/reviews/{change_set}"
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
