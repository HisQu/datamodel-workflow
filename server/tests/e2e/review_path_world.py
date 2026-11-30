"""The world of the review-path walk (#241, #238, #240, #242) for `just sandbox walk`: one
modelling Run whose proposed change set adds two classes, each labelled as an existing class is,
so the review's built-in matcher proposes each as a possible duplicate: two open findings that
block a silent merge.

    python -m tests.e2e.review_path_world --sandbox-stage

The Run follows the acceptance script (`tests/e2e/acceptance_script.py`) up to its proposal, which
here adds only the two classes. Fictional people, terms and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.api.library_extraction import connected_connector
from tests.api.threads_setup import accept_turn, build_api_world
from tests.e2e.acceptance_demo import (
    attach,
    call,
    finish_agent,
    proposed_change_set,
    seed_demo,
    start_run,
)
from tests.e2e.acceptance_script import (
    MODELLING_WORKFLOW,
    ONTOLOGY,
    annotate,
    check_report,
    confirm_annotations,
)
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo

TWO_CLASSES: Final = (
    "pet:FoundedMonastery a owl:Class ; rdfs:subClassOf pet:Institution ; "
    'rdfs:label "Monastery"@en .\n'
    "pet:ParishChurchBuilding a owl:Class ; rdfs:subClassOf pet:Institution ; "
    'rdfs:label "Church"@en .\n'
)
"""Two new classes whose labels equal those of the seed's `pet:Monastery` and `pet:Church`."""


def _propose(
    demo: Demo,
    connector: WebSocketTestSession,
    start: dict[str, JsonValue],
    turtle: str,
    title: str,
) -> None:
    """The agent's proposal: `turtle` added to the seed's ontology module."""
    assert at(start, "step_key") == "propose"
    accept_turn(connector, start)
    edits: list[JsonValue] = [
        {
            "operation": "patch_rdf",
            "kind": "ontology_module",
            "item_id": ONTOLOGY,
            "based_on": demo.reference(ONTOLOGY).split("@")[1],
            "add_turtle": turtle,
            "remove_turtle": "",
        }
    ]
    proposed = call(demo, start, "propose_change_set", {"title": title, "edits": edits})
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, start, f"Proposed: {title}.")


def staged_review(
    world: ApiWorld, *, turtle: str = TWO_CLASSES, title: str = "Two fictional classes"
) -> tuple[str, str]:
    """A modelling Run in a seeded project of `world` whose change set, titled `title`, adds
    `turtle` (classes on the seed's `pet:` prefix): the Run and its change set."""
    demo = seed_demo(world)
    with connected_connector(world) as connector:
        thread = start_run(demo, demo.reference(MODELLING_WORKFLOW), f"Model {title.lower()}")
        annotate(demo, connector, attach(demo, thread, connector))
        confirm_annotations(demo, thread)
        _propose(demo, connector, demo.next_start(connector), turtle, title)
        check_report(demo, thread)
    return thread, proposed_change_set(demo, thread)


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    thread, change_set = staged_review(world)
    review = client.get(f"/api/content/change-sets/{change_set}/review", headers=world.headers)
    assert review.status_code == 200, review.text
    assert at(review.json(), "open_findings", "open_candidate_count") == 2, review.text
    pages = {"run": f"/threads/{thread}", "review": f"/reviews/{change_set}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run and its review
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
