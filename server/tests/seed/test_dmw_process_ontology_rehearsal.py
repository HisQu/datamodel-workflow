"""Rehearsal checks for DMW process ontology self-improvement (no LLM, MongoDB).

Proves on a disposable server seeded with `seed/dmw-process-ontology` and the shipped DMW library:
1. Workflow fit: `Edit an item` has no agent step; `Improve this process` refuses `ontology_module`
   in `propose_change_set` (`tool_not_allowed`); modelling workflows are not ready (no corpus or
   modelling bindings); `Data modelling by the project's method, proposed upstream` is abstract.
2. Solo vs team merge rules (`data_model = only_when_alone`, ADR-0028 D3): a lone curator merges
   alone; once a second member (reader or curator) joins, self-merge fails 409
   `review_approvals_missing` until another curator approves.
3. Post-merge pin, `--replace-seeded`, `UpstreamProposals.prepare` and `patched_source` behaviour.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import SystemGroup
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.term_alignment.upstream_patches import patched_source
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.released_ontologies import released_ontology
from dmw.seeding import DmwApiClient, SeedingFailedError, read_process_seed, seed_processes
from tests.api.account_signup import signed_in_invitee
from tests.api.library_extraction import LIBRARY
from tests.api.project_groups import join_project_group
from tests.api.routes.threads.test_threads_routes import _started_turn, _tool
from tests.api.shipped_library import shipped_load_outcome
from tests.api.test_dmw_library import _installing
from tests.api.threads_setup import SERVER_ORIGIN, _ok, accept_turn, connected_connector
from tests.content.mongo_support import release_test_database
from tests.content.versioning.test_change_set_routes import (
    ADMINISTRATOR_EMAIL,
    PASSWORD,
    _project_with_reader,
)
from tests.e2e.dmw_process_ontology_rehearsal_world import _add_ontology_workflow
from tests.seed.agent_threads import agent_thread
from tests.seed.test_dmw_process_ontology_pins import (
    DMW_REPOSITORY,
    PINS_FILE,
    PROCESS_DRAFT,
    PROCESS_PATH,
    TERMS_DRAFT,
    TERMS_PATH,
    _local_settings,
)
from tests.seed.test_dmw_process_ontology_seed import DEVELOPMENT_SEED
from tests.seeding.in_process import TestClientTransport
from tests.source_control.git_harness import GitUpstream
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.kernel.config import DmwSettings
    from dmw.seeding.api_client import SignedInUser

pytestmark = [pytest.mark.mongo_integration]

SYNTAX: Final = OxigraphRdfSyntax()
MAXIMUM_TRIPLES: Final = 100_000
MODULE_ID: Final = "01a1812f-c444-7725-a8a7-438cab785b4b"
EDIT_AN_ITEM: Final = "01a17d13-e68d-74dd-9105-66113a0dc4c8"
IMPROVE_THIS_PROCESS: Final = "01a15806-d722-75c5-a78e-28bea5f6905b"
MODELLING_MODE: Final = "01a15806-d722-75c5-a78e-28ba8305c95a"
MODELLING_UPSTREAM: Final = "01a23b3a-1ac8-747d-82cf-d9d0f97b986f"
BY_PROJECTS_METHOD: Final = "01a24dae-377f-72bd-90e1-5e0b698994aa"
WORKFLOW_IRI: Final = "https://w3id.org/hisqu/dmw/process#Workflow"
SCOPE_NOTE_PATCH: Final = (
    f"<{WORKFLOW_IRI}> <http://www.w3.org/2004/02/skos/core#scopeNote> "
    '"A versioned plan of workflow steps, not a Run and not a single StepDefinition."@en .\n'
    f"<{WORKFLOW_IRI}> <http://www.w3.org/2004/02/skos/core#scopeNote> "
    '"Ein versionierter Plan aus Workflow-Schritten, kein Durchlauf und keine '
    'einzelne Schrittdefinition."@de .\n'
)
SECOND_PATCH: Final = (
    f"<{WORKFLOW_IRI}> <http://www.w3.org/2004/02/skos/core#altLabel> "
    '"process plan"@en , "Prozessplan"@de .\n'
)


def _settings(tmp_path: Path) -> DmwSettings:
    base = _local_settings(tmp_path)
    hub = base.threads.connector_hub.model_copy(update={"public_origin": SERVER_ORIGIN})
    return base.model_copy(
        update={"threads": base.threads.model_copy(update={"connector_hub": hub})}
    )


def _error_dict(error: DmwError) -> dict[str, JsonValue]:
    return {
        "code": error.code.identifier,
        "message": error.message,
        "details": dict(error.details),
    }


def _current_library_copy(tmp_path: Path) -> Path:
    """Copy shipped DMW library without its 91-commit history replay (same 142 current items)."""
    copy = tmp_path / "library"
    shutil.copytree(LIBRARY / "items", copy / "items")
    for path in (copy / "items").rglob("*.json"):
        item = json.loads(path.read_bytes())
        if isinstance(item, dict) and item.get("derived_from") is not None:
            item["derived_from"] = None
            path.write_bytes(readable_json_bytes(item))
    seed_data = json.loads((LIBRARY / "seed.json").read_bytes())
    seed_data.pop("history", None)
    seed_data.pop("retired", None)
    (copy / "seed.json").write_bytes(readable_json_bytes(seed_data))
    return copy


def _seed_with_upstream(
    tmp_path: Path, repo: str, commit: str, prior_process: bytes, prior_terms: bytes
) -> Path:
    copy = tmp_path / "seed" / DEVELOPMENT_SEED.name
    shutil.copytree(DEVELOPMENT_SEED, copy)
    pins_path = copy / PINS_FILE
    data = json.loads(pins_path.read_bytes())
    hashes = {
        PROCESS_DRAFT: hashlib.sha256(prior_process.replace(b"\r\n", b"\n")).hexdigest(),
        TERMS_DRAFT: hashlib.sha256(prior_terms.replace(b"\r\n", b"\n")).hexdigest(),
    }
    for entry in data["content"]["modules"]:
        if entry["repository"] == DMW_REPOSITORY:
            entry["repository"], entry["commit"] = repo, commit
            if entry["module"] in hashes:
                entry["sha256"] = hashes[entry["module"]]
    pins_path.write_bytes(readable_json_bytes(data))
    return copy


def _get(client: TestClient, headers: dict[str, str], path: str) -> dict[str, JsonValue]:
    return _ok(client.get(path, headers=headers))


def _post(
    client: TestClient,
    headers: dict[str, str],
    path: str,
    body: dict[str, JsonValue],
    expected: int = 200,
) -> dict[str, JsonValue]:
    return _ok(client.post(path, headers=headers, json=body), expected)


def _graph(text: str) -> CanonicalGraph:
    parsed = SYNTAX.parse_turtle(
        text.replace("\r\n", "\n").encode(), maximum_triples=MAXIMUM_TRIPLES
    )
    return canonical_graph(parsed.triples, SYNTAX)


def _module_ref(client: TestClient, headers: dict[str, str], project: str) -> str:
    return str(
        _get(client, headers, f"/api/projects/{project}/content/items/by-id/{MODULE_ID}")[
            "reference"
        ]
    )


def _module_graph(client: TestClient, headers: dict[str, str], ref: str) -> CanonicalGraph:
    return _graph(str(at(_get(client, headers, f"/api/content/items/{ref}"), "rdf", "turtle")))


def _patch_edit(ref: str, turtle: str) -> dict[str, JsonValue]:
    return {
        "operation": "patch_rdf",
        "kind": "ontology_module",
        "item_id": MODULE_ID,
        "based_on": ref.split("@")[1],
        "add_turtle": turtle,
        "remove_turtle": "",
    }


def _prepare(
    client: TestClient, headers: dict[str, str], project: str, workflow: str
) -> dict[str, JsonValue]:
    latest = str(at(_get(client, headers, f"/api/projects/{project}/content"), "latest_version"))
    return _post(
        client,
        headers,
        f"/api/projects/{project}/threads/start-preparation",
        {
            "workflow": workflow,
            "bindings": {"content_version": latest, "corpus_version": None, "subject": None},
        },
    )


def _propose_patch(
    client: TestClient, headers: dict[str, str], project: str, *, title: str, ref: str, turtle: str
) -> tuple[str, str]:
    body = _post(
        client,
        headers,
        f"/api/projects/{project}/content/change-sets",
        {"title": title, "edits": [_patch_edit(ref, turtle)]},
        201,
    )
    return str(at(body, "change_set", "change_set_id")), str(at(body, "head"))


def _check_workflow_fit(
    client: TestClient, headers: dict[str, str], project: str
) -> dict[str, JsonValue]:
    listing = _get(client, headers, f"/api/projects/{project}/content/workflows")
    by_id = {str(at(wf, "reference")).split("@")[0]: wf for wf in each(listing, "workflows")}
    assert at(by_id[BY_PROJECTS_METHOD], "abstract") is True

    edit_def = _get(client, headers, f"/api/content/items/{at(by_id[EDIT_AN_ITEM], 'reference')}")
    edit_kinds = [
        at(
            _get(client, headers, f"/api/content/items/{at(s, 'step')}"),
            "definition",
            "definition",
            "kind",
        )
        for s in each(at(edit_def, "definition"), "steps")
    ]
    assert edit_kinds == ["human", "human", "tool"]

    prep_reasons: dict[str, JsonValue] = {}
    for label, wf_id in (
        ("modelling_mode", MODELLING_MODE),
        ("modelling_upstream", MODELLING_UPSTREAM),
    ):
        prepared = _prepare(client, headers, project, str(at(by_id[wf_id], "reference")))
        assert at(prepared, "ready") is False
        reasons = at(prepared, "disabled_reasons")
        assert isinstance(reasons, list)
        prep_reasons[label] = reasons

    improve_ref = str(at(by_id[IMPROVE_THIS_PROCESS], "reference"))
    world = agent_thread(client, headers, project, improve_ref)
    tid = str(world.thread_body["thread_id"])
    req_entry = at(
        _get(client, headers, f"/api/threads/{tid}"),
        "facts",
        "projection",
        "open_human_step",
        "request_entry",
    )
    assert isinstance(req_entry, int)
    _post(
        client,
        headers,
        f"/api/threads/{tid}/human-inputs",
        {
            "answers_entry": req_entry,
            "comment": "Add skos:scopeNote in English and German to dmwp:Workflow.",
            "client_request_id": "rehearsal-describe",
        },
        201,
    )
    seeded_ref = _module_ref(client, headers, project)
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        accept_turn(connector, start)
        refused = _tool(
            world,
            str(at(start, "mcp", "token")),
            "propose_change_set",
            {
                "title": "Add scope notes to dmwp:Workflow",
                "edits": [_patch_edit(seeded_ref, SCOPE_NOTE_PATCH)],
            },
        )
    assert refused["isError"] is True, refused
    refused_text = str(at(refused, "content", 0, "text"))
    assert "This turn may not change items of these kinds." in refused_text
    assert "ontology_module" in refused_text
    return {"prepare_reasons": prep_reasons, "improve_this_process_refusal": refused_text}


def _check_solo_and_team_merge(
    client: TestClient, admin: dict[str, str], project: str
) -> tuple[str, str, str, dict[str, JsonValue]]:
    before_ref = _module_ref(client, admin, project)
    solo_id, solo_head = _propose_patch(
        client,
        admin,
        project,
        title="Add scopeNote to dmwp:Workflow",
        ref=before_ref,
        turtle=SCOPE_NOTE_PATCH,
    )
    review_path = f"/api/content/change-sets/{solo_id}/review"
    assert at(_get(client, admin, review_path), "summary", "caller_can_merge") is True
    solo_merge = _post(
        client,
        admin,
        f"/api/content/change-sets/{solo_id}/merge",
        {"reviewed_head": solo_head, "reason": "Solo curator merge."},
    )
    assert at(solo_merge, "review", "change_set", "state") == "merged"
    after_solo_ref = _module_ref(client, admin, project)

    # A second member (even a reader, member_count == 2) triggers only_when_alone refusal.
    _, reader_id = signed_in_invitee(client, admin, "reader-c@example.invalid", "Reader C")
    join_project_group(client, admin, project, SystemGroup.READERS, reader_id)
    team_id, team_head = _propose_patch(
        client,
        admin,
        project,
        title="Add altLabel to dmwp:Workflow",
        ref=after_solo_ref,
        turtle=SECOND_PATCH,
    )
    merge_url = f"/api/content/change-sets/{team_id}/merge"
    reader_res = client.post(
        merge_url, headers=admin, json={"reviewed_head": team_head, "reason": "With reader."}
    )
    assert reader_res.status_code == 409
    reader_body: dict[str, JsonValue] = reader_res.json()
    assert reader_body["code"] == "review_approvals_missing"

    curator_b, b_id = signed_in_invitee(client, admin, "curator-b@example.invalid", "Curator B")
    for group in (SystemGroup.CONTRIBUTORS, SystemGroup.CURATORS):
        join_project_group(client, admin, project, group, b_id)
    team_res = client.post(
        merge_url, headers=admin, json={"reviewed_head": team_head, "reason": "Two curators."}
    )
    assert team_res.status_code == 409
    team_body: dict[str, JsonValue] = team_res.json()
    assert team_body["code"] == "review_approvals_missing"
    assert "data_model" in str(team_body["detail"])
    _post(
        client,
        curator_b,
        f"/api/content/change-sets/{team_id}/decisions",
        {"kind": "approve", "reviewed_head": team_head},
    )
    merged = _post(
        client, admin, merge_url, {"reviewed_head": team_head, "reason": "Approved by curator B."}
    )
    assert at(merged, "review", "change_set", "state") == "merged"
    refusals: dict[str, JsonValue] = {"with_reader": reader_body, "with_second_curator": team_body}
    return solo_id, before_ref, after_solo_ref, refusals


def _check_post_merge(
    client: TestClient,
    *,
    api: DmwApiClient,
    admin: dict[str, str],
    user: SignedInUser,
    project: str,
    seed_dir: Path,
    upstream: GitUpstream,
    shipped_process: bytes,
    shipped_terms: bytes,
    solo_id: str,
    before_ref: str,
    after_solo_ref: str,
) -> dict[str, JsonValue]:
    base_graph = _module_graph(client, admin, before_ref)

    def _patch(head: CanonicalGraph) -> str:
        res = patched_source(
            shipped_process.decode("utf-8"),
            base=base_graph,
            head=head,
            syntax=SYNTAX,
            maximum_triples=MAXIMUM_TRIPLES,
            path=PROCESS_PATH,
        )
        assert res is not None
        assert res.relaid == ()
        return res.text

    _patch(_module_graph(client, admin, after_solo_ref))
    with pytest.raises(SeedingFailedError) as seed_refused:
        seed_processes(
            api,
            read_process_seed(seed_dir, replace_seeded=True),
            project_name="DMW process ontology",
            project_id=project,
            user=user,
        )
    assert "edited outside a seed load; nothing was loaded" in str(seed_refused.value)

    upstream.commit("v2", {PROCESS_PATH: shipped_process, TERMS_PATH: shipped_terms})
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    pid = ProjectId.parse(project)
    version = client.portal.call(resources.content.project_content.latest_version, pid)
    actor = UserId.parse(
        str(at(_get(client, admin, "/api/accounts/sessions/current"), "user", "id"))
    )
    import_call = partial(
        resources.content.upstream_imports.proposed_update,
        pid,
        version,
        "",
        actor=actor,
        person=actor,
    )
    with pytest.raises(DmwError) as import_refused:
        client.portal.call(import_call)
    assert import_refused.value.code is ErrorCode.INVALID_VALUE
    assert (import_refused.value.details or {}).get("rule") == "local_edits"

    solo_head = str(at(_get(client, admin, f"/api/content/change-sets/{solo_id}"), "head"))
    with pytest.raises(DmwError) as prop_err:
        client.portal.call(
            partial(
                resources.content.upstream_proposals.prepare,
                project_id=pid,
                change_set_id=ChangeSetId.parse(solo_id),
                reviewed_head=solo_head,
                thread_id="rehearsal-thread",
                person=actor,
            )
        )
    assert prop_err.value.code is ErrorCode.INVALID_VALUE
    assert (prop_err.value.details or {}).get("rule") == "module_not_imported"

    final_text = _patch(_module_graph(client, admin, _module_ref(client, admin, project)))
    upstream.commit("v2", {PROCESS_PATH: final_text.encode("utf-8"), TERMS_PATH: shipped_terms})
    moved = client.portal.call(import_call)
    assert moved is not None
    return {
        "replace_seeded_refusal": str(seed_refused.value),
        "upstream_import_refusal": _error_dict(import_refused.value),
        "upstream_proposal_on_unimported_seed": _error_dict(prop_err.value),
        "upstream_import_after_carrying_back_cs": str(moved.record.change_set_id),
    }


def test_rehearsal_workflows_merge_rules_and_post_merge_pin_behaviour(tmp_path: Path) -> None:
    shipped_process = released_ontology("dmw-process").turtle
    shipped_terms = released_ontology("dmw-terms").turtle
    prior_process = shipped_process + b'\ndmwp:Workflow skos:editorialNote "Prior release."@en .\n'
    upstream = GitUpstream(tmp_path / "upstream")
    prior_commit = str(
        upstream.commit("v2", {PROCESS_PATH: prior_process, TERMS_PATH: shipped_terms})
    )
    seed_dir = _seed_with_upstream(
        tmp_path, Path(upstream.remote).as_uri(), prior_commit, prior_process, shipped_terms
    )
    library_dir = _current_library_copy(tmp_path)
    settings = _settings(tmp_path)
    try:
        with _installing(settings, tmp_path, library_dir) as client:
            _, admin, _, _ = _project_with_reader(client)
            assert shipped_load_outcome(client, admin)["state"] == "installed"
            api = DmwApiClient(TestClientTransport(client))
            user = api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
            project = seed_processes(
                api, read_process_seed(seed_dir), project_name="DMW process ontology", user=user
            ).project_id
            fit = _check_workflow_fit(client, admin, project)
            wf_ref, _, _ = _add_ontology_workflow(api, project, api.library_named("DMW").id)
            assert at(_prepare(client, admin, project, wf_ref), "ready") is True
            solo_id, before_ref, after_solo_ref, refusal_body = _check_solo_and_team_merge(
                client, admin, project
            )
            post_merge = _check_post_merge(
                client,
                api=api,
                admin=admin,
                user=user,
                project=project,
                seed_dir=seed_dir,
                upstream=upstream,
                shipped_process=shipped_process,
                shipped_terms=shipped_terms,
                solo_id=solo_id,
                before_ref=before_ref,
                after_solo_ref=after_solo_ref,
            )
            if fleet_out := os.environ.get("FLEET_OUT"):
                report: dict[str, JsonValue] = {
                    "fit": fit,
                    "merge_refusals": refusal_body,
                    **post_merge,
                }
                (Path(fleet_out) / "rehearsal-report.json").write_bytes(readable_json_bytes(report))
    finally:
        release_test_database(settings)
