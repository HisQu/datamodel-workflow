"""A world for `just sandbox walk` with a project's work board of data model issues (J-XD1 A,
J-XD4 A): the seeded library's unit extraction on a project that pins it, its review waiting on
a result (`chat_correction_world`), and on the project's main a board of `dmw-modelling-issue/1`
items with one open issue and a fictional import record to resolve it with.

- `result`: the recorded result, whose statements offer "Add data model issue";
- `board`: the board's Item page, its open issue in the Open column.

Konrad Quellenfeld, a contributor, adds an issue from a statement; Ada Fictional, who curates
the project, resolves the open issue with the import record and merges it. The import record's
item ID and text are fixed, so its version (`IMPORT_RECORD`) is the same in every run and a walk
can type it. Fictional people and texts only.

    python -m tests.e2e.issue_board_world --sandbox-stage
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.accounts import ProjectRole
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.library_extraction import merge_reviewed, seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL
from tests.api.threads_setup import build_api_world
from tests.e2e.chat_correction_world import _waiting_review
from tests.e2e.library_project import current_connector, pinned_project
from tests.e2e.sandbox_seed import (
    KONRAD,
    Membership,
    Seed,
    administrator,
    approved_member,
    signed_in,
    staged_in_process,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

BOARD_ID: Final = "01a24e00-0000-7000-8000-00000000b0a1"
OPEN_ISSUE_ID: Final = "01a24e00-0000-7000-8000-00000000155e"
IMPORT_RECORD_ID: Final = "01a24e00-0000-7000-8000-0000000017ec"
IMPORT_RECORD: Final = f"{IMPORT_RECORD_ID}@236690a561e9461992ad713b6301f870b57b8247"
"""The import record's version: its file's blob, fixed by its ID and text."""
IMPORT_RECORD_TEXT: Final = (
    "# Fictional import\n\nThe fictional register's data model, imported again.\n"
)


def _artifact(name: str, description: str, schema: str, content: JsonValue) -> JsonValue:
    markdown = schema == "markdown"
    return {
        "kind": "artifact",
        "name": name,
        "description": description,
        "media_type": "text/markdown" if markdown else "application/json",
        "schema": schema,
        "derived_from": [],
        "content": content,
    }


EDITS: Final[list[JsonValue]] = [
    {
        "operation": "create",
        "item_id": BOARD_ID,
        "content": _artifact(
            "Data model issues",
            "The fictional register's data model issues, open until resolved with evidence.",
            "dmw-work-board/1",
            {
                "item_schema": "dmw-modelling-issue/1",
                "columns": [
                    {"status": "open", "name": "Open"},
                    {"status": "resolved", "name": "Resolved"},
                ],
            },
        ),
    },
    {
        "operation": "create",
        "item_id": OPEN_ISSUE_ID,
        "content": _artifact(
            "Witnesses without a role",
            "A witness is stated as a person, not as a witness of the act.",
            "dmw-modelling-issue/1",
            {
                "problem": "The data model has no role for a witness of an act.",
                "occurrences": [],
                "cqs": [],
            },
        ),
    },
    {
        "operation": "create",
        "item_id": IMPORT_RECORD_ID,
        "content": _artifact(
            "Fictional import", "A fictional import record.", "markdown", IMPORT_RECORD_TEXT
        ),
    },
]


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    admin = signed_in(DmwApiClient(TestClientTransport(client)), ada)
    konrad = approved_member(admin, KONRAD, Membership(demo.project_id, ProjectRole.CONTRIBUTOR))
    client.cookies.clear()
    merge_reviewed(world, "Data model issues board", EDITS)
    with current_connector(world) as connector:
        waiting, _ = _waiting_review(project, connector, "Extract Ortwin, the review waits")
    demo.post(f"/threads/{waiting}/detach", None, status=200)
    listing = demo.get(f"/projects/{demo.project_id}/knowledge-data/extractions")
    results = [str(at(summary, "source")) for summary in each(listing, "items")]
    result = max(
        (source for source in results if source.startswith(f"{waiting}#")),
        key=lambda source: int(source.split("#")[1].split("/")[0]),
    )
    pages = {
        "result": "/data-model/instances/{}/{}".format(*result.split("#")),
        "board": f"/items/{quote(demo.reference(BOARD_ID), safe='@')}",
    }
    assert demo.reference(IMPORT_RECORD_ID) == IMPORT_RECORD, demo.reference(IMPORT_RECORD_ID)
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": ada, "contributor": konrad}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
