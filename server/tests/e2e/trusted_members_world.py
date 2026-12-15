"""Members who are trusted (Johannes, 14 Dec 13:18: "the people in the project are trusted ...
curation is a necessary exactra setting for projects that don#T trust their memebers"), for
`just sandbox walk` (scripts/sandbox_runner/walks/trusted-members.json).

    python -m tests.e2e.trusted_members_world --sandbox-stage

Stages, against the started app, with the project defaults the app ships: Ada Curator, the first
administrator, creates "Fictional letters" and "Fictional strict". Bruno Beispiel joins both and
Rita Lesefeld the first, as contributors who curate nothing. Ada imports a fictional register
into "Fictional letters". There Bruno adds a tool, a step that runs it and a Workflow that
exports its result, and merges them alone over the API; he then proposes a
change to his tool, and Ada proposes a fictional ontology module, both left for the walk to
merge. "Fictional strict" asks for a curator on tools (`only_without_other_curator`); Bruno
proposes a tool there too. Pages: `bruno-tool-change`, `ada-model`, `strict-tool`, the
Workflow `run-workflow`, and both projects' rules. Fictional texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.permission_sets import SystemGroup
from dmw.accounts.domain.projects import ProjectRole
from dmw.kernel.json_forms import compact_json_text
from tests.api.project_groups import starter_group_in
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.process.item_checks.support import step, tool_step
from tests.e2e.sandbox_cast import ADA, BRUNO, RITA
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    approved_member,
    first_administrator,
    signed_in,
    staged_over_api,
)
from tests.fictional_ontologies import CORE_TURTLE
from tests.support import at
from tests.threads.process_support import expand_tool, use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding import DmwApiClient

STEP_DESCRIPTION: Final = "Expand the abbreviations of a fictional register."
WORKFLOW_DESCRIPTION: Final = "Expands the abbreviations of one fictional register entry."


def _project(api: DmwApiClient, name: str) -> str:
    created = api.json("POST", "/projects", json_body={"name": name})
    project_id = at(created, "id")
    assert isinstance(project_id, str), created
    return project_id


def _ask_for_a_curator_on_tools(api: DmwApiClient, project_id: str) -> None:
    path = f"/projects/{project_id}/settings"
    rules = at(api.json("GET", path), "rules")
    assert isinstance(rules, dict), rules
    merge_rules = at(rules, "merge_rules")
    assert isinstance(merge_rules, dict), rules
    row: JsonValue = {
        "contributor": "only_without_other_curator",
        "project_administrator": "only_without_other_curator",
    }
    body: JsonValue = {
        "rules": {**rules, "merge_rules": {**merge_rules, "executable": row}},
        "reason": "Fictional: a curator looks at every tool here.",
    }
    api.json("PUT", path, json_body=body)


def _tool_edit(name: str) -> JsonValue:
    content = expand_tool().model_dump(mode="json")
    return {"operation": "create", "content": {**content, "name": name}}


def _merged_alone(bruno: DmwApiClient, project_id: str) -> tuple[str, str]:
    """Bruno's tool, its step and a Workflow, merged by him alone: the tool and the Workflow."""
    proposed = bruno.propose_change_set(
        project_id, "Bruno's fictional abbreviation tool", [_tool_edit("expand_fictional")]
    )
    (tool,) = (item.new for item in proposed.items if item.kind == "tool")
    assert tool is not None
    run_it: JsonValue = {
        "operation": "create",
        "content": step(tool_step(tool=tool, description=STEP_DESCRIPTION)).model_dump(mode="json"),
    }
    with_step = bruno.commit_item_edits(proposed.change_set.change_set_id, proposed.head, [run_it])
    (step_ref,) = (item.new for item in with_step.items if item.kind == "step")
    assert step_ref is not None
    sequence = workflow([use("expand", step_ref)]).model_dump(mode="json")
    exports: JsonValue = {"expanded": {"from_step": "expand", "part": "expanded"}}
    pipeline: JsonValue = {
        "operation": "create",
        "content": {**sequence, "description": WORKFLOW_DESCRIPTION, "exports": exports},
    }
    whole = bruno.commit_item_edits(with_step.change_set.change_set_id, with_step.head, [pipeline])
    bruno.merge(whole.change_set.change_set_id, whole.head, "Bruno's own tool, step and Workflow.")
    (flow,) = (item.new for item in whole.items if item.kind == "workflow")
    assert flow is not None
    return tool, flow


def _tool_change(bruno: DmwApiClient, project_id: str, tool: str) -> str:
    """Bruno's change to his tool's description, open: its change set's ID."""
    item_id, version = tool.split("@")
    current = at(bruno.json("GET", f"/content/items/{tool}"), "definition")
    assert isinstance(current, dict), current
    edit: JsonValue = {
        "operation": "replace",
        "item_id": item_id,
        "based_on": version,
        "content": {**current, "description": "Expands the abbreviations, now with dates."},
    }
    return bruno.propose_change_set(
        project_id, "Bruno improves his tool", [edit]
    ).change_set.change_set_id


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    admin = signed_in(api, ada)
    admin.wait_for_dmw_library()
    letters = _project(admin, "Fictional letters")
    strict = _project(admin, "Fictional strict")
    _ask_for_a_curator_on_tools(admin, strict)
    register = admin.create_corpus(letters, "Fictional register", REGISTER_SEGMENTATION)
    admin.import_json_lines(
        register.corpus_id,
        b"".join(
            f"{compact_json_text(record.model_dump(mode='json'))}\n".encode()
            for record in REGISTER_RECORDS
        ),
    )
    bruno = approved_member(admin, BRUNO, Membership(letters, ProjectRole.CONTRIBUTOR))
    rita = approved_member(admin, RITA, Membership(letters, ProjectRole.CONTRIBUTOR))
    as_bruno = signed_in(api, bruno)
    contributors = starter_group_in(
        admin.json("GET", f"/projects/{strict}/access"), SystemGroup.CONTRIBUTORS
    )
    admin.json(
        "POST", f"/accounts/groups/{contributors}/members", json_body={"user_id": bruno.user_id}
    )
    tool, flow = _merged_alone(as_bruno, letters)
    change = _tool_change(as_bruno, letters, tool)
    model = admin.propose_change_set(
        letters,
        "Ada's fictional model of letters",
        [
            {
                "operation": "create",
                "content": {
                    "kind": "ontology_module",
                    "name": "Fictional letters",
                    "turtle": CORE_TURTLE,
                },
            }
        ],
    ).change_set.change_set_id
    strict_tool = as_bruno.propose_change_set(
        strict, "Bruno's tool in the strict project", [_tool_edit("expand_strictly")]
    ).change_set.change_set_id
    pages = {
        "bruno-tool-change": f"/reviews/{change}",
        "ada-model": f"/reviews/{model}",
        "strict-tool": f"/reviews/{strict_tool}",
        "run-workflow": f"/workflows/{flow}",
        "letters-rules": f"/projects/{letters}/settings/rules",
        "strict-rules": f"/projects/{strict}/settings/rules",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": ada, "bruno": bruno, "rita": rita}, pages)


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
