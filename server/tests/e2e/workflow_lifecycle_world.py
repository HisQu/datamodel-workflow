"""Workflows found, kept and retired, for `just sandbox walk` (#251, #192).

    python -m tests.e2e.workflow_lifecycle_world --sandbox-stage

Stages, against the started app: Ada Curator as the first administrator, once the DMW library
is installed, and her project "Letters of Sonstwo". The project holds three copies of one DMW
library Workflow that serves a work area and needs no input to start, so each sits in a folded
category of the Workflow lists: "Briefe lesen", "Briefe lesen, neu" and "Briefe lesen, alt",
the last retired with "Briefe lesen" as its replacement, committed deprecated then retired as
the lifecycle requires. One Run follows "Briefe lesen", then 101 follow "Briefe lesen, neu":
more than a page of the Runs list holds, so the first Run is past the newest 100. "Briefe
lesen" is derived from the library Workflow. Pages: the project's Workflows, its Runs, the
Workflow page of "Briefe lesen", of "Briefe lesen, neu", of the retired one and of the DMW
library Workflow they copy. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.kernel.json_forms import compact_json_text
from dmw.seeding.review_reads import WITHOUT_BLOCKS, nested_value, review_path
from tests.e2e.sandbox_cast import ADA
from tests.e2e.sandbox_seed import Seed, first_administrator, signed_in, staged_over_api, text_at
from tests.support import at

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding import DmwApiClient

OWN: Final = "Briefe lesen"
NEWER: Final = "Briefe lesen, neu"
OLD: Final = "Briefe lesen, alt"
NEWER_RUNS: Final = 101
"""One more than the Runs list's page (`THREAD_LIST_LIMIT`)."""


def _listed(api: DmwApiClient, project: str) -> list[JsonValue]:
    listing = at(api.json("GET", f"/projects/{project}/content/workflows"), "workflows")
    assert isinstance(listing, list), listing
    return listing


def _named(api: DmwApiClient, project: str, name: str) -> str:
    """The reference of the project's Workflow named `name` at the latest model version."""
    return next(text_at(w, "reference") for w in _listed(api, project) if at(w, "name") == name)


def _startable_in_an_area(workflow: JsonValue) -> bool:
    """A library Workflow that serves a work area, starts a Run by itself and needs no input."""
    inputs = at(workflow, "inputs")
    return (
        at(workflow, "theme") is not None
        and at(workflow, "abstract") is False
        and at(workflow, "part_of") in (None, [])
        and isinstance(inputs, list)
        and all(at(given, "required") is False for given in inputs)
    )


def _merged(api: DmwApiClient, project: str, title: str, commits: list[list[JsonValue]]) -> None:
    """One change set of `commits`, each a list of edits, approved and merged by Ada."""
    view = api.json(
        "POST",
        f"/projects/{project}/content/change-sets",
        json_body={"title": title, "edits": commits[0]},
    )
    change_set = text_at(view, "change_set", "change_set_id")
    for edits in commits[1:]:
        view = api.json(
            "POST",
            f"/content/change-sets/{change_set}/commits",
            json_body={"expected_head": text_at(view, "head"), "edits": edits},
        )
    head = text_at(view, "head")
    reviewed = f"/content/change-sets/{change_set}"
    api.json("POST", f"{reviewed}/decisions", json_body={"kind": "approve", "reviewed_head": head})
    # The copies are alike: the curator acknowledges what the review finds, as in the app.
    seen = api.json("GET", review_path(change_set), query=WITHOUT_BLOCKS)
    acknowledgement: JsonValue = {
        "check_run_id": nested_value(seen, "review", "checks", "check_run_id"),
        "conflict_check_id": nested_value(seen, "conflict_check", "conflict_check_id"),
        "note": "Fictional copies of one Workflow, alike on purpose.",
    }
    api.json(
        "POST",
        f"{reviewed}/merge",
        json_body={"reviewed_head": head, "reason": title, "acknowledgement": acknowledgement},
    )


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    administrator = signed_in(api, ada)
    administrator.wait_for_dmw_library()
    project = text_at(
        administrator.json("POST", "/projects", json_body={"name": "Letters of Sonstwo"}), "id"
    )
    library = next(w for w in _listed(administrator, project) if _startable_in_an_area(w))
    definition = at(
        administrator.json("GET", f"/content/items/{text_at(library, 'reference')}"), "definition"
    )
    assert isinstance(definition, dict), definition
    # One name in every language: the copies' library translations would name them otherwise.
    # "Briefe lesen" records the library version it was derived from (P-16), as its page says.
    copies: list[JsonValue] = [
        {
            "operation": "create",
            "content": {
                **definition,
                "name": name,
                "translations": None,
                **({"derived_from": [text_at(library, "reference")]} if name == OWN else {}),
            },
        }
        for name in (OWN, NEWER, OLD)
    ]
    _merged(administrator, project, "The project's own reading Workflows", [copies])
    old = _named(administrator, project, OLD)
    old_item, old_blob = old.split("@")
    old_definition = at(administrator.json("GET", f"/content/items/{old}"), "definition")
    assert isinstance(old_definition, dict), old_definition
    lifecycle = {
        "reason": "Merged into Briefe lesen",
        "replaced_by": _named(administrator, project, OWN).split("@")[0],
    }

    def replaced(state: str, based_on: str | None) -> list[JsonValue]:
        content = {**old_definition, "lifecycle": {**lifecycle, "state": state}}
        return [
            {"operation": "replace", "item_id": old_item, "content": content, "based_on": based_on}
        ]

    # Active reaches retired only through deprecated, one commit each (PG-6).
    _merged(
        administrator,
        project,
        "Retire Briefe lesen, alt",
        [replaced("deprecated", old_blob), replaced("retired", None)],
    )
    own = _named(administrator, project, OWN)
    newer = _named(administrator, project, NEWER)
    versions = administrator.json("GET", f"/projects/{project}/content/versions")
    assert isinstance(versions, list), versions

    def started(workflow: str, title: str, key: str) -> None:
        administrator.json(
            "POST",
            f"/projects/{project}/threads",
            json_body={
                "title": title,
                "workflow": workflow,
                "bindings": {
                    "content_version": text_at(versions[0], "reference"),
                    "context_outputs": [],
                    "corpus_version": None,
                    "selection": [],
                    "subject": None,
                },
                "settings": None,
                "client_request_id": key,
                "input_values": {},
            },
        )

    started(own, "Briefe lesen, erster Durchlauf", "workflow-lifecycle-run")
    for number in range(1, NEWER_RUNS + 1):
        started(newer, f"Neu gelesen, Durchlauf {number:03}", f"workflow-lifecycle-newer-{number}")
    address = f"/p/{quote(project, safe='@')}"
    retired = _named(administrator, project, OLD)
    pages = {
        "workflows": f"{address}/workflows",
        "runs": f"{address}/threads",
        "own": f"{address}/workflows/{quote(own, safe='@')}",
        "newer": f"{address}/workflows/{quote(newer, safe='@')}",
        "retired": f"{address}/workflows/{quote(retired, safe='@')}",
        "basis": f"{address}/workflows/{quote(text_at(library, 'reference'), safe='@')}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
