"""A world for `just sandbox walk` with an assembled vita waiting for its review (F154): the
seeded library's "Extraction: extract instance data (new)" on a project that pins it
(`library_project.py`), run with the fake connector as its end-to-end test runs it
(`test_library_redesign_knowledge_runs.py`) up to `review_vita`, so that a walk sees the
assembled vita in the regest, accepts it, and then sees it on the entry's Documents page.

    python -m tests.e2e.vita_world --sandbox-stage

Ada Fictional administers the project and hosts the Run. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.api.library_extraction import seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL, PREFIX_LINES, _statement
from tests.api.threads_setup import accept_turn, build_api_world
from tests.e2e.acceptance_demo import (
    answer,
    call,
    finish_agent,
    go_live,
    run_when_due,
    step_outputs,
    waiting_step,
)
from tests.e2e.library_project import EXAMPLE, current_connector, pinned_project
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.test_library_redesign_knowledge_runs import (
    EXTRACTION,
    INTENT,
    ORTWIN,
    _examples_ranked,
    _start_on,
    _unit_start,
)
from tests.support import at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

STATEMENTS: Final[list[JsonValue]] = [_statement(ORTWIN, "head", "Ortwin Fabelmann")]
"""What the unit's fake agent states about the entry, as the end-to-end test does."""


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    ranking: list[JsonValue] = [
        {"ref": demo.reference(EXAMPLE.item_id), "score": 0.91, "refers_to": "item"}
    ]
    with current_connector(world) as connector:
        thread = _start_on(
            demo,
            project.library_reference(EXTRACTION),
            "Extract Ortwin's vita",
            demo.corpus_version,
            [demo.entry],
        )
        go_live(demo, thread)
        answer(demo, thread, "intent", comment=INTENT)
        planned = step_outputs(demo, thread, "plan")
        answer(demo, thread, "review_plan", result=planned["plan"], comment="One unit.")
        run_when_due(demo, thread, "run_units")
        extract = _examples_ranked(demo, connector, _unit_start(demo, connector, thread), ranking)
        assert at(extract, "step_key") == "extract"
        accept_turn(connector, extract)
        call(
            demo,
            extract,
            "submit_instance_data",
            {"prefixes": PREFIX_LINES, "statements": STATEMENTS},
        )
        finish_agent(connector, extract, "Submitted the statements.")
        step_outputs(demo, thread, "check_vita")
        assert at(waiting_step(demo, thread), "step_key") == "review_vita"
    demo.post(f"/threads/{thread}/detach", None, status=200)
    pages = {"vita": f"/threads/{thread}", "document": f"/documents/{demo.entry}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
