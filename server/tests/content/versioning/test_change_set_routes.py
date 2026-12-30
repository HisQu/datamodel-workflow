"""The change-set routes end to end (milestones M2 and M5): a change is proposed, diffed by
triples and checked; review decisions need a curator of a touched item, and a merge needs
every touched item covered; every state transition goes through the state machine.
Fictional people and ontologies only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from dmw.kernel.ids import ProjectId
from tests.accounts.support import CREATOR_CURATES_NOTHING
from tests.api.account_signup import verify_and_approve
from tests.api.project_groups import curate_kind, project_group_id
from tests.content.mongo_support import (
    SETUP_TOKEN,
    mongo_test_settings,
    release_test_database,
)
from tests.fictional_ontologies import CLASS_LABEL_SHAPES_TURTLE, CORE_TURTLE, PERSONS_QUERY

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    import httpx2 as httpx

pytestmark = pytest.mark.mongo_integration

ADMINISTRATOR_EMAIL: Final = "ada.fictional@example.invalid"
READER_EMAIL: Final = "bo.fictional@example.invalid"
CONTRIBUTOR_EMAIL: Final = "cy.fictional@example.invalid"
PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    # Curators are assigned explicitly here: the review rules are the subject.
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=CREATOR_CURATES_NOTHING,
    )
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def _log_in(client: TestClient, email: str) -> tuple[dict[str, str], str]:
    session = client.post(
        "/api/accounts/sessions", json={"email": email, "password": PASSWORD, "transport": "bearer"}
    )
    assert session.status_code == 201, session.text
    body = session.json()
    return {"Authorization": f"Bearer {body['session_token']}"}, body["session"]["user"]["id"]


def _project_with_reader(client: TestClient) -> tuple[str, dict[str, str], str, dict[str, str]]:
    """A project created by the administrator, and a reader member of it."""
    return _project_with_member(client, SystemGroup.READERS)


def _project_with_member(
    client: TestClient, group: SystemGroup
) -> tuple[str, dict[str, str], str, dict[str, str]]:
    """A project created by the administrator, and a member of it in `group`."""
    created = client.post(
        "/api/accounts/first-administrator",
        json={
            "setup_token": SETUP_TOKEN,
            "email": ADMINISTRATOR_EMAIL,
            "password": PASSWORD,
            "display_name": "Ada Fictional",
        },
    )
    assert created.status_code == 201, created.text
    administrator, administrator_id = _log_in(client, ADMINISTRATOR_EMAIL)
    project = client.post(
        "/api/projects", json={"name": "Fictional project"}, headers=administrator
    )
    assert project.status_code == 201, project.text
    project_id: str = project.json()["id"]
    reader = invite_member(
        client, administrator, project_id, group, email=READER_EMAIL, display_name="Bo Fictional"
    )
    return project_id, administrator, administrator_id, reader


def invite_member(
    client: TestClient,
    administrator: dict[str, str],
    project_id: str,
    group: SystemGroup,
    *,
    email: str,
    display_name: str,
) -> dict[str, str]:
    """A new member of the project in `group`, signed in: their headers."""
    invitation = client.post(
        "/api/accounts/invitations",
        headers=administrator,
        json={
            "email": email,
            "account_role": "member",
            "groups": [project_group_id(client, administrator, project_id, group)],
        },
    )
    assert invitation.status_code == 201, invitation.text
    accepted = client.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": invitation.json()["acceptance_token"],
            "password": PASSWORD,
            "display_name": display_name,
        },
    )
    assert accepted.status_code == 201, accepted.text
    verify_and_approve(client, email, administrator)
    headers, _ = _log_in(client, email)
    return headers


def _proposal() -> dict[str, object]:
    return {
        "title": "Add the fictional core",
        "edits": [
            {
                "operation": "create",
                "content": {
                    "kind": "ontology_module",
                    "name": "Fictional core",
                    "turtle": CORE_TURTLE,
                },
            },
            {
                "operation": "create",
                "content": {
                    "kind": "shapes",
                    "name": "Classes have labels",
                    "turtle": CLASS_LABEL_SHAPES_TURTLE,
                },
            },
            {
                "operation": "create",
                "content": {
                    "kind": "competency_question",
                    "question": "Which persons are there?",
                    "sparql": PERSONS_QUERY,
                    "example_answer": None,
                    "expected_result": None,
                    "tags": ["people"],
                },
            },
        ],
    }


def _assert_problem(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.json()["code"] == code


def test_proposed_change_is_diffed_checked_and_merged_by_curators_of_every_item(
    client: TestClient,
) -> None:
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    _assert_problem(
        client.post(
            f"/api/projects/{project_id}/content/change-sets", json=_proposal(), headers=reader
        ),
        403,
        "permission_denied",
    )

    # Someone else's change: its curators decide; an author's own work merges alone (ADR-0028).
    contributor = invite_member(
        client,
        administrator,
        project_id,
        SystemGroup.CONTRIBUTORS,
        email=CONTRIBUTOR_EMAIL,
        display_name="Cy Fictional",
    )
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets", json=_proposal(), headers=contributor
    )

    assert proposed.status_code == 201, proposed.text
    view = proposed.json()
    change_set = f"/api/content/change-sets/{view['change_set']['change_set_id']}"
    assert view["change_set"]["state"] == "open"
    assert view["change_set"]["description"] == "", "a proposal may have no description"
    assert {item["kind"] for item in view["items"]} == {
        "ontology_module",
        "shapes",
        "competency_question",
    }
    assert view["checks"]["status"] == "pass"
    assert len(view["checks"]["results"]) == 4
    read = client.get(change_set, headers=reader).json()
    assert read["head"] == view["head"]
    # The stored run keeps the exact rules a reasoning check ran (D4).
    (consistency,) = (r for r in read["checks"]["results"] if r["kind"] == "consistency")
    assert consistency["rule_set"]["name"] == "OWL 2 RL subset"
    assert "cax-dw" in consistency["rule_set"]["rules"]

    # A project administrator is not a curator: reviewing needs curators of every kind touched.
    merge = {"reviewed_head": view["head"], "reason": "Fits the fictional model."}
    _assert_problem(
        client.post(f"{change_set}/merge", json=merge, headers=administrator),
        403,
        "permission_denied",
    )
    curate_kind(client, administrator, project_id, administrator_id, "ontology_module")
    curate_kind(client, administrator, project_id, administrator_id, "shapes")
    _assert_problem(
        client.post(f"{change_set}/merge", json=merge, headers=administrator),
        409,
        "review_approvals_missing",
    )
    curate_kind(client, administrator, project_id, administrator_id, "competency_question")
    _assert_problem(
        client.post(f"{change_set}/merge", json=merge, headers=administrator),
        409,
        "review_acknowledgement_required",
    )
    review = client.get(f"{change_set}/review", headers=administrator).json()
    (question,) = (item for item in view["items"] if item["kind"] == "competency_question")
    assert review["open_findings"]["unchecked_question_ids"] == [question["new"]]
    acknowledgement = {
        "check_run_id": review["review"]["checks"]["check_run_id"],
        "conflict_check_id": review["conflict_check"]["conflict_check_id"],
        "note": "The fictional question has no expected answer yet.",
    }

    merged = client.post(
        f"{change_set}/merge",
        json={**merge, "acknowledgement": acknowledgement},
        headers=administrator,
    )

    assert merged.status_code == 200, merged.text
    merged_change_set = merged.json()["review"]["change_set"]
    assert merged_change_set["state"] == "merged"
    assert [entry["event"] for entry in merged_change_set["history"]] == ["merge"]
    assert [decision["kind"] for decision in merged.json()["decisions"]] == ["merge"]
    recorded = merged.json()["decisions"][0]["acknowledgement"]["open_findings"]
    assert recorded["unchecked_question_ids"] == [question["new"]]
    content = client.get(f"/api/projects/{project_id}/content", headers=reader).json()
    items = client.get(f"/api/projects/{project_id}/content/items", headers=reader).json()
    assert items["version"] == content["latest_version"]
    assert items["total_item_count"] == 3
    reference = next(item["reference"] for item in items["items"] if item["kind"] == "shapes")
    opened = client.get(f"/api/content/items/{reference}", headers=reader)
    assert opened.json()["rdf"]["inference"] == "none"
    assert opened.json()["made_by"] is None, "only artifacts say what made them"
    item_id = reference.split("@")[0]
    by_id = client.get(f"/api/projects/{project_id}/content/items/by-id/{item_id}", headers=reader)
    assert by_id.status_code == 200, by_id.text
    assert by_id.json()["reference"] == reference
    _assert_problem(
        client.post(
            f"{change_set}/decisions",
            json={"kind": "scrap", "reviewed_head": view["head"], "comment": "Too late."},
            headers=administrator,
        ),
        409,
        "illegal_state_transition",
    )


def test_send_back_commit_resubmit_scrap_and_reopen_follow_the_state_machine(
    client: TestClient,
) -> None:
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    for kind in ("ontology_module", "shapes", "competency_question"):
        curate_kind(client, administrator, project_id, administrator_id, kind)
    described = {**_proposal(), "description": "Adds the fictional core (RGC-18)."}
    view = client.post(
        f"/api/projects/{project_id}/content/change-sets", json=described, headers=administrator
    ).json()
    change_set = f"/api/content/change-sets/{view['change_set']['change_set_id']}"
    stored = client.get(change_set, headers=reader).json()["change_set"]
    assert stored["description"] == "Adds the fictional core (RGC-18).", "stored and returned"
    core = next(item for item in view["items"] if item["kind"] == "ontology_module")
    feedback = {
        "kind": "request_changes",
        "reviewed_head": view["head"],
        "comment": "Please name persons.",
    }

    _assert_problem(
        client.post(f"{change_set}/decisions", json=feedback, headers=reader),
        403,
        "permission_denied",
    )
    sent_back = client.post(f"{change_set}/decisions", json=feedback, headers=administrator)
    assert sent_back.json()["review"]["change_set"]["state"] == "sent_back"
    edit = {
        "operation": "replace",
        "item_id": core["item_id"],
        "content": {
            "kind": "ontology_module",
            "name": "Fictional core",
            "turtle": CORE_TURTLE + "ex:name a owl:DatatypeProperty .\n",
        },
    }
    stale = client.post(
        f"{change_set}/commits",
        json={"expected_head": view["diff_base"], "edits": [edit]},
        headers=administrator,
    )
    _assert_problem(stale, 409, "content_version_conflict")
    committed = client.post(
        f"{change_set}/commits",
        json={"expected_head": view["head"], "edits": [edit]},
        headers=administrator,
    )
    assert committed.status_code == 200, committed.text
    assert committed.json()["head"] != view["head"]
    assert committed.json()["checks"]["version"].endswith(committed.json()["head"])

    # The revision put it in review again; a resubmit after it changes nothing (14 Dec).
    resubmitted = client.post(
        f"{change_set}/resubmit", json={"reason": "Named."}, headers=administrator
    )
    scrapped = client.post(
        f"{change_set}/decisions",
        json={"kind": "scrap", "reviewed_head": committed.json()["head"], "comment": "Redundant."},
        headers=administrator,
    )
    reopened = client.post(
        f"{change_set}/reopen", json={"reason": "Needed after all."}, headers=administrator
    )

    assert resubmitted.json()["change_set"]["state"] == "open"
    assert scrapped.json()["review"]["change_set"]["state"] == "scrapped"
    assert reopened.json()["change_set"]["state"] == "open"
    assert reopened.json()["head"] == committed.json()["head"]
    events = [entry["event"] for entry in reopened.json()["change_set"]["history"]]
    assert events == ["send_back", "resubmit", "scrap", "reopen"]
    listed = client.get(
        f"/api/projects/{project_id}/content/change-sets", params={"state": "open"}, headers=reader
    )
    assert [body["change_set_id"] for body in listed.json()] == [
        view["change_set"]["change_set_id"]
    ]


def test_a_proposal_without_changes_opens_no_change_set(client: TestClient) -> None:
    project_id, administrator, _, _ = _project_with_reader(client)
    path = f"/api/projects/{project_id}/content/change-sets"

    answered = client.post(path, json={"title": "Nothing yet", "edits": []}, headers=administrator)

    assert answered.status_code == 200, answered.text
    assert answered.json()["outcome"] == "nothing_to_change"
    assert client.get(path, headers=administrator).json() == []


def test_proposal_client_key_returns_the_same_persisted_change_set(client: TestClient) -> None:
    project, administrator, _, reader = _project_with_reader(client)
    path = f"/api/projects/{project}/content/change-sets"
    payload = {**_proposal(), "client_key": "fictional-capture-1"}
    first = client.post(path, headers=administrator, json=payload)
    assert first.status_code == 201, first.text
    again = client.post(path, headers=administrator, json=payload)
    assert again.status_code == 201, again.text
    # The persisted head, generated IDs and checks are reused; the repeat itself wrote nothing.
    assert again.json() == {**first.json(), "written_head": None}
    listed = client.get(path, headers=administrator)
    assert len(listed.json()) == 1
    refused = client.post(path, headers=reader, json=payload)
    assert refused.status_code == 403, "retry keys do not bypass permission checks"
    invalid = client.post(path, headers=administrator, json={**payload, "client_key": ""})
    assert invalid.status_code == 422


def test_keeping_declared_items_needs_project_administration(client: TestClient) -> None:
    """Spec: workflow-names WN-3f with the design lead's change B (4 Nov): `exact_items`, which
    a seed load sends so its declared items stay as declared, is allowed to those who
    administer the project; a contributor's proposal with it is refused before anything is
    planned, and without it is proposed as any other."""
    project, administrator, _, contributor = _project_with_member(client, SystemGroup.CONTRIBUTORS)
    path = f"/api/projects/{project}/content/change-sets"

    refused = client.post(path, headers=contributor, json={**_proposal(), "exact_items": True})
    _assert_problem(refused, 403, "permission_denied")
    assert client.get(path, headers=administrator).json() == []
    proposed = client.post(path, headers=contributor, json=_proposal())
    assert proposed.status_code == 201, proposed.text
    question = {
        "operation": "create",
        "content": {
            "kind": "competency_question",
            "question": "Which persons are there, again?",
            "sparql": PERSONS_QUERY,
            "example_answer": None,
            "expected_result": None,
            "tags": ["people"],
        },
    }
    commits = f"/api/content/change-sets/{proposed.json()['change_set']['change_set_id']}/commits"
    head = proposed.json()["head"]
    commit = {"expected_head": head, "edits": [question], "exact_items": True}
    _assert_problem(
        client.post(commits, headers=contributor, json=commit), 403, "permission_denied"
    )
    kept = client.post(
        path, headers=administrator, json={**_proposal(), "title": "Again", "exact_items": True}
    )
    assert kept.status_code == 201, kept.text


@pytest.mark.parametrize("selection", ["omitted", "always"])
def test_nobody_but_the_installations_load_chooses_a_proposals_process_checks(
    client: TestClient, selection: str
) -> None:
    """Spec: ADR-0037, amendment 4: an administrator of the installation and of the project is
    refused before anything is written, the retry key included; without the choice it passes."""
    project, administrator, _, _ = _project_with_reader(client)
    path = f"/api/projects/{project}/content/change-sets"
    body = {**_proposal(), "client_key": "fictional-key"}

    refused = client.post(path, headers=administrator, json={**body, "process_checks": selection})

    _assert_problem(refused, 403, "permission_denied")
    changes = client.app_state["application_resources"].content.project_change_sets
    assert client.portal is not None
    keyed = client.portal.call(changes.keyed_change_set, ProjectId.parse(project), "fictional-key")
    assert keyed is None
    assert client.post(path, headers=administrator, json=body).status_code == 201
