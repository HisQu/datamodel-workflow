"""The review routes over MongoDB (M5): per-item curators decide, the merge waits for both,
an open conflict needs an acknowledgement, and a comment on an ontology term shows in the
review's discussion. Fictional people and ontologies only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from tests.accounts.support import CREATOR_CURATES_NOTHING
from tests.api.project_groups import curate_kind, let_sole_curators_merge
from tests.content.conflicts.test_conflict_check import CORE, EX, MONK_QUERY
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.content.versioning.test_change_set_routes import (
    CONTRIBUTOR_EMAIL,
    _assert_problem,
    _project_with_reader,
    invite_member,
)
from tests.fictional_ontologies import PREFIXES

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    import httpx2 as httpx

pytestmark = pytest.mark.mongo_integration

EXAMPLE: Final[dict[str, object]] = {
    "kind": "few_shot_example",
    "name": "Monk in an abbey",
    "input_text": "Gerold Erdacht, monk of the fictional abbey of Sonstwo.",
    "source": None,
    "output_turtle": PREFIXES + "ex:gerold a ex:Monk .",
    "notes": "",
    "tags": [],
}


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


def _create(content: dict[str, object]) -> dict[str, object]:
    return {"operation": "create", "content": content}


def test_review_names_its_proposer_from_the_account_owner(client: TestClient) -> None:
    """Spec: 29 Oct review page: authors are named from accounts, not only memberships."""
    project_id, administrator, _, reader = _project_with_reader(client)
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        headers=administrator,
        json={"title": "Fictional proposal", "edits": [_create(EXAMPLE)]},
    )
    assert proposed.status_code == 201, proposed.text
    change_set = proposed.json()["change_set"]["change_set_id"]
    review = client.get(f"/api/content/change-sets/{change_set}/review", headers=reader)
    assert review.status_code == 200, review.text
    assert review.json()["proposer_name"] == "Ada Fictional"


PROBLEM_OF: Final = {
    "curates_none": (403, "permission_denied"),
    "missing_permission": (403, "permission_denied"),
    "change_set_state": (409, "illegal_state_transition"),
}
# Refusals about who the caller is: the command's problem names the refusal its review serves,
# so the web words both alike, never as a broad "not allowed" (permission usability audit C2).
NAMED_IN_THE_PROBLEM: Final = frozenset({"curates_none", "missing_permission"})


def _agrees(
    client: TestClient,
    change_set: str,
    headers: dict[str, str],
    action: str,
    response: httpx.Response,
) -> None:
    """The review serves `action` as its command answered: allowed where it was accepted,
    else refused for the reason of the problem it answered with."""
    served = client.get(f"{change_set}/review", headers=headers).json()["actions"]
    refusal = next(item["refusal"] for item in served if item["action"] == action)
    if refusal is None:
        assert response.is_success, (action, response.text)
    else:
        _assert_problem(response, *PROBLEM_OF[refusal])
        if refusal in NAMED_IN_THE_PROBLEM:
            details = response.json()["details"]
            assert (details["refusal"], details["concern"]) == (refusal, "viewer"), response.text


def test_a_served_refusal_is_the_first_reason_its_command_refuses_with(client: TestClient) -> None:
    """Spec: SOT-02 slice 1: who the caller is comes before the change set's state, as in the
    commands. A reader resubmits and edits an open change set (refused), asks for a review of
    it (allowed: VIEW grants COMMENT), then approves it sent back."""
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    curate_kind(client, administrator, project_id, administrator_id, "few_shot_example")
    view = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        headers=administrator,
        json={"title": "Monk", "edits": [_create(EXAMPLE)]},
    ).json()
    change_set = f"/api/content/change-sets/{view['change_set']['change_set_id']}"
    decide = f"{change_set}/decisions"

    def agrees(action: str, response: httpx.Response) -> None:
        _agrees(client, change_set, reader, action, response)

    agrees("resubmit", client.post(f"{change_set}/resubmit", headers=reader, json={"reason": "X"}))
    edit = {"expected_head": view["head"], "edits": [_create(EXAMPLE)]}
    agrees("edit", client.post(f"{change_set}/commits", headers=reader, json=edit))
    ask = {"asked": administrator_id, "note": "Look at the monk."}
    agrees("request_review", client.post(f"{change_set}/review-requests", headers=reader, json=ask))
    back = {"kind": "request_changes", "reviewed_head": view["head"], "comment": "Name the abbey."}
    assert client.post(decide, headers=administrator, json=back).status_code == 200
    approve = {"kind": "approve", "reviewed_head": view["head"]}
    agrees("approve", client.post(decide, headers=reader, json=approve))


def test_a_reader_proposes_duplicates_and_a_scrapped_change_set_takes_no_more(
    client: TestClient,
) -> None:
    """Spec: SOT-02 slice 1b: proposing a possible duplicate needs COMMENT, which a reader
    has; once its change set is scrapped, proposals take no more decisions, as served."""
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    curate_kind(client, administrator, project_id, administrator_id, "ontology_module")
    let_sole_curators_merge(client, administrator, project_id, "data_model")
    core: dict[str, object] = {"kind": "ontology_module", "name": "Fictional core", "turtle": CORE}
    proposals = f"/api/projects/{project_id}/content/change-sets"
    base = client.post(
        proposals, headers=administrator, json={"title": "Base", "edits": [_create(core)]}
    ).json()
    merge = {"reviewed_head": base["head"], "reason": "Base."}
    merged = client.post(
        f"/api/content/change-sets/{base['change_set']['change_set_id']}/merge",
        headers=administrator,
        json=merge,
    )
    assert merged.status_code == 200, merged.text
    added = {**core, "turtle": CORE + "ex:Monachus a owl:Class .\n"}
    edit = {"operation": "replace", "item_id": base["items"][0]["item_id"], "content": added}
    view = client.post(
        proposals, headers=administrator, json={"title": "Monachus", "edits": [edit]}
    ).json()
    change_set = f"/api/content/change-sets/{view['change_set']['change_set_id']}"
    proposal = {"head": view["head"], "term": f"{EX}Monachus", "target": f"{EX}Monk"}
    proposed = client.post(f"{change_set}/candidates", headers=reader, json=proposal)
    _agrees(client, change_set, reader, "propose_candidate", proposed)
    candidate = f"{change_set}/candidates/{proposed.json()['candidate_id']}"
    scrap = {"kind": "scrap", "reviewed_head": view["head"], "comment": "Out of scope."}
    assert (
        client.post(f"{change_set}/decisions", headers=administrator, json=scrap).status_code == 200
    )

    keep = {"expected_head": view["head"], "kind": "keep_new"}
    resolved = client.post(f"{candidate}/resolve", headers=administrator, json=keep)
    _agrees(client, change_set, administrator, "edit", resolved)
    dismissed = client.post(f"{candidate}/dismiss", headers=administrator, json={"reason": "No."})
    _agrees(client, change_set, administrator, "edit", dismissed)
    again = client.post(f"{change_set}/candidates", headers=reader, json=proposal)
    _agrees(client, change_set, reader, "propose_candidate", again)


def test_curators_of_each_item_decide_and_the_merge_records_the_acknowledgement(
    client: TestClient,
) -> None:
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    curate_kind(client, administrator, project_id, administrator_id, "ontology_module")
    curate_kind(client, administrator, project_id, administrator_id, "few_shot_example")
    base = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        headers=administrator,
        json={
            "title": "Base",
            "edits": [
                _create({"kind": "ontology_module", "name": "Fictional core", "turtle": CORE}),
                _create(EXAMPLE),
            ],
        },
    ).json()
    merged_base = client.post(
        f"/api/content/change-sets/{base['change_set']['change_set_id']}/merge",
        headers=administrator,
        json={"reviewed_head": base["head"], "reason": "Base."},
    )
    assert merged_base.status_code == 200, merged_base.text
    core = next(item for item in base["items"] if item["kind"] == "ontology_module")
    # Someone else's change: its curators decide; an author's own work merges alone (ADR-0028).
    contributor = invite_member(
        client,
        administrator,
        project_id,
        SystemGroup.CONTRIBUTORS,
        email=CONTRIBUTOR_EMAIL,
        display_name="Cy Fictional",
    )
    renamed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        headers=contributor,
        json={
            "title": "Rename monks, ask about them",
            "edits": [
                {
                    "operation": "replace",
                    "item_id": core["item_id"],
                    "content": {
                        "kind": "ontology_module",
                        "name": "Fictional core",
                        "turtle": CORE.replace("ex:Monk", "ex:Monastic"),
                    },
                },
                _create(
                    {
                        "kind": "competency_question",
                        "question": "Which monastics lived where?",
                        "sparql": MONK_QUERY.replace("ex:Monk", "ex:Monastic"),
                        "example_answer": None,
                        "expected_result": None,
                        "tags": [],
                    }
                ),
            ],
        },
    ).json()
    change_set = f"/api/content/change-sets/{renamed['change_set']['change_set_id']}"
    head = renamed["head"]
    comment = client.post(
        f"/api/projects/{project_id}/comments",
        headers=reader,
        json={"subject_kind": "ontology_term", "subject": f"{EX}Monk", "body": "Keep Monk?"},
    )
    assert comment.status_code == 201, comment.text

    review = client.get(f"{change_set}/review", headers=administrator).json()
    findings = review["conflict_check"]["findings"]
    assert findings[0]["level"] == "conflict"
    assert findings[0]["item"]["kind"] == "few_shot_example"
    assert review["open_findings"]["needs_acknowledgement"] is True
    assert {item["kind"] for item in review["summary"]["uncovered"]} == {
        "ontology_module",
        "competency_question",
    }
    discussion = client.get(f"{change_set}/discussion", headers=reader).json()
    assert [entry["body"] for entry in discussion["comments"]] == ["Keep Monk?"]

    merge = {"reviewed_head": head, "reason": "Renamed on purpose."}
    _assert_problem(
        client.post(f"{change_set}/merge", headers=administrator, json=merge),
        409,
        "review_approvals_missing",
    )
    curate_kind(client, administrator, project_id, administrator_id, "competency_question")
    _assert_problem(
        client.post(f"{change_set}/merge", headers=administrator, json=merge),
        409,
        "review_acknowledgement_required",
    )
    acknowledged = client.post(
        f"{change_set}/merge",
        headers=administrator,
        json={
            **merge,
            "acknowledgement": {
                "check_run_id": review["review"]["checks"]["check_run_id"],
                "conflict_check_id": review["conflict_check"]["conflict_check_id"],
                "note": "The example follows in the next change set.",
            },
        },
    )

    assert acknowledged.status_code == 200, acknowledged.text
    body = acknowledged.json()
    assert body["review"]["change_set"]["state"] == "merged"
    recorded = body["decisions"][0]["acknowledgement"]
    assert recorded["open_findings"]["conflict_finding_count"] >= 1
    assert recorded["note"] == "The example follows in the next change set."
    merged_list = client.get(
        f"/api/projects/{project_id}/reviews", params={"view": "merged"}, headers=reader
    ).json()
    assert merged_list[0]["change_set"]["change_set_id"] == renamed["change_set"]["change_set_id"]


def test_the_merge_record_names_who_approved_the_merged_head_and_keeps_the_curators_reason(
    client: TestClient,
) -> None:
    """A curator who merges without a separate approval is recorded as such (app audit F),
    and the reason is the curator's own: required and not blank (FR-VERSION-3).
    `merge_approvers` lists only approvals that happened."""
    project_id, administrator, administrator_id, _ = _project_with_reader(client)
    curate_kind(client, administrator, project_id, administrator_id, "few_shot_example")

    def proposed(name: str) -> tuple[str, str]:
        view = client.post(
            f"/api/projects/{project_id}/content/change-sets",
            headers=administrator,
            json={"title": name, "edits": [_create({**EXAMPLE, "name": name})]},
        ).json()
        return f"/api/content/change-sets/{view['change_set']['change_set_id']}", view["head"]

    alone, alone_head = proposed("Monk alone")
    merge = f"{alone}/merge"
    no_reason = client.post(merge, headers=administrator, json={"reviewed_head": alone_head})
    _assert_problem(no_reason, 422, "request_validation_failed")
    blank = {"reviewed_head": alone_head, "reason": "  "}
    _assert_problem(client.post(merge, headers=administrator, json=blank), 422, "invalid_value")
    merged = client.post(
        merge, headers=administrator, json={"reviewed_head": alone_head, "reason": "One monk."}
    )
    assert merged.status_code == 200, merged.text
    record = merged.json()["decisions"][0]
    assert (record["kind"], record["comment"], record["merge_approvers"]) == (
        "merge",
        "One monk.",
        [],
    )

    approved, approved_head = proposed("Monk approved first")
    decided = client.post(
        f"{approved}/decisions",
        headers=administrator,
        json={"kind": "approve", "reviewed_head": approved_head},
    )
    assert decided.status_code == 200, decided.text
    merged = client.post(
        f"{approved}/merge",
        headers=administrator,
        json={"reviewed_head": approved_head, "reason": "Checked twice."},
    )
    assert merged.status_code == 200, merged.text
    merge_record, approval = merged.json()["decisions"]
    assert merge_record["merge_approvers"] == [administrator_id]
    assert approval["merge_approvers"] is None
