"""The acceptance runs' world for `just sandbox walk` (Q-141; the walks in
scripts/sandbox_runner/walks/acceptance/): the seeded v1 workflow as processes, with what the
fake connector did in it, so that the walks do the people's part in the browser.

    python -m tests.e2e.acceptance_world --sandbox-stage

Stages, through every real module and the acceptance script's own steps
(`tests/e2e/acceptance_script.py`), with no LLM:
- `guideline`: "Build the annotation guideline" ran its tool and proposed the guideline, which
  waits in `guideline-review` for a curator;
- `blocked`: a modelling Run whose model change fails the consistency and shapes checks, so
  `blocked-review` cannot be merged;
- `modelling`: a modelling Run whose model change was corrected, so `model-review` is clean;
  in it the process assistant then proposed to mark offices in the annotate step
  (`process-review`);
- `extraction`: an extraction Run whose agent stated the entry's facts as instance data
  (`extraction_script.py`), waiting for a participant's review and then a curator's acceptance.
- `line-bars`: the same fictional entry with contained, crossing and wrapping statement anchors;
- `reading`: the extraction again, one statement of it interpretive, so its acceptance is blocked
  by its checks (R6) and the step names that statement and why (REV-05).
Ada Fictional administers the project and hosts every Run; Konrad Quellenfeld contributes, so a
host can hand a Run to him. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.accounts import ProjectRole
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.library_extraction import connected_connector, prepare
from tests.api.threads_setup import build_api_world
from tests.e2e.acceptance_demo import (
    attach,
    proposed_change_set,
    seed_demo,
    start_run,
    waiting_step,
)
from tests.e2e.acceptance_script import (
    GUIDELINE_WORKFLOW,
    MODELLING_WORKFLOW,
    annotate,
    ask_to_change_the_process,
    check_report,
    confirm_annotations,
    propose_model_change,
    render_guideline,
    revise_model_change,
)
from tests.e2e.extraction_script import EXTRACTED, EXTRACTION_WORKFLOW, extract_instance_data
from tests.e2e.sandbox_cast import KONRAD
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    administrator,
    approved_member,
    signed_in,
    staged_in_process,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from starlette.testclient import WebSocketTestSession

    from tests.e2e.acceptance_demo import Demo


def _modelled(demo: Demo, connector: WebSocketTestSession, title: str) -> tuple[str, str]:
    """A modelling Run through its checks: the Run and its model change."""
    thread = start_run(demo, demo.reference(MODELLING_WORKFLOW), title)
    annotate(demo, connector, attach(demo, thread, connector))
    confirm_annotations(demo, thread)
    propose_model_change(demo, connector, demo.next_start(connector))
    check_report(demo, thread)
    return thread, proposed_change_set(demo, thread)


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    demo = seed_demo(world)
    ada = administrator(world)
    admin = signed_in(DmwApiClient(TestClientTransport(client)), ada)
    konrad = approved_member(admin, KONRAD, Membership(demo.project_id, ProjectRole.CONTRIBUTOR))
    # Accepting an invitation may leave its session in the test client's jar; the stage goes on
    # as the administrator, by her bearer token alone.
    client.cookies.clear()
    with connected_connector(world) as connector:
        guideline = start_run(
            demo, demo.reference(GUIDELINE_WORKFLOW), "Build the annotation guideline"
        )
        render_guideline(connector, attach(demo, guideline, connector))
        blocked, blocked_review = _modelled(demo, connector, "Model Ortwin's entry, first try")
        modelling, model_review = _modelled(demo, connector, "Model Ortwin's entry")
        revise_model_change(demo, model_review)
        ask_to_change_the_process(demo, connector, modelling)
        process_review = proposed_change_set(demo, modelling)
        extraction = start_run(demo, demo.reference(EXTRACTION_WORKFLOW), "Extract Ortwin's entry")
        prepare(connector, attach(demo, extraction, connector))
        extract_instance_data(demo, connector, demo.next_start(connector))
        assert at(waiting_step(demo, extraction), "step_key") == "review_extraction"
        line_bars = start_run(
            demo, demo.reference(EXTRACTION_WORKFLOW), "Review nested statement bars"
        )
        prepare(connector, attach(demo, line_bars, connector))
        extract_instance_data(
            demo,
            connector,
            demo.next_start(connector),
            extracted=(
                EXTRACTED[0],
                (
                    "petition.1",
                    "1. prov. de par. eccl. s. Petri in Sonstwo Nirg. dioc. (4 fl.) vac.",
                    "entity:petri a pet:Benefice ; pet:inDiocese entity:nirg ; "
                    'rdfs:label "Parish of Sonstwo" .',
                ),
                (
                    "petition.1",
                    "Nirg. dioc.",
                    'entity:nirg a pet:Diocese ; rdfs:label "Nirgendwo" ; pet:hasName "Nirg." .',
                ),
                (
                    "petition.1",
                    "dioc. (4 fl.) vac. p.o. Henrici Ungenannt",
                    'entity:henrici a pet:Person ; rdfs:label "Henrici Ungenannt" .',
                ),
            ),
        )
        assert at(waiting_step(demo, line_bars), "step_key") == "review_extraction"
        reading = start_run(
            demo, demo.reference(EXTRACTION_WORKFLOW), "Extract Ortwin's entry, with a reading"
        )
        prepare(connector, attach(demo, reading, connector))
        extract_instance_data(
            demo,
            connector,
            demo.next_start(connector),
            extracted=(
                *EXTRACTED,
                (
                    "petition.1",
                    "dioc. (4 fl.) vac. p.o. Henrici Ungenannt",
                    'entity:henrici a pet:Person ; rdfs:label "Henrici Ungenannt" .',
                ),
            ),
            interpretive=frozenset({3}),
        )
        assert at(waiting_step(demo, reading), "step_key") == "review_extraction"
    for thread in (guideline, blocked, modelling, extraction, line_bars, reading):
        demo.post(f"/threads/{thread}/detach", None, status=200)
    pages = {
        "guideline": f"/threads/{guideline}",
        "guideline-review": f"/reviews/{proposed_change_set(demo, guideline)}",
        "blocked": f"/threads/{blocked}",
        "blocked-review": f"/reviews/{blocked_review}",
        "modelling": f"/threads/{modelling}",
        "model-review": f"/reviews/{model_review}",
        "process-review": f"/reviews/{process_review}",
        "modelling-workflow": f"/workflows/{demo.reference(MODELLING_WORKFLOW)}",
        "extraction": f"/threads/{extraction}",
        "line-bars": f"/threads/{line_bars}",
        "reading": f"/threads/{reading}",
        "document": f"/documents/{demo.entry}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs and reviews
    return Seed({"administrator": ada, "contributor": konrad}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
