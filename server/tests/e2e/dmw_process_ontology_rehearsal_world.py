"""Sandbox world for the DMW process ontology real-LLM self-improvement rehearsal.

    python -m tests.e2e.dmw_process_ontology_rehearsal_world --sandbox-stage

Stages against the started app (`staged-over-api:`):
1. Ada Curator as the first administrator (sole member of the project, so she may merge
   her own `data_model` change under `only_when_alone`), once the DMW library is installed;
2. The project "DMW process ontology", seeded by `seed/dmw-process-ontology` exactly as
   `just seed-dmw-process-ontology` seeds it on a server;
3. One project change set adding a 5-step Workflow "Improve the ontology" that reuses the
   DMW library's exact `Describe the request`, `Run the checks`, `Review the change` and
   `Merge the change` steps, plus a project prompt and agent step whose `allowed_item_kinds`
   is `["ontology_module"]` (because no shipped library Workflow lets an agent edit an
   `ontology_module` in a project without a corpus).

Writes `rehearsal_seed.json` beside `accounts.json` and `pages.json` in `SANDBOX_SEED_OUT`
so the walk's `after` module knows the exact seeded project, Workflow, step and prompt.
Fictional people only.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.kernel.json_forms import compact_json_text, readable_json_bytes
from dmw.seeding import read_process_seed, seed_processes
from tests.e2e.sandbox_seed import (
    ADA,
    SEED_OUT_VARIABLE,
    Seed,
    first_administrator,
    signed_in,
    staged_over_api,
    text_at,
)
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding import DmwApiClient

PROJECT_NAME: Final = "DMW process ontology"
DEVELOPMENT_SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "dmw-process-ontology"
DESCRIBE_STEP_ID: Final = "01a15806-d722-75c5-a78e-28b12a22ea7a"
CHECK_STEP_ID: Final = "01a15806-d722-75c5-a78e-28b99d10f224"
REVIEW_STEP_ID: Final = "01a17d13-e087-7305-8655-076154dd7a86"
MERGE_STEP_ID: Final = "01a17d13-e087-7305-8655-0762932aae76"

PROMPT_TEXT: Final = """\
You improve the project's ontology module as requested by the curator.

## Request

{request}

## How to work

