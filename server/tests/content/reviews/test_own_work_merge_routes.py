"""Members merge their own work (ADR-0028 amendments of 25 Nov and 14 Dec; Johannes, 14 Dec
13:18: "the people in the project are trusted", 13:20: "we do not want the extra approve
step"), over MongoDB: in a default project a contributor who curates nothing merges their own
new and changed Workflow and tool alone; an item someone else curates by an item-specific
assignment, and a project whose row asks for review, still need a curator; a project with one
member is unchanged; and own work is only the merge of one of the change set's authors.
Fictional people and content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts.domain.permission_sets import SystemGroup
from tests.api.account_signup import verify_and_approve
from tests.api.project_groups import project_group_id
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_process_contract_routes import _human_step, _workflow
from tests.content.reviews.test_executable_merge_rule_routes import (
    _merge,
    _merged_ok,
    _propose,
    _tool,
    client,
)
from tests.content.versioning.test_change_set_routes import (
    PASSWORD,
    _assert_problem,
    _log_in,
    _project_with_member,
)
from tests.support import at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

__all__ = ["client"]

pytestmark = pytest.mark.mongo_integration


def _team(client: TestClient) -> tuple[str, dict[str, str], str, dict[str, str], str]:
    """A project whose creator curates every kind, a contributor who curates nothing, and a
    step the creator merged: the project, both people's headers and IDs, and the step."""
    project_id, administrator, administrator_id, contributor = _project_with_member(
        client, SystemGroup.CONTRIBUTORS
    )
    step_view = _merged(
        client,
        administrator,
        project_id,
        administrator_id,
        [_human_step("Check our draft", ["text"])],
    )
    return (
        project_id,
        administrator,
        administrator_id,
        contributor,
        str(at(step_view, "items", 0, "new")),
    )


def _create_workflow(step: str, name: str = "Check a fictional draft") -> dict[str, JsonValue]:
    """A new Workflow; one under a current Workflow's name would be its next version."""
    content = _workflow(step, "A contributor's fictional Workflow.")
    return {"operation": "create", "content": {**content, "name": name}}


def _replace(
    client: TestClient, headers: dict[str, str], reference: str, description: str
) -> dict[str, JsonValue]:
    """An edit of the Workflow at `reference` to a new description."""
    item_id, version = reference.split("@")
    content = client.get(f"/api/content/items/{reference}", headers=headers).json()["definition"]
    return {
        "operation": "replace",
        "item_id": item_id,
        "based_on": version,
        "content": {**content, "description": description},
    }


def test_a_contributor_merges_their_own_workflow_alone(client: TestClient) -> None:
    project_id, _, _, contributor, step = _team(client)

    change_set, head, _ = _propose(client, contributor, project_id, [_create_workflow(step)])
    review = client.get(f"{change_set}/review", headers=contributor)
    assert review.status_code == 200, review.text
    assert at(review.json(), "summary", "caller_can_merge") is True
    # Own work is a merge's alone: an approval records curation only.
    assert at(review.json(), "summary", "caller_curates") == []
    approving = client.post(
        f"{change_set}/decisions",
        headers=contributor,
        json={"kind": "approve", "reviewed_head": head, "comment": ""},
    )
    _assert_problem(approving, 403, "permission_denied")
    merged = _merge(client, contributor, change_set, head)
    assert merged.status_code == 200, merged.text
    reference = str(at(merged.json(), "review", "items", 0, "new"))

    # Changing it later is their routine work too, while nobody keeps it by assignment.
    change_set, head, _ = _propose(
        client, contributor, project_id, [_replace(client, contributor, reference, "Revised.")]
    )
    _merged_ok(client, contributor, change_set, head)


def _another_contributor(
    client: TestClient, administrator: dict[str, str], project_id: str
) -> dict[str, str]:
    """A second contributor of the project, who curates nothing: their headers."""
    email = "cy.fictional@example.invalid"
    group = project_group_id(client, administrator, project_id, SystemGroup.CONTRIBUTORS)
    invitation = client.post(
        "/api/accounts/invitations",
        headers=administrator,
        json={"email": email, "account_role": "member", "groups": [group]},
    )
    assert invitation.status_code == 201, invitation.text
    accepted = client.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": invitation.json()["acceptance_token"],
            "password": PASSWORD,
            "display_name": "Cy Fictional",
        },
    )
    assert accepted.status_code == 201, accepted.text
    verify_and_approve(client, email, administrator)
    headers, _ = _log_in(client, email)
    return headers


