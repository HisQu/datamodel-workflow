"""The world of the send-back walk (14 Dec, scripts/sandbox_runner/walks/review-send-back.json)
for `just sandbox walk`: the owner's path through "Improve the ontology" with a scripted agent and
no LLM. The DMW process ontology project, seeded as the rehearsal world seeds it, and two Runs of
its Workflow (describe, propose, check, review, merge), whose agent proposed English and German
scope notes on terms the project's competency questions use, and nothing else:

- `waiting`: the Run waits in its review step, for the walk to send it back with a comment;
- `revised`: a Run sent back with a comment, whose agent then revised its change set: the
  review waits again, for the walk to merge it without a reason.

A walk can't show a revision arriving live: the scripted agent answers only while the world is
staged, and a real one is an LLM. So `revised` is staged one step further.

    python -m tests.e2e.review_send_back_world --sandbox-stage

Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.threads_setup import (
    EMAIL,
    PASSWORD,
    accept_turn,
    build_api_world,
    connected_connector,
)
from tests.e2e.acceptance_demo import (
    Demo,
    answer,
    call,
    finish_agent,
    go_live,
    proposed_change_set,
    renewed_step,
    run_step,
    waiting_step,
)
from tests.e2e.acceptance_script import check_report
from tests.e2e.dmw_process_ontology_rehearsal_world import (
    DEVELOPMENT_SEED,
    IMPROVE_ONTOLOGY_WORKFLOW_ID,
    PROJECT_NAME,
)
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each, facts_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

PROCESS: Final = "https://w3id.org/hisqu/dmw/process#"
SCOPE_NOTE: Final = "http://www.w3.org/2004/02/skos/core#scopeNote"
MODULE: Final = "01a1812f-c444-7725-a8a7-438cab785b4b"
"""The seed's released DMW process ontology module."""
REQUEST: Final = (
    "Add an English and German skos:scopeNote to Workflow, Item, Module and Approval, "
    "saying what each does not cover."
)
NOTES: Final = {
    "Workflow": (
        "A versioned plan of steps, not a Run of it.",
        "Ein versionierter Plan aus Schritten, kein Durchlauf.",
    ),
    "Item": (
        "What a project keeps and versions, not one version of it.",
        "Was ein Projekt führt und versioniert, nicht eine Version davon.",
    ),
    "Module": (
        "A part of an ontology, not a release of it.",
        "Ein Teil einer Ontologie, keine Veröffentlichung davon.",
    ),
    "Approval": (
        "One curator's yes to a change, not its merge.",
        "Die Zustimmung einer Kuratorin, nicht die Übernahme.",
    ),
}
"""Fictional scope notes: what each term does not cover, in English and German."""
REVISED_DE: Final = (
    "Approval",
    "Die Zustimmung einer Kuratorin oder eines Kurators, nicht die Übernahme.",
)
"""The German note the send-back asks to change, as the revision words it."""
SEND_BACK: Final = "Please word the German note on Approval for any curator, not only a woman."


def _notes(notes: dict[str, tuple[str, str]]) -> str:
    return "".join(
        f'<{PROCESS}{term}> <{SCOPE_NOTE}> "{english}"@en , "{german}"@de .\n'
        for term, (english, german) in notes.items()
    )


def _patch(based_on: str, add: str, remove: str = "") -> JsonValue:
    """The module patched from its version `based_on`."""
    return {
        "operation": "patch_rdf",
        "kind": "ontology_module",
        "item_id": MODULE,
        "based_on": based_on.rsplit("@", maxsplit=1)[-1],
        "add_turtle": add,
        "remove_turtle": remove,
    }


def started(demo: Demo, workflow: str, title: str) -> str:
    """A Run of `workflow` in the demo's project, started by its administrator."""
    started = demo.post(
        f"/projects/{demo.project_id}/threads",
        {
            "title": title,
            "workflow": workflow,
            "bindings": {"content_version": demo.latest(), "corpus_version": None, "subject": None},
            "settings": facts_of(demo.world.thread_body)["settings"],
            "client_request_id": f"send-back-{title.split(maxsplit=1)[0].lower()}",
        },
    )
    return str(started["thread_id"])


def to_review(
    demo: Demo,
    connector: WebSocketTestSession,
    thread: str,
    title: str = "Scope notes for four terms",
) -> tuple[str, str]:
    """The Run described, its agent's proposal of the notes, checked and waiting in review; the
    change set and the module's version in it."""
    answer(demo, thread, "describe", comment=REQUEST)
    go_live(demo, thread)
    start = demo.next_start(connector, thread)
    assert at(start, "step_key") == "propose", start
    accept_turn(connector, start)
    edits: list[JsonValue] = [_patch(demo.reference(MODULE), _notes(NOTES))]
    proposed = call(
        demo,
        start,
        "propose_change_set",
        {"title": title, "description": REQUEST, "edits": edits},
    )
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, start, "Proposed scope notes for four terms.")
    check_report(demo, thread)
    assert at(waiting_step(demo, thread), "step_key") == "review"
    (module,) = (item for item in each(proposed, "items") if at(item, "item_id") == MODULE)
    return proposed_change_set(demo, thread), str(at(module, "new_version"))


def _sent_back_and_revised(
    demo: Demo, connector: WebSocketTestSession, thread: str, proposal: tuple[str, str]
) -> None:
    """A curator sends the change back with a comment; its host runs the proposing step again,
    whose agent rewords one German note in the same change set, and the review waits again."""
    change_set, module = proposal
    head = str(demo.api.review(change_set).review.head)
    request = answer(
        demo,
        thread,
        "review",
        review={"decision": "request_changes", "reviewed_head": head},
        comment=SEND_BACK,
    )
    run_step(demo, thread, "propose")  # the host runs the step the send-back made due again
    start = demo.next_start(connector, thread)
    assert at(start, "step_key") == "propose", start
    accept_turn(connector, start)
    term, german = REVISED_DE
    english, old = NOTES[term]
    old_note = _notes({term: (english, old)})
    edits: list[JsonValue] = [_patch(module, _notes({term: (english, german)}), old_note)]
    revised = call(
        demo,
        start,
        "propose_change_set",
        {
            "title": "Scope notes for four terms",
            "change_set_id": change_set,
            "expected_head": head,
            "edits": edits,
        },
    )
    assert revised["outcome"] == "proposed", revised
    finish_agent(connector, start, "Reworded the German note on Approval.")
    step = renewed_step(demo, thread, request)
    assert at(step, "step_key") == "review", step


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(EMAIL, PASSWORD)
    api.wait_for_dmw_library()
    project = seed_processes(
        api, read_process_seed(DEVELOPMENT_SEED), project_name=PROJECT_NAME, user=user
    ).project_id
    demo = Demo(world, api, project, corpus_version="", entry="")
    workflow = demo.reference(IMPROVE_ONTOLOGY_WORKFLOW_ID)
    with connected_connector(world) as connector:
        waiting = started(demo, workflow, "Waiting: scope notes")
        waiting_change, _ = to_review(demo, connector, waiting)
        revised = started(demo, workflow, "Revised: scope notes")
        revised_proposal = to_review(demo, connector, revised)
        _sent_back_and_revised(demo, connector, revised, revised_proposal)
        revised_change = revised_proposal[0]
    pages = {
        "waiting": f"/reviews/{waiting_change}",
        "waiting-run": f"/threads/{waiting}",
        "revised": f"/reviews/{revised_change}",
        "revised-run": f"/threads/{revised}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage, dmw_library=True))