1. Call `list_ontology_modules` to find the project's own ontology module (not the library's \
read-only core) and its exact item ID and version (`based_on`).
2. Call `read_term_cards` on the requested terms with `annotation_properties: \
["http://www.w3.org/2004/02/skos/core#scopeNote"]` (use the full IRI, not a CURIE) to inspect \
their labels, definitions, parents and any existing `skos:scopeNote`.
3. Skip every term that already has a `skos:scopeNote`. For each remaining term, inspect its \
nearest neighbours (`read_ontology_slice` or `find_term_usage`) so each scope note states in \
one or two sentences what the term does not cover or how it differs from its nearest neighbour.
4. Write paired `skos:scopeNote` literals in English (`@en`) and German (`@de`). Never include \
internal design-record codes (such as ADR-0001, FR-12, X-05, F72 or V6) in published text.
5. Propose the additions as one change set with `propose_change_set` using \
`operation: "patch_rdf"`, `kind: "ontology_module"`, the module's `item_id` and `based_on` from \
step 1, and full-IRI N-Triples in `add_turtle` (leave `remove_turtle` empty).
6. Call `run_checks` on your proposed change set and confirm that OWL 2 RL consistency, the \
ontology development and quality shapes, and all competency questions pass. If a check reports \
an error caused by your edit, fix it in a follow-up commit to the same change set.
7. Answer briefly listing which terms you checked, which you skipped because they already had \
scope notes, and the exact English and German scope notes you proposed.
"""

AGENT_TOOLS: Final = [
    "list_ontology_modules",
    "search_ontology_terms",
    "read_term_cards",
    "read_ontology_slice",
    "find_term_usage",
    "read_competency_questions",
    "propose_change_set",
    "read_change_set",
    "run_checks",
]


def _library_step_ref(api: DmwApiClient, project_id: str, step_id: str) -> str:
    found = api.json(
        "GET",
        f"/projects/{project_id}/content/library/search",
        query={"kinds": "step", "limit": "200"},
    )
    for item in each(found, "items"):
        ref = text_at(item, "reference")
        if ref.split("@")[0] == step_id:
            return ref
    message = f"Library step {step_id} not found in project {project_id}"
    raise AssertionError(message)


def _new_ref(view: JsonValue, kind: str) -> str:
    for item in each(view, "items"):
        if at(item, "kind") == kind and at(item, "new") is not None:
            return text_at(item, "new")
    message = f"No new {kind} item found in change set"
    raise AssertionError(message)


def _add_ontology_workflow(api: DmwApiClient, project_id: str) -> tuple[str, str, str]:
    """Propose and merge a project-owned 5-step Workflow reusing the library's describe, check,
    review and merge steps plus one project prompt and agent step allowing `ontology_module`."""
    describe_ref = _library_step_ref(api, project_id, DESCRIBE_STEP_ID)
    check_ref = _library_step_ref(api, project_id, CHECK_STEP_ID)
    review_ref = _library_step_ref(api, project_id, REVIEW_STEP_ID)
    merge_ref = _library_step_ref(api, project_id, MERGE_STEP_ID)

    prompt_content: JsonValue = {
        "kind": "prompt",
        "name": "Improve the ontology module",
        "description": "Asks the agent to inspect ontology terms and propose a checked RDF patch.",
        "text": PROMPT_TEXT,
    }
    proposed = api.json(
        "POST",
        f"/projects/{project_id}/content/change-sets",
        json_body={
            "title": "Add Improve the ontology workflow",
            "description": "Project Workflow for agent-assisted edits to the ontology modules.",
            "edits": [{"operation": "create", "content": prompt_content}],
        },
    )
    cs_id = text_at(proposed, "change_set", "change_set_id")
    prompt_ref = _new_ref(proposed, "prompt")

    step_content: JsonValue = {
        "kind": "step",
        "definition": {
            "kind": "agent",
            "name": "Propose the ontology change",
            "description": "Reads ontology terms via MCP and proposes a checked ontology patch.",
            "prompt": prompt_ref,
            "inputs": {"request": {"accepts": ["text"], "required": True}},
            "placeholders": {"request": {"source": "input", "input": "request"}},
            "skills": [],
            "tools": {"dmw": list(AGENT_TOOLS), "item_tools": [], "skill_servers": []},
            "output": {
                "kind": "change_set",
                "required": True,
                "allowed_item_kinds": ["ontology_module"],
            },
            "session": {"mode": "thread"},
            "context_compaction": {"method": "none", "version": 1, "parameters": {}},
            "requirements": [
                {"capability": "text", "equals": True},
                {"capability": "reasoning", "equals": True},
                {"capability": "tools", "equals": True},
                {"capability": "context_tokens", "at_least": 64000},
            ],
            "limits": {"maximum_tool_rounds": 25, "maximum_tool_runs": 0, "timeout_seconds": 1200},
        },
    }
    with_step = api.json(
        "POST",
        f"/content/change-sets/{cs_id}/commits",
        json_body={
            "expected_head": text_at(proposed, "head"),
            "edits": [{"operation": "create", "content": step_content}],
        },
    )
    step_ref = _new_ref(with_step, "step")

    workflow_content: JsonValue = {
        "kind": "workflow",
        "name": "Improve the ontology",
        "description": "Describe an ontology improvement; the assistant proposes a checked "
        "ontology module patch for curator review and merge.",
        "structure": {"kind": "sequence"},
        "steps": [
            {
                "key": "describe",
                "role": "main",
                "start": "automatic",
                "step": describe_ref,
                "input_bindings": {},
            },
            {
                "key": "propose",
                "role": "main",
                "start": "automatic",
                "step": step_ref,
                "input_bindings": {"request": {"from_step": "describe", "part": "comment"}},
            },
            {
                "key": "check",
                "role": "main",
                "start": "automatic",
                "step": check_ref,
                "input_bindings": {"change_set": {"from_step": "propose", "part": "result"}},
            },
            {
                "key": "review",
                "role": "main",
                "start": "automatic",
                "step": review_ref,
                "input_bindings": {"change_set": {"from_step": "propose", "part": "result"}},
            },
            {
                "key": "merge",
                "role": "main",
                "start": "automatic",
                "step": merge_ref,
                "input_bindings": {"change_set": {"from_step": "review", "part": "result"}},
            },
        ],
        "exports": {"change_set": {"from_step": "propose", "part": "result"}},
        "outcome_conditions": [
            {"kind": "check_passes", "step": "check", "part": "report"},
            {"kind": "change_set_merged", "step": "review", "part": "result"},
        ],
        "theme": "ontology",
        "derived_from": None,
    }
    with_workflow = api.json(
        "POST",
        f"/content/change-sets/{cs_id}/commits",
        json_body={
            "expected_head": text_at(with_step, "head"),
            "edits": [{"operation": "create", "content": workflow_content}],
        },
    )
    workflow_ref = _new_ref(with_workflow, "workflow")
    api.json(
        "POST",
        f"/content/change-sets/{cs_id}/merge",
        json_body={
            "reviewed_head": text_at(with_workflow, "head"),
            "reason": "Add project workflow for agent-assisted ontology module edits.",
        },
    )
    return workflow_ref, step_ref, prompt_ref


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    administrator = signed_in(api, ada)
    administrator.wait_for_dmw_library()
    user = administrator.log_in(ada.person.email, ada.password)
    project_id = seed_processes(
        administrator,
        read_process_seed(DEVELOPMENT_SEED),
        project_name=PROJECT_NAME,
        user=user,
    ).project_id
    projects = administrator.json("GET", "/projects")
    assert isinstance(projects, list), projects
    dmw_library_id = next(text_at(p, "id") for p in projects if at(p, "installation_owned") is True)
    workflow_ref, step_ref, prompt_ref = _add_ontology_workflow(administrator, project_id)
    address = f"/p/{quote(project_id, safe='@')}"
    pages = {
        "project-workflows": f"{address}/workflows",
        "improve-ontology": f"{address}/workflows/{quote(workflow_ref, safe='@')}",
        "project-data-model": f"{address}/data-model",
    }
    seed_out = Path(os.environ[SEED_OUT_VARIABLE])
    seed_out.mkdir(parents=True, exist_ok=True)
    meta: JsonValue = {
        "project_id": project_id,
        "dmw_library_id": dmw_library_id,
        "workflow_ref": workflow_ref,
        "step_ref": step_ref,
        "prompt_ref": prompt_ref,
    }
    (seed_out / "rehearsal_seed.json").write_bytes(readable_json_bytes(meta))
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
