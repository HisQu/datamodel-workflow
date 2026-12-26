"""A world for `just sandbox walk` with the next steps of a blocked review (#336, #303): Send
back, Check this version and Talk with the agent at a merge block inside a Run, and Talk with
the agent under the statements a refused acceptance lists. On a project that pins the seeded
library (`library_project.py`), with the fake connector and no LLM:

- `run`: the library's "Draft shapes" Run waits in its review step, which offers a talk with
  its agent. The agent proposed a shape that every fictional person names a monastery they live
  in, and a failing case of a person with no name and no monastery: the project's examples and
  the failing case break the project's shapes and the new one, so the change set's merge is
  blocked by new shapes violations;
- `review`: the same proposal as a change set no Run owns, so `/reviews/<id>` shows the review
  page itself, blocked the same way, with no talk to offer;
- `refused-acceptance`: a Run of the project's own "Extract and accept" (its extraction step,
  then the library's "Accept the knowledge data", which offers a talk) waits in its acceptance
  step. The agent recorded its one statement as an interpretive reading, so the checks refuse
  its acceptance, and a walk's click on Merge shows the blocked statement.

    python -m tests.e2e.blocked_review_step_world --sandbox-stage

Ada Fictional administers the project and hosts both Runs, saved once staged. Konrad
Quellenfeld contributes to it and hosts none, so his sidebar lists both as Shared. Fictional
people, texts and terms only.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.accounts import ProjectRole
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.draft_support import draft_text
from tests.api.library_extraction import seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL, PREFIX_LINES, _statement
from tests.api.threads_setup import _new, accept_turn, build_api_world
from tests.e2e.acceptance_demo import (
    answer,
    attach,
    call,
    finish_agent,
    go_live,
    merge,
    proposed_change_set,
    start_run,
    submit_draft,
    waiting_step,
)
from tests.e2e.acceptance_script import check_report
from tests.e2e.library_project import PinnedProject, current_connector, pinned_project
from tests.e2e.sandbox_cast import KONRAD
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    administrator,
    approved_member,
    signed_in,
    staged_in_process,
)
from tests.fictional_ontologies import PREFIXES
from tests.seeding.in_process import TestClientTransport
from tests.support import at
from tests.threads.fictional_threads import ANNOTATION_PROMPT, instance_data_step
from tests.threads.process_support import use, workflow

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

DRAFT_SHAPES: Final = "01a15989-1bda-77a6-93be-234f644fb1e9"
"""The library's "Draft shapes": describe, draft, check, review (with a talk), merge."""
ACCEPT_STEP: Final = "01a1813d-96f0-7556-9642-44e51e280ae0"
"""The library's "Accept the knowledge data" step (`decide_results`, with a talk)."""
PROMPT: Final = "Asks the agent for the fictional entry's instance data."
WORKFLOW: Final = "Extract the entry's instance data, then accept or reject it."
REQUEST: Final = "Every fictional person should name the monastery they live in."
RESIDENCE: Final = (
    PREFIXES
    + "ex:ResidenceShape a sh:NodeShape ; sh:targetClass ex:Person ;\n"
    + "    sh:property [ sh:path ex:livesIn ; sh:minCount 1 ;\n"
    + '        sh:message "A person names the monastery they live in." ] .\n'
)
NAMELESS: Final[JsonValue] = {
    "kind": "few_shot_example",
    "name": "A cleric of Sonstwo, unnamed",
    "input_text": "A cleric of Sonstwo, whose name the entry leaves out.",
    "source": None,
    "output_turtle": PREFIXES + "<http://dmw.example.invalid/id/unnamed> a ex:Person .\n",
    "notes": "A failing case: no name and no monastery.",
    "tags": ["modelling"],
    "expected_violations": None,
}
"""The agent's failing case, which declares no violation it expects."""
INTERPRETIVE: Final = 'entity:ortwin a ex:Person ; ex:name "Ortwin Fabelmann" .'


@dataclass(frozen=True, slots=True)
class BlockedReviewWorld:
    """The staged world: what its walk gets, its project, and what each page shows."""

    seed: Seed
    project: PinnedProject
    run: str
    run_change_set: str
    standalone_change_set: str
    refused_acceptance: str


def proposal() -> list[JsonValue]:
    """The agent's proposal: the residence shape and its failing case."""
    shapes: JsonValue = {
        "kind": "shapes",
        "name": "Persons live in a monastery",
        "turtle": RESIDENCE,
        "inference": "none",
    }
    return [
        {"operation": "create", "content": shapes},
        {"operation": "create", "content": NAMELESS},
    ]


