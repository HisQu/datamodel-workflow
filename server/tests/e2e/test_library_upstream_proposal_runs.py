"""The library Workflow "Data modelling, proposed upstream" runs end to end in a project that
pins the library (M6; Johannes, 3 Dec: "Draft PR now"): Modelling mode as its part `model`,
then the proposal, on the fake connector over the real API. All data is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.ids import ItemId
from tests.api.library_extraction import merge_reviewed
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    call,
    completed,
    finish_agent,
    go_live,
    merge_in_review,
    start_run,
    step_outputs,
)
from tests.e2e.library_modelling_steps import model_through_the_review
from tests.e2e.library_project import (
    current_connector,
    pinned_project,
)
from tests.support import at

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo

pytestmark = pytest.mark.mongo_integration

UPSTREAM_PROPOSAL: Final = "01a23b3a-1ac8-747d-82cf-d9d0f97b986f"
"""Data modelling, proposed upstream: Modelling mode as its part `model`, then the proposal."""


def test_data_modelling_proposed_upstream_acts_on_the_review_its_part_exports(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """M6 (Johannes, 3 Dec: "Draft PR now"; the orchestrator's option 1): Modelling mode runs
    unchanged as the part `model`, whose export `reviewed` carries the curator's merge answer to
    `propose_upstream`, which acts on it as that curator. This project pins no upstream module,
    so the step proposes nothing and the Run ends; a refused answer or permission would fail it."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(UPSTREAM_PROPOSAL, "Model Ortwin's entry for upstream")
        drafted = model_through_the_review(demo, connector, thread, tmp_path, prefix="model.")
        done = completed(demo, thread)

    proposed = step_outputs(demo, thread, "propose_upstream")["pull_request"]
    assert str(at(proposed, "value")).startswith("Nothing to propose upstream"), proposed
    view = demo.get(f"/content/change-sets/{drafted.change_set}")
    assert at(view, "change_set", "state") == "merged", "Modelling mode merged it first"
    assert at(done, "workflow") == project.library_reference(UPSTREAM_PROPOSAL)


BY_THE_PROJECTS_METHOD: Final = "01a24dae-377f-72bd-90e1-5e0b698994aa"
"""Data modelling by the project's method, proposed upstream: an abstract Workflow (ADR-0043)
whose step `model` a project binds to its own agent step."""
METHOD, PROMPT, STEP, NESTING = (str(ItemId.generate()) for _ in range(4))
NOTE: Final[dict[str, JsonValue]] = {
    "kind": "artifact",
    "name": "Fictional modelling note",
    "description": "A distinction the fictional task needs.",
    "media_type": "text/markdown",
    "schema": "markdown",
    "derived_from": [],
    "content": "# Office holders\n\nA fictional distinction.\n",
}


def _method_step(demo: Demo) -> dict[str, JsonValue]:
    """The project's agent step: its own method skill and prompt, and an output that may not
    hold a competency question or shape, which are the task's tests."""
    definition: dict[str, JsonValue] = {
        "kind": "agent",
        "name": "Work on the task by the fictional method",
        "description": "Follows the project's method skill.",
        "prompt": demo.reference(PROMPT),
        "placeholders": {
            "document": {
                "source": "selector",
                "selector": {
                    "kind": "subject_text",
                    "version": 1,
                    "scope": "document",
                    "render": "plain",
                },
            }
        },
        "inputs": {},
        "skills": [{"skill": demo.reference(METHOD), "use": "requested"}],
        "tools": {
            "dmw": ["propose_change_set"],
            "item_tools": [],
            "skill_servers": [],
        },
        "output": {
            "kind": "change_set",
            "required": True,
            "allowed_item_kinds": ["artifact", "few_shot_example", "ontology_module"],
        },
        "session": {"mode": "thread"},
        "context_compaction": {"method": "none", "version": 1, "parameters": {}},
        "requirements": [{"capability": "tools", "equals": True}],
        "limits": None,
    }
    return {"kind": "step", "definition": definition}


def test_the_projects_method_runs_the_step_the_project_binds(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """M6, J-XD3 (Johannes, 3 Dec: "groups = normal Runs of a process schema"): a project binds
    the library's abstract step `model` to its own agent step, which pins its own method skill,
    in a Workflow that nests the library's; the Run reaches that skill, and the change set it
    proposes is checked, reviewed, merged and handed to `propose_upstream`, which proposes
    nothing in a project that pins no upstream module."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    skill: JsonValue = {
        "kind": "skill",
        "name": "fictional-method",
        "description": "Work on a fictional data modelling task.",
        "files": [],
        "body": "# Fictional method\n\nState the distinction first.\n",
    }
    prompt: JsonValue = {
        "kind": "prompt",
        "name": "Fictional task",
        "description": "Work on the entry by the project's method.",
        "text": "Work on {document}.",
    }
    merge_reviewed(
        library_world,
        "The project's method",
        [
            {"operation": "create", "item_id": METHOD, "content": skill},
            {"operation": "create", "item_id": PROMPT, "content": prompt},
        ],
    )
    merge_reviewed(
        library_world,
        "The project's step",
        [{"operation": "create", "item_id": STEP, "content": _method_step(demo)}],
    )
    nesting: JsonValue = {
        "kind": "workflow",
        "name": "Fictional modelling by our method",
        "description": "Runs the library's task Workflow with the project's own step.",
        "structure": {"kind": "sequence"},
        "steps": [
            {
                "key": "task",
                "role": "main",
                "workflow": project.library_reference(BY_THE_PROJECTS_METHOD),
                "definitions": {"model": {"definition": demo.reference(STEP)}},
            }
        ],
        "exports": {"pull_request": {"from_step": "task", "part": "pull_request"}},
        "derived_from": None,
    }
    merge_reviewed(
        library_world,
        "The project's Workflow",
        [{"operation": "create", "item_id": NESTING, "content": nesting}],
    )

    with current_connector(library_world) as connector:
        thread = start_run(demo, demo.reference(NESTING), "A fictional task by our method")
        go_live(demo, thread)
        start = demo.next_start(connector, thread)
        assert at(start, "step_key") == "task.model"
        accept_turn(connector, start)
        folders = library_world.client.get(
            "/api/mcp/skills", headers={"Authorization": f"Bearer {demo.token(start)}"}
        )
        assert folders.status_code == 200, folders.text
        (method,) = folders.json()["skills"]
        assert method["skill"] == demo.reference(METHOD), "the project's own skill, as pinned"
        assert "State the distinction first." in method["files"]["SKILL.md"]
        proposed = call(
            demo,
            start,
            "propose_change_set",
            {"title": "A fictional note", "edits": [{"operation": "create", "content": NOTE}]},
        )
        finish_agent(connector, start, "Proposed the note.")
        change_set = str(proposed["change_set_id"])
        merge_in_review(demo, thread, change_set, "The note is right.", "task.review")
        completed(demo, thread)

    pull_request = step_outputs(demo, thread, "task.propose_upstream")["pull_request"]
    assert str(at(pull_request, "value")).startswith("Nothing to propose upstream"), pull_request
    view = demo.get(f"/content/change-sets/{change_set}")
    assert at(view, "change_set", "state") == "merged"


RUNS: Final = {
    UPSTREAM_PROPOSAL: test_data_modelling_proposed_upstream_acts_on_the_review_its_part_exports,
    BY_THE_PROJECTS_METHOD: test_the_projects_method_runs_the_step_the_project_binds,
}
"""The library Workflow the test here runs, with the test that runs it."""
