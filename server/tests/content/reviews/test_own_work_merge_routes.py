"""Members merge their own routine process work (Johannes, 25 Nov, F-A: "Yes ofc that is
minimum!"; ADR-0028 amendment of 25 Nov, built provisionally, awaiting acceptance), over
MongoDB: a contributor who curates nothing merges their own new and changed Workflow alone;
an item someone else curates by an item-specific assignment, a tool, and a project whose
`process` row says `never` still need a curator. Fictional people and content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts.domain.permission_sets import SystemGroup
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
    _assert_problem,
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
    # Own work is a merge's alone: no approval or mark of the author's records it.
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


def test_an_item_curator_keeps_a_shared_workflow_and_a_tool_needs_curation(
    client: TestClient,
) -> None:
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

    change_set, head, _ = _propose(client, contributor, project_id, [_tool("tool_by_bo")])
    _assert_problem(_merge(client, contributor, change_set, head), 403, "permission_denied")

    # Beside their own Workflow, the tool still waits for a curator.
    change_set, head, items = _propose(
        client,
        contributor,
        project_id,
        [_tool("tool_beside"), _create_workflow(step, "Check another fictional draft")],
    )
    refused = _merge(client, contributor, change_set, head)
    _assert_problem(refused, 409, "review_approvals_missing")
    assert [item["item_id"] for item in refused.json()["details"]["uncovered_items"]] == [
        items["tool"]
    ]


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
