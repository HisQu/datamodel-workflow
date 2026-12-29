"""A project whose step has a newer version than the one its Workflow runs, for `just sandbox
walk` (his 19 Dec 12:20 word: "runs also started on the items we want to take over").

    python -m tests.e2e.take_over_world --sandbox-stage

Stages, against the started app: Ada Curator as the first administrator, once the DMW library
is installed; her project "Letters of Sonstwo", which pins it as every new project does; Konrad
Quellenfeld as its contributor. Ada merges the project's person step "Check our draft", a
Workflow that runs it, then the step's next version, so the Workflow still runs the older one.
Pages: the step's page at its newest version (`step`), which offers "Take over new versions",
and the Workflow's page (`workflow`), which offers taking over the step's new version it uses;
and the DMW library's Workflow whose agent step is fed the most tools and skills (`improve`).
Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.accounts import ProjectRole
from tests.e2e.sandbox_cast import ADA, KONRAD
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    approved_member,
    first_administrator,
    signed_in,
    staged_over_api,
    text_at,
)
from tests.support import each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding import DmwApiClient

STEP: Final = "019a0000-0000-7000-8000-000000000311"
WORKFLOW: Final = "019a0000-0000-7000-8000-000000000312"


def _step(name: str, german: str) -> JsonValue:
    return {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": name,
            "description": "A participant checks a fictional draft.",
            "translations": {
                "de": {"name": german, "description": "Eine Person prüft einen fiktiven Entwurf."}
            },
            "instructions": "Check the draft and comment on it.",
            "inputs": {"draft": {"accepts": ["text"], "required": True}},
            "response": {"kind": "text"},
        },
    }


def _workflow(step: str) -> JsonValue:
    return {
        "kind": "workflow",
        "name": "Check a fictional draft",
        "description": "A participant checks a fictional draft.",
        "structure": {"kind": "sequence"},
        "steps": [
            {
                "key": "check",
                "step": step,
                "role": "main",
                "start": "automatic",
                "input_bindings": {},
            },
        ],
        "exports": {},
        "derived_from": None,
        "declared_inputs": [
            {
                "name": "draft",
                "label": "Draft",
                "description": "The fictional draft to check.",
                "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
                "required": True,
                "default": None,
                "destination": "check.draft",
            }
        ],
    }


def _merged(administrator: DmwApiClient, project: str, title: str, edit: JsonValue) -> None:
    proposed = administrator.json(
        "POST",
        f"/projects/{project}/content/change-sets",
        json_body={"title": title, "edits": [edit]},
    )
    head = text_at(proposed, "head")
    reviewed = f"/content/change-sets/{text_at(proposed, 'change_set', 'change_set_id')}"
    administrator.json(
        "POST", f"{reviewed}/decisions", json_body={"kind": "approve", "reviewed_head": head}
    )
    administrator.json(
        "POST", f"{reviewed}/merge", json_body={"reviewed_head": head, "reason": title}
    )


def _reference(administrator: DmwApiClient, project: str, item: str) -> str:
    found = administrator.item_reference(project, item)
    assert found is not None, item
    return found


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    administrator = signed_in(api, ada)
    administrator.wait_for_dmw_library()
    project = text_at(
        administrator.json("POST", "/projects", json_body={"name": "Letters of Sonstwo"}), "id"
    )
    konrad = approved_member(administrator, KONRAD, Membership(project, ProjectRole.CONTRIBUTOR))
    first: JsonValue = {
        "operation": "create",
        "item_id": STEP,
        "content": _step("Check our draft", "Unseren Entwurf prüfen"),
    }
    _merged(administrator, project, "A check of our drafts", first)
    older = _reference(administrator, project, STEP)
    workflow: JsonValue = {"operation": "create", "item_id": WORKFLOW, "content": _workflow(older)}
    _merged(administrator, project, "A Workflow that runs the check", workflow)
    clearer: JsonValue = {
        "operation": "replace",
        "item_id": STEP,
        "content": _step("Check the draft closely", "Den Entwurf genau prüfen"),
    }
    _merged(administrator, project, "A closer check", clearer)
    address = f"/p/{quote(project, safe='@')}"
    pages = {
        name: f"{address}/items/{quote(_reference(administrator, project, item), safe='@')}"
        for name, item in (("step", STEP), ("workflow", WORKFLOW))
    }
    listed = administrator.json("GET", f"/projects/{project}/content/workflows")
    improve = next(
        text_at(entry, "reference")
        for entry in each(listed, "workflows")
        if text_at(entry, "name") == "Improve this process"
    )
    pages["improve"] = f"{address}/workflows/{quote(improve, safe='@')}"
    return Seed({"administrator": ada, "contributor": konrad}, pages)


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
