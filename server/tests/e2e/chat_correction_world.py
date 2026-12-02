"""A world for `just sandbox walk` with a correction asked in a Run's chat (Johannes, 25 Nov
14:16, "why is that not possible for the agent by default"): the seeded library's "Extraction:
extract a unit's instance data" on a project that pins it (`library_project.py`), run with the
fake connector and no LLM, as its end-to-end test runs it, up to the unit review, which offers
Talk with the agent. The agent names Ortwin by his first name only.

- `waiting`: the review waits on that result, for a walk to ask for the correction itself from
  the entry's regest view and the Run's chat;
- `corrected`: the same, then a person asked in the chat for the full name; the reply handed it
  on with `correct_reviewed_result`, the agent that made the result submitted a corrected one
  in the talk, it was checked, and the review asks again with the question and the answer;
- `asked`: the review waits; a person asked a question in the chat and the agent answered in a
  reply, while the review still waits (Bärbel's session, 26 Nov).
- `started`: the same Workflow started and not yet run, no review waiting: its message box shows
  as it always does (Daniel, 28 Nov, #255: only a review collapses it).

    python -m tests.e2e.chat_correction_world --sandbox-stage

Ada Fictional administers the project and hosts both Runs. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.kernel.json_forms import compact_json_text
from tests.api.draft_support import draft_text
from tests.api.library_extraction import seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL, PREFIX_LINES, _statement
from tests.api.threads_setup import accept_turn, build_api_world
from tests.e2e.acceptance_demo import (
    attach,
    call,
    finish_agent,
    renewed_step,
    step_outputs,
    submit_draft,
    waiting_step,
)
from tests.e2e.library_project import EXAMPLE, PinnedProject, current_connector, pinned_project
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.test_library_redesign_knowledge_runs import ORTWIN, UNIT, _examples_ranked
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

FIRST_NAME_ONLY: Final = 'entity:ortwin a ex:Person ; ex:name "Ortwin" .'
"""What the fake agent states first: his first name only, which the person corrects."""
CORRECTION: Final = "Der Name ist unvollständig: Er heißt Ortwin Fabelmann, nicht nur Ortwin."
REPLY: Final = "Ich gebe die Korrektur an den Agenten weiter, der das Ergebnis gemacht hat."
CORRECTED: Final = "Den vollen Namen eingetragen: Ortwin Fabelmann."
QUESTION: Final = "Woran erkennt man, dass Ortwin hier eine Person ist?"
ANSWER: Final = "Der Text nennt ihn als Zeugen; Zeugen sind Personen."
ONTOLOGY_LOOKUP: Final = "01a15806-d722-75c5-a78e-28c4184a6f2b"
"""The shipped library's `ontology-lookup` skill (seed/library/items/skills)."""


def _waiting_review(
    project: PinnedProject, connector: WebSocketTestSession, title: str
) -> tuple[str, int]:
    """A unit Run whose agent named Ortwin by his first name, its check run, its review
    waiting: the Run and the review's request entry."""
    demo = project.demo
    thread = project.start(UNIT, title)
    ranking: list[JsonValue] = [
        {"ref": demo.reference(EXAMPLE.item_id), "score": 0.91, "refers_to": "item"}
    ]
    extract = _examples_ranked(demo, connector, attach(demo, thread, connector), ranking)
    assert at(extract, "step_key") == "extract"
    _submit(project, connector, extract, FIRST_NAME_ONLY, "Submitted the statements.")
    step_outputs(demo, thread, "check")
    review = waiting_step(demo, thread)
    assert at(review, "step_key") == "unit_review"
    return thread, int(str(review["request_entry"]))


def _submit(
    project: PinnedProject,
    connector: WebSocketTestSession,
    start: dict[str, JsonValue],
    turtle: str,
    answer: str,
) -> None:
    accept_turn(connector, start)
    statements: list[JsonValue] = [_statement(turtle, "head", "Ortwin Fabelmann")]
    submit_draft(project.demo, connector, start, draft_text(statements, PREFIX_LINES))
    finish_agent(connector, start, answer)


def _corrected_in_chat(
    project: PinnedProject, connector: WebSocketTestSession, thread: str, review: int
) -> None:
    """The person asks in the chat; the reply hands the correction on; the talk corrects it."""
    demo = project.demo
    message = demo.post(
        f"/threads/{thread}/messages",
        {"text": CORRECTION, "mentions": [], "client_message_id": "correction"},
    )
    reply = demo.next_start(connector, thread)
    accept_turn(connector, reply)
    call(demo, reply, "correct_reviewed_result", {"messages": [int(str(at(message, "number")))]})
    finish_agent(connector, reply, REPLY)
    talk = demo.next_start(connector, thread)
    assert at(talk, "step_key") == "extract", talk
    _submit(project, connector, talk, ORTWIN, CORRECTED)
    renewed = renewed_step(demo, thread, review)
    assert at(renewed, "step_key") == "unit_review"


def _asked_in_chat(project: PinnedProject, connector: WebSocketTestSession, thread: str) -> None:
    """The person asks in the chat while the review waits; the agent answers in a reply, and
    the review still waits (Bärbel's session, 26 Nov: where the answer is)."""
    demo = project.demo
    demo.post(
        f"/threads/{thread}/messages",
        {"text": QUESTION, "mentions": [], "client_message_id": "question"},
    )
    reply = demo.next_start(connector, thread)
    accept_turn(connector, reply)
    finish_agent(connector, reply, ANSWER)


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    with current_connector(world) as connector:
        waiting, _ = _waiting_review(project, connector, "Extract Ortwin, the review waits")
        corrected, review = _waiting_review(project, connector, "Extract Ortwin, corrected")
        _corrected_in_chat(project, connector, corrected, review)
        asked, _ = _waiting_review(project, connector, "Extract Ortwin, asked in the chat")
        _asked_in_chat(project, connector, asked)
        started = project.start(UNIT, "Extract Ortwin, not yet run")
    for thread in (waiting, corrected, asked):
        demo.post(f"/threads/{thread}/detach", None, status=200)
    listing = demo.get(f"/projects/{demo.project_id}/knowledge-data/extractions")
    results = [str(at(summary, "source")) for summary in each(listing, "items")]
    corrected_results = [source for source in results if source.startswith(f"{corrected}#")]
    assert corrected_results, results
    result = max(corrected_results, key=lambda source: int(source.split("#")[1]))
    pages = {
        "waiting": f"/threads/{waiting}",
        "corrected": f"/threads/{corrected}",
        "asked": f"/threads/{asked}",
        "started": f"/threads/{started}",
        "document": f"/documents/{demo.entry}",
        # The corrected result Ada's PC made, and the pinned library's "Ontology lookup" skill,
        # named by its title, not its key (ui-text-fixes, 28 Nov).
        "result": "/data-model/instances/{}/{}".format(*result.split("#")),
        "skill": f"/items/{quote(project.library_reference(ONTOLOGY_LOOKUP), safe='@')}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
