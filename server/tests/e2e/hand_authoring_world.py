"""A project whose contributor makes and changes process items by hand, for `just sandbox walk`
(permission usability audit E3; IM-PROJECTS "People can build what they need without asking").

    python -m tests.e2e.hand_authoring_world --sandbox-stage

Stages, against the started app: Ada Curator as the first administrator, once the DMW library
is installed; her project "Letters of Sonstwo", which pins it as every new project does; Konrad
Quellenfeld as its contributor. Pages: the project's Workflows, its new tool, Workflow, step
and artifact forms, an edit by hand of the DMW library's `convert_text_documents` tool, of one
of its steps, of one of its Workflows and of one of its artifacts in that project, of its agent
step "Extract instance data from the entry", a Workflow using it and one of its skills
(T-3c's editor: limits, a step copied, a skill by hand), and the same
tool's edit by hand prepared in DMW's own project, and edits the walk saves under requests of
their own. The project holds its own Workflow
"Straße lesen", a copy of that library Workflow, so a new Workflow named "STRASSE lesen" is
refused as Content compares names (E3, 25 Nov). Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from urllib.parse import quote, urlencode

from dmw.accounts import ProjectRole
from dmw.kernel.json_forms import compact_json_text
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
from tests.support import at

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding import DmwApiClient

LIBRARY_TOOL: Final = "convert_text_documents"
OWN_WORKFLOW: Final = "Straße lesen"
AGENT_STEP: Final = "Extract instance data from the entry"


def _library_item(api: DmwApiClient, project_id: str, kind: str, name: str | None) -> JsonValue:
    """A DMW library item of `kind` the project pins: the one named `name`, else the first that
    isn't the library's bindings, which only its rebuild writes."""
    found = api.json(
        "GET",
        f"/projects/{project_id}/content/library/search",
        query={"kinds": kind, "limit": "100"},
    )
    items = at(found, "items")
    assert isinstance(items, list), found
    chosen: JsonValue = next(
        item
        for item in items
        if (name is None and "binding" not in text_at(item, "name").lower())
        or at(item, "name") == name
    )
    return chosen


def _workflow_using(api: DmwApiClient, project_id: str, step: JsonValue) -> JsonValue:
    """A DMW library Workflow the project pins with `step` among its steps."""
    found = api.json(
        "GET",
        f"/projects/{project_id}/content/library/search",
        query={"kinds": "workflow", "limit": "100"},
    )
    items = at(found, "items")
    assert isinstance(items, list), found
    step_id = text_at(step, "reference").split("@")[0]
    item: JsonValue
    for item in items:
        read = api.json("GET", f"/content/items/{text_at(item, 'reference')}")
        definition = at(read, "definition")
        steps = at(definition, "steps") if isinstance(definition, dict) else []
        if isinstance(steps, list) and any(
            isinstance(used, dict) and str(used.get("step", "")).startswith(f"{step_id}@")
            for used in steps
        ):
            return item
    detail = f"no library Workflow uses the step {AGENT_STEP}"
    raise AssertionError(detail)


def _edit_by_hand(project_id: str, item: JsonValue, item_kind: str, key: str) -> str:
    """The preparation of an edit by hand of `item` in `project_id` ("Bearbeiten …", F116)."""
    intent: JsonValue = {
        "kind": "edit",
        "projectId": project_id,
        "returnTo": None,
        "itemKind": item_kind,
        "item": text_at(item, "reference"),
        "name": text_at(item, "name"),
        "way": "by_hand",
    }
    query = urlencode({"intent": compact_json_text(intent), "request": key})
    return f"/p/{quote(project_id, safe='@')}/threads/new?{query}"


def _merge_own_workflow(
    administrator: DmwApiClient, contributor: DmwApiClient, project: str, workflow: JsonValue
) -> None:
    """The project's own Workflow `OWN_WORKFLOW`, a copy of the library's `workflow`: Konrad
    proposes it, the administrator approves and merges it."""
    read = administrator.json("GET", f"/content/items/{text_at(workflow, 'reference')}")
    definition = at(read, "definition")
    assert isinstance(definition, dict), read
    # One name in every language: the copy's library translations would name it otherwise.
    own = {**definition, "name": OWN_WORKFLOW, "translations": None}
    proposed = contributor.json(
        "POST",
        f"/projects/{project}/content/change-sets",
        json_body={
            "title": "Add the project's own reading Workflow",
            "edits": [{"operation": "create", "content": own}],
        },
    )
    head = text_at(proposed, "head")
    reviewed = f"/content/change-sets/{text_at(proposed, 'change_set', 'change_set_id')}"
    administrator.json(
        "POST", f"{reviewed}/decisions", json_body={"kind": "approve", "reviewed_head": head}
    )
    administrator.json(
        "POST",
        f"{reviewed}/merge",
        json_body={"reviewed_head": head, "reason": "The project's own fictional Workflow."},
    )


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    administrator = signed_in(api, ada)
    administrator.wait_for_dmw_library()
    project = text_at(
        administrator.json("POST", "/projects", json_body={"name": "Letters of Sonstwo"}), "id"
    )
    konrad = approved_member(administrator, KONRAD, Membership(project, ProjectRole.CONTRIBUTOR))
    projects = administrator.json("GET", "/projects")
    assert isinstance(projects, list), projects
    core = next(text_at(p, "id") for p in projects if at(p, "installation_owned") is True)
    tool = _library_item(administrator, project, "tool", LIBRARY_TOOL)
    step = _library_item(administrator, project, "step", None)
    workflow = _library_item(administrator, project, "workflow", None)
    artifact = _library_item(administrator, project, "artifact", None)
    agent_step = _library_item(administrator, project, "step", AGENT_STEP)
    extraction = _workflow_using(administrator, project, agent_step)
    skill = _library_item(administrator, project, "skill", None)
    _merge_own_workflow(administrator, signed_in(api, konrad), project, workflow)
    address = f"/p/{quote(project, safe='@')}"
    pages = {
        "workflows": f"{address}/workflows",
        "new-tool": f"{address}/workflows/new/tool",
        "new-workflow": f"{address}/workflows/new/workflow",
        "new-step": f"{address}/workflows/new/step",
        "new-artifact": f"{address}/workflows/new/artifact",
        "library-tool-edit": _edit_by_hand(project, tool, "tool", "hand-authoring-tool"),
        "library-step-edit": _edit_by_hand(project, step, "step", "hand-authoring-step"),
        "library-workflow-edit": _edit_by_hand(
            project, workflow, "workflow", "hand-authoring-workflow"
        ),
        "library-artifact-edit": _edit_by_hand(
            project, artifact, "artifact", "hand-authoring-artifact"
        ),
        "library-agent-step-edit": _edit_by_hand(
            project, agent_step, "step", "hand-authoring-agent-step"
        ),
        "library-extraction-edit": _edit_by_hand(
            project, extraction, "workflow", "hand-authoring-extraction"
        ),
        "library-skill-edit": _edit_by_hand(project, skill, "skill", "hand-authoring-skill"),
        "core-tool-edit": _edit_by_hand(core, tool, "tool", "hand-authoring-core"),
        # Edits the walk saves, each under its own request, so one save never answers another's.
        "library-tool-save": _edit_by_hand(project, tool, "tool", "hand-authoring-tool-save"),
        "library-workflow-save-en": _edit_by_hand(
            project, workflow, "workflow", "hand-authoring-workflow-save-en"
        ),
        "library-workflow-save-de": _edit_by_hand(
            project, workflow, "workflow", "hand-authoring-workflow-save-de"
        ),
        "library-artifact-save-narrow": _edit_by_hand(
            project, artifact, "artifact", "hand-authoring-artifact-save-narrow"
        ),
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": ada, "contributor": konrad}, pages)


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
