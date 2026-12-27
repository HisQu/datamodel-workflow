"""A project's reference vocabularies and whose checks fail, for the walk of the Data model page
(C-B12, C-B31; checks.md TA-1; scripts/sandbox_runner/walks/reference-vocabularies.json).

    python -m tests.e2e.reference_vocabularies_world --sandbox-stage

A fictional project that pins the DMW library binds one fictional taxonomy. Three merged changes
make the versions the walk opens: a process question whose expected answer is wrong; then a
question of the data model with a wrong one too; then a second vocabulary whose artifact holds no
Turtle, which no data model check can run beside (TA-2). A curator acknowledges each failing
check, as a merge allows for questions (reviews.md R-3). Fictional people and terms only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from dmw.seeding.review_reads import WITHOUT_BLOCKS, review_path
from tests.api.library_extraction import seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL
from tests.api.threads_setup import build_api_world
from tests.e2e.library_project import VOCABULARY, pinned_project
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.e2e.acceptance_demo import Demo

THESAURUS: Final = "019a0000-0000-7000-8000-000000000331"


def _wrong_question(graph: str, question: str) -> JsonValue:
    """A question that asks for what no graph states and expects to find it."""
    content: JsonValue = {
        "kind": "competency_question",
        "question": question,
        "sparql": "ASK { <http://example.invalid/nobody> ?property ?value }",
        "example_answer": None,
        "expected_result": {"kind": "boolean", "value": True},
        "tags": ["fictional"],
        "graph": graph,
    }
    return {"operation": "create", "content": content}


def _artifact(name: str, media_type: str, schema: str, content: JsonValue) -> JsonValue:
    return {
        "kind": "artifact",
        "name": name,
        "description": f"{name} of the invented register.",
        "derived_from": [],
        "media_type": media_type,
        "schema": schema,
        "content": content,
    }


def _merged(demo: Demo, title: str, edits: list[JsonValue]) -> str:
    """The change merged with its failing checks acknowledged; the page of the version it makes."""
    proposed = demo.api.propose_change_set(demo.project_id, title, edits)
    change_set = proposed.change_set.change_set_id
    head = demo.api.review(change_set).review.head
    seen = demo.api.json("GET", review_path(change_set), query=WITHOUT_BLOCKS)
    acknowledgement: JsonValue = {
        "check_run_id": str(at(seen, "review", "checks", "check_run_id")),
        "conflict_check_id": str(at(seen, "conflict_check", "conflict_check_id")),
        "note": "The fictional walk needs this check to fail.",
    }
    demo.api.merge(change_set, head, f"{title}.", acknowledgement=acknowledgement)
    return f"/p/{demo.project_id}/data-model/{demo.latest().split('@')[1]}"


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    process = _merged(
        demo,
        "Ask the process for a step nobody wrote",
        [_wrong_question("process", "Does the fictional process hold a step nobody wrote?")],
    )
    both = _merged(
        demo,
        "Ask the data model for a person nobody named",
        [_wrong_question("model", "Does the fictional register name nobody?")],
    )
    names = {"Fictional taxonomy": VOCABULARY.item_id, "Fictional thesaurus": THESAURUS}
    listed: JsonValue = {
        "vocabularies": [{"name": name, "artifact": item} for name, item in names.items()]
    }
    thesaurus = _artifact(
        "Fictional thesaurus", "text/markdown", "markdown", "# Fictional thesaurus\n\nTo come.\n"
    )
    unreadable = _merged(
        demo,
        "Bind a thesaurus that holds no Turtle yet",
        [
            {"operation": "create", "item_id": THESAURUS, "content": thesaurus},
            {
                "operation": "replace",
                "item_id": project.roles["reference_vocabularies"],
                "based_on": project.own("reference_vocabularies").split("@")[1],
                "content": _artifact(
                    "Reference vocabularies",
                    "application/json",
                    "dmw-reference-vocabularies/1",
                    listed,
                ),
            },
        ],
    )
    pages = {"process-fails": process, "both-fail": both, "unreadable": unreadable}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the places
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
