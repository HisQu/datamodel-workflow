"""The world of the run-view-polish walk (the image review of 28 Nov) for `just sandbox walk`: the
Run view's states and a review's long class names in one app.

    python -m tests.e2e.run_view_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM:
- `document` and `failed`: the vita and its Run whose step failed once, as `regest_start_world`
  stages them; the walk retries that step, cancels the retry, and starts a new Run from the vita,
  which then lists the failed Run as an earlier one;
- `run` and `review`: a modelling Run in a seeded project whose change set adds two classes, one
  labelled as the seed's `pet:Monastery` is (a possible duplicate) and one with a long name, as
  `review_path_world` stages them.
The stage's administrator, Ada Fictional, hosts every Run. Fictional people, terms and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.kernel.json_forms import compact_json_text
from tests.e2e.regest_start_world import staged_runs
from tests.e2e.review_path_world import staged_review
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

CLASSES: Final = (
    "pet:FoundedMonastery a owl:Class ; rdfs:subClassOf pet:Institution ; "
    'rdfs:label "Monastery"@en .\n'
    "pet:CollegiateChurchOfCanonesses a owl:Class ; rdfs:subClassOf pet:Institution ; "
    'rdfs:label "Collegiate church of the secular canonesses"@en .\n'
)
"""A class labelled as the seed's `pet:Monastery` is, and one whose name is long."""


def _stage(client: TestClient) -> Seed:
    world, document, failed = staged_runs(client)
    run, change_set = staged_review(world, turtle=CLASSES)
    pages = {
        "document": f"/documents/{quote(document, safe='@')}",
        "failed": f"/threads/{failed}",
        "run": f"/threads/{run}",
        "review": f"/reviews/{change_set}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": administrator(world)}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