def _set_row(
    client: TestClient, administrator: dict[str, str], project_id: str, row: str, value: str
) -> None:
    path = f"/api/projects/{project_id}/settings"
    rules = client.get(path, headers=administrator).json()["rules"]
    merge_rules = {
        **rules["merge_rules"],
        row: {"contributor": value, "project_administrator": value},
    }
    changed = client.put(
        path,
        headers=administrator,
        json={"rules": {**rules, "merge_rules": merge_rules}, "reason": "Fictional."},
    )
    assert changed.status_code == 200, changed.text


def test_a_contributor_merges_their_own_tool_alone_and_then_changes_it(client: TestClient) -> None:
    project_id, _, _, contributor, _ = _team(client)

    change_set, head, _ = _propose(client, contributor, project_id, [_tool("tool_by_bo")])
    merged = _merge(client, contributor, change_set, head)
    assert merged.status_code == 200, merged.text
    reference = str(at(merged.json(), "review", "items", 0, "new"))

    change_set, head, _ = _propose(
        client, contributor, project_id, [_replace(client, contributor, reference, "Revised.")]
    )
    _merged_ok(client, contributor, change_set, head)


def test_only_an_author_merges_a_change_as_their_own_work(client: TestClient) -> None:
    """A merge is a person's act: a member who wrote none of the change set and curates none
    of its items may not merge it, though the project trusts its members."""
    project_id, administrator, _, contributor, _ = _team(client)
    other = _another_contributor(client, administrator, project_id)

    change_set, head, _ = _propose(client, contributor, project_id, [_tool("tool_by_bo")])
    _assert_problem(_merge(client, other, change_set, head), 403, "permission_denied")
    _merged_ok(client, contributor, change_set, head)


@pytest.mark.parametrize("strict", ["only_without_other_curator", "only_when_alone", "never"])
def test_a_project_that_asks_for_review_keeps_a_tool_for_its_curator(
    client: TestClient, strict: str
) -> None:
    project_id, administrator, _, contributor, _ = _team(client)
    _set_row(client, administrator, project_id, "executable", strict)

    change_set, head, _ = _propose(client, contributor, project_id, [_tool("tool_by_bo")])
    _assert_problem(_merge(client, contributor, change_set, head), 403, "permission_denied")
    # The curator, who wrote none of it, merges it.
    _merged_ok(client, administrator, change_set, head)


def test_a_project_with_one_member_merges_its_tools_as_before(client: TestClient) -> None:
    """The creator alone curates every kind; under the old row (`only_when_alone`) and the new
    default alike, their own tool merges at once."""
    _, administrator, _, _, _ = _team(client)
    created = client.post("/api/projects", json={"name": "Fictional solo"}, headers=administrator)
    assert created.status_code == 201, created.text
    solo = str(created.json()["id"])
    for number, value in enumerate(("allowed", "only_when_alone")):
        _set_row(client, administrator, solo, "executable", value)
        change_set, head, _ = _propose(client, administrator, solo, [_tool(f"solo_tool_{number}")])
        _merged_ok(client, administrator, change_set, head)


def test_an_item_curator_keeps_a_shared_workflow(client: TestClient) -> None:
    project_id, administrator, administrator_id, contributor, step = _team(client)
    shared = _merged(client, administrator, project_id, administrator_id, [_create_workflow(step)])
    reference = str(at(shared, "items", 0, "new"))
    assigned = client.post(
        f"/api/projects/{project_id}/curators",
        headers=administrator,
        json={
            "user_id": administrator_id,
            "item_kind": "workflow",
            "item_id": reference.split("@", maxsplit=1)[0],
        },
    )
    assert assigned.status_code == 201, assigned.text

    change_set, head, _ = _propose(
        client, contributor, project_id, [_replace(client, contributor, reference, "Changed.")]
    )
    _assert_problem(_merge(client, contributor, change_set, head), 403, "permission_denied")


def test_the_projects_process_row_can_keep_own_work_for_curators(client: TestClient) -> None:
    project_id, administrator, _, contributor, step = _team(client)
    rules_path = f"/api/projects/{project_id}/settings"
    rules = client.get(rules_path, headers=administrator).json()["rules"]
    merge_rules = {
        **rules["merge_rules"],
        "process": {"contributor": "never", "project_administrator": "allowed"},
    }
    changed = client.put(
        rules_path,
        headers=administrator,
        json={"rules": {**rules, "merge_rules": merge_rules}, "reason": "Fictional."},
    )
    assert changed.status_code == 200, changed.text

    change_set, head, _ = _propose(client, contributor, project_id, [_create_workflow(step)])
    _assert_problem(_merge(client, contributor, change_set, head), 403, "permission_denied")