def _waiting_review(project: PinnedProject, connector: WebSocketTestSession) -> str:
    """A "Draft shapes" Run whose agent proposed the blocked change, checked; its review waits."""
    demo = project.demo
    thread = project.start(DRAFT_SHAPES, "Draft residence shapes")
    go_live(demo, thread)
    answer(demo, thread, "describe", comment=REQUEST)
    start = demo.next_start(connector, thread)
    assert at(start, "step_key") == "draft", start
    accept_turn(connector, start)
    proposing: dict[str, JsonValue] = {
        "title": "Persons live in a monastery",
        "description": REQUEST,
        "edits": proposal(),
    }
    proposed = call(demo, start, "propose_change_set", proposing)
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, start, "Proposed the residence shape and a failing case.")
    check_report(demo, thread)
    assert at(waiting_step(demo, thread), "step_key") == "review"
    return thread


def _extract_and_accept(project: PinnedProject) -> str:
    """The project's own Workflow: its extraction step, then the library's acceptance, which
    reads the agent's result directly, so its talk reaches that agent. One change set holds
    the three, so each is reached and the process shapes pass (PS-6)."""
    demo = project.demo
    prompt: JsonValue = {**ANNOTATION_PROMPT.model_dump(mode="json"), "description": PROMPT}
    view = demo.post(
        f"/projects/{demo.project_id}/content/change-sets",
        {"title": "Extract and accept", "edits": [{"operation": "create", "content": prompt}]},
    )
    change_set = str(at(view, "change_set", "change_set_id"))

    def created(content: JsonValue) -> str:
        """`content` committed to the change set; its new version."""
        nonlocal view
        edits: list[JsonValue] = [{"operation": "create", "content": content}]
        commit: JsonValue = {"expected_head": view["head"], "edits": edits}
        view = demo.post(f"/content/change-sets/{change_set}/commits", commit, status=200)
        return _new(view, str(at(content, "kind")))

    step = instance_data_step(_new(view, "prompt"), project.roles["label_list"])
    extract_and_accept = workflow(
        [
            use("extract", created(step.model_dump(mode="json"))),
            use(
                "accept",
                project.library_reference(ACCEPT_STEP),
                {"result": {"from_step": "extract", "part": "result"}},
            ),
        ]
    ).model_copy(update={"name": "Extract and accept", "description": WORKFLOW})
    reference = created(extract_and_accept.model_dump(mode="json"))
    merge(demo, change_set, "The project's own extraction, accepted as the library accepts.")
    return reference


def _waiting_acceptance(project: PinnedProject, connector: WebSocketTestSession) -> str:
    """A Run of "Extract and accept" whose agent stated Ortwin as an interpretive reading; its
    acceptance waits."""
    demo = project.demo
    thread = start_run(demo, _extract_and_accept(project), "Extract Ortwin, read into")
    start = attach(demo, thread, connector)
    assert at(start, "step_key") == "extract", start
    accept_turn(connector, start)
    statement = {**_statement(INTERPRETIVE, "head", "Ortwin Fabelmann"), "claim": "interpretive"}
    submit_draft(demo, connector, start, draft_text([statement], PREFIX_LINES))
    finish_agent(connector, start, "Stated Ortwin as a reading of the entry.")
    assert at(waiting_step(demo, thread), "step_key") == "accept"
    return thread


def stage(client: TestClient) -> BlockedReviewWorld:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    standalone = demo.post(
        f"/projects/{demo.project_id}/content/change-sets",
        {"title": "Persons live in a monastery", "description": REQUEST, "edits": proposal()},
    )
    with current_connector(world) as connector:
        run = _waiting_review(project, connector)
        refused = _waiting_acceptance(project, connector)
    for thread in (run, refused):
        demo.post(f"/threads/{thread}/detach", None, status=200)
    standalone_change_set = str(at(standalone, "change_set", "change_set_id"))
    pages = {
        "run": f"/threads/{run}",
        "review": f"/reviews/{standalone_change_set}",
        "refused-acceptance": f"/threads/{refused}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs and the review
    admin = signed_in(DmwApiClient(TestClientTransport(client)), ada)
    konrad = approved_member(admin, KONRAD, Membership(demo.project_id, ProjectRole.CONTRIBUTOR))
    seed = Seed({"administrator": ada, "contributor": konrad}, pages)
    return BlockedReviewWorld(
        seed, project, run, proposed_change_set(demo, run), standalone_change_set, refused
    )


def _stage(client: TestClient) -> Seed:
    return stage(client).seed


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
