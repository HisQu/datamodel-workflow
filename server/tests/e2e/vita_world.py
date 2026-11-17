"""A world for `just sandbox walk` with an assembled vita waiting for its review (F154): the
seeded library's "Extraction: extract instance data (new)" on a project that pins it
(`library_project.py`), run with the fake connector as its end-to-end test runs it
(`test_library_redesign_knowledge_runs.py`) up to `review_vita`, so that a walk sees the
assembled vita in the regest, accepts it, and then sees it on the entry's Documents page. Beside
it, a result of the project's own extraction is accepted, so the release step has a data-model
change and an accepted result to show, as `just sandbox walk` found it lacking (16 Nov).

    python -m tests.e2e.vita_world --sandbox-stage

Ada Fictional administers the project and hosts the Run; Bruno Beispiel administers it too and
may release, Konrad Quellenfeld contributes and may write but not release, Clara Muster reads it.
Konrad also hosts a saved release Run started while Konrad administered the project
(`held-release`): its first step waits for its host, who may no longer answer it, so a walk sees
the host's remedy there and Bruno's "Fork and run it yourself". Fictional people and texts only.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.accounts import ProjectRole
from dmw.accounts.domain.permission_sets import STARTER_GROUP_OF_ROLE
from dmw.kernel.json_forms import compact_json_text
from tests.api.library_extraction import seed_library
from tests.api.project_groups import starter_group_in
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
from tests.e2e.library_project import EXAMPLE, PinnedProject, current_connector, pinned_project
from tests.e2e.sandbox_seed import (
    BRUNO,
    CLARA,
    KONRAD,
    Account,
    Membership,
    Seed,
    administrator,
    approved_member,
    signed_in,
    staged_in_process,
    text_at,
)
from tests.e2e.test_library_knowledge_runs import RELEASE, _accepted, _own_extraction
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


@dataclass(frozen=True, slots=True)
class VitaWorld:
    """The staged world: what its walks get, its project, and the result accepted beside the
    vita (`<thread>#<entry>`), which a release can hold."""

    seed: Seed
    project: PinnedProject
    accepted: str
    held_release: str
    """The saved release Run Konrad hosts and may no longer answer."""


def stage(client: TestClient) -> VitaWorld:
    """The project pins the seeded library, every Workflow of it named, "Release the knowledge
    data" among them; its own extraction's result is accepted through the library's acceptance;
    then the vita's Run waits for its review."""
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    with current_connector(world) as connector:
        accepted = _own_extraction(world, connector, project)
    _accepted(project, accepted)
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
    project_id = world.project_id
    bruno = approved_member(
        demo.api, BRUNO, Membership(project_id, ProjectRole.PROJECT_ADMINISTRATOR)
    )
    konrad = approved_member(demo.api, KONRAD, Membership(project_id, ProjectRole.CONTRIBUTOR))
    clara = approved_member(demo.api, CLARA, Membership(project_id, ProjectRole.READER))
    pages = {
        "vita": f"/threads/{thread}",
        "document": f"/documents/{demo.entry}",
        # "New data release…" is at the top of the Data model page.
        "data-model": "/data-model",
    }
    held_release = _held_release(project, konrad)
    pages["held-release"] = f"/threads/{held_release}"
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run
    people = {"administrator": ada, "releaser": bruno, "contributor": konrad, "reader": clara}
    return VitaWorld(Seed(people, pages), project, accepted, held_release)


def _held_release(project: PinnedProject, konrad: Account) -> str:
    """A release Run Konrad starts while in the project's Administrators, who may release, then
    leaves: saved, hosted by Konrad, its first step waiting for an answer its host may not give."""
    demo = project.demo
    admin = demo.api
    access = admin.json("GET", f"/projects/{demo.project_id}/access")
    administrators = starter_group_in(
        access, STARTER_GROUP_OF_ROLE[ProjectRole.PROJECT_ADMINISTRATOR]
    )
    members = f"/accounts/groups/{administrators}/members"
    admin.json("POST", members, json_body={"user_id": konrad.user_id})
    bindings: JsonValue = {
        "content_version": demo.latest(),
        "corpus_version": None,
        "subject": None,
    }
    started = signed_in(admin, konrad).json(
        "POST",
        f"/projects/{demo.project_id}/threads",
        json_body={
            "title": "Release the knowledge data",
            "workflow": project.library_reference(RELEASE),
            "bindings": bindings,
            "settings": None,
            "client_request_id": "held-release",
        },
    )
    admin.json("DELETE", f"{members}/{konrad.user_id}")
    return text_at(started, "thread_id")


def _stage(client: TestClient) -> Seed:
    return stage(client).seed


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
