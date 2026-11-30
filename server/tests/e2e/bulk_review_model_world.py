"""The world of the data-model half of the bulk review walk (#100, #180) for `just sandbox
walk`: one modelling Run whose proposed change set adds six classes. Three are labelled as an
existing class is, so the review's matcher proposes each as a possible duplicate: uncertain
changes, which module B leaves out of a bulk decision. The other three are certain.

    python -m tests.e2e.bulk_review_model_world --sandbox-stage

The Run follows the acceptance script up to its proposal, as the review-path world does.
Fictional people, terms and texts only.
"""

from __future__ import annotations

import sys
from collections import Counter
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import build_api_world
from tests.e2e.review_path_world import staged_review
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

SIX_CLASSES: Final = "".join(
    f'pet:{name} a owl:Class ; rdfs:subClassOf pet:{parent} ; rdfs:label "{label}"@en .\n'
    for name, parent, label in (
        ("FoundedMonastery", "Institution", "Monastery"),
        ("ParishChurchBuilding", "Institution", "Church"),
        ("SettledPlace", "Place", "Place"),
        ("Hospice", "Institution", "Wayside hospice"),
        ("Scriptorium", "Institution", "Copying workshop"),
        ("Chapterhouse", "Institution", "Chapter assembly hall"),
    )
)
"""The first three repeat the labels of the seed's `pet:Monastery`, `pet:Church` and
`pet:Place`; the last three are new."""


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    _, change_set = staged_review(world, turtle=SIX_CLASSES, title="Six fictional classes")
    units = client.get(f"/api/content/change-sets/{change_set}/units", headers=world.headers)
    assert units.status_code == 200, units.text
    refusals = Counter(
        at(unit, "bulk_refusal") for unit in units.json()["units"] if at(unit, "kind") == "term"
    )
    assert refusals == {"open_candidate": 3, None: 3}, units.text
    pages = {"review": f"/reviews/{change_set}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the review
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
