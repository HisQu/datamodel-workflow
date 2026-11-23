"""The `executable` merge rule applied by the author's column (ADR-0028-D3, accounts.md
ST-2, reviews.md R-2), over MongoDB: in a shared project, a project administrator's own
approval counts for their tool where their column allows it, a contributor's does not where
theirs does not, a second curator's always does, a Workflow beside a tool counts as before,
and the loader's merge follows the same rule. Fictional people and content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.accounts.domain.permission_sets import SystemGroup
from dmw.api.application import create_app
from dmw.content.process.tools import parse_tool
from dmw.seeding import DmwApiClient, SeedingFailedError
from dmw.seeding.loader_change_sets import merge_loader_change_set
from tests.api.project_groups import curate_kind
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_process_contract_routes import _human_step
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.content.versioning.test_change_set_routes import (
    ADMINISTRATOR_EMAIL,
    PASSWORD,
    READER_EMAIL,
    _assert_problem,
    _log_in,
    _project_with_member,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    import httpx2 as httpx
    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

STRICT = "only_when_alone"


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def _shared_project(
    client: TestClient, *, administrator_value: str, process_value: str | None = None
) -> tuple[str, dict[str, str], dict[str, str]]:
    """A project of its creator, a project administrator, and a contributor, both curating
    tools and Workflows; its `executable` row has `administrator_value` for administrators
    and `only_when_alone` for contributors. The headers of the administrator and the
    contributor."""
    project_id, administrator, administrator_id, _ = _project_with_member(
        client, SystemGroup.CONTRIBUTORS
    )
    contributor, contributor_id = _log_in(client, READER_EMAIL)
    for person in (administrator_id, contributor_id):
        for kind in ("tool", "workflow"):
            curate_kind(client, administrator, project_id, person, kind)
    rules_path = f"/api/projects/{project_id}/settings"
    rules = client.get(rules_path, headers=administrator).json()["rules"]
    merge_rules = {
        **rules["merge_rules"],
        "executable": {"contributor": STRICT, "project_administrator": administrator_value},
    }
    if process_value is not None:
        merge_rules["process"] = {"contributor": process_value, "project_administrator": "never"}
    if merge_rules != rules["merge_rules"]:
        changed = client.put(
            rules_path,
            headers=administrator,
            json={"rules": {**rules, "merge_rules": merge_rules}, "reason": "Fictional."},
        )
        assert changed.status_code == 200, changed.text
    return project_id, administrator, contributor


def _tool(name: str) -> dict[str, JsonValue]:
    content: dict[str, JsonValue] = parse_tool(TOOL_FILE.encode()).content.model_dump(
        mode="json", exclude_none=True
    )
    return {"operation": "create", "content": {**content, "name": name}}


def _propose(
    client: TestClient, headers: dict[str, str], project_id: str, edits: list[dict[str, JsonValue]]
) -> tuple[str, str, dict[str, str]]:
    """The change set's path, its head, and its item IDs by kind."""
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        headers=headers,
        json={"title": "Fictional tool change", "edits": edits},
    )
    assert proposed.status_code == 201, proposed.text
    body = proposed.json()
    items = {item["kind"]: item["item_id"] for item in body["items"]}
    return f"/api/content/change-sets/{body['change_set']['change_set_id']}", body["head"], items


def _approve(client: TestClient, headers: dict[str, str], change_set: str, head: str) -> object:
    approved = client.post(
        f"{change_set}/decisions",
        headers=headers,
        json={"kind": "approve", "reviewed_head": head, "comment": ""},
    )
    assert approved.status_code == 200, approved.text
    return approved.json()


def _merge(
    client: TestClient, headers: dict[str, str], change_set: str, head: str
) -> httpx.Response:
    return client.post(
        f"{change_set}/merge",
        headers=headers,
        json={"reviewed_head": head, "reason": "Fictional."},
    )


def _merged_ok(client: TestClient, headers: dict[str, str], change_set: str, head: str) -> None:
    merged = _merge(client, headers, change_set, head)
    assert merged.status_code == 200, merged.text
    assert merged.json()["review"]["change_set"]["state"] == "merged"


def test_an_administrators_own_approval_counts_for_their_tool_and_a_contributors_does_not(
    client: TestClient,
) -> None:
    project_id, administrator, contributor = _shared_project(client, administrator_value="allowed")

    # The administrator merges their own tool alone: their column allows it.
    change_set, head, _ = _propose(client, administrator, project_id, [_tool("tool_by_ada")])
    _merged_ok(client, administrator, change_set, head)

    # Their approval counts when someone else merges it, too.
    change_set, head, _ = _propose(client, administrator, project_id, [_tool("tool_by_ada_2")])
    _approve(client, administrator, change_set, head)
    _merged_ok(client, contributor, change_set, head)

    # The contributor's own approval does not count for their tool.
    change_set, head, items = _propose(client, contributor, project_id, [_tool("tool_by_bo")])
    review = _approve(client, contributor, change_set, head)
    assert [at(item, "item_id") for item in each(review, "summary", "uncovered")] == [items["tool"]]
    refused = _merge(client, contributor, change_set, head)
    _assert_problem(refused, 409, "review_approvals_missing")
    assert refused.json()["details"]["second_reviewer_items"] == [items["tool"]]

    # A second curator's approval lets it merge.
    _approve(client, administrator, change_set, head)
    _merged_ok(client, contributor, change_set, head)


def test_with_both_columns_strict_neither_authors_own_approval_counts(
    client: TestClient,
) -> None:
    project_id, administrator, contributor = _shared_project(client, administrator_value=STRICT)

    pairs = ((administrator, contributor), (contributor, administrator))
    for number, (author, other) in enumerate(pairs):
        change_set, head, items = _propose(
            client, author, project_id, [_tool(f"strict_tool_{number}")]
        )
        _approve(client, author, change_set, head)
        refused = _merge(client, author, change_set, head)
        _assert_problem(refused, 409, "review_approvals_missing")
        assert refused.json()["details"]["second_reviewer_items"] == [items["tool"]]
        _approve(client, other, change_set, head)
        _merged_ok(client, author, change_set, head)


def test_a_workflow_beside_a_tool_counts_as_before_and_the_tool_by_its_rule(
    client: TestClient,
) -> None:
    """The `process` row stays unapplied (ST-2): set to `never`, the contributor's own
    approval still covers their Workflow, while their tool waits for a second curator."""
    project_id, administrator, contributor = _shared_project(
        client, administrator_value="allowed", process_value="never"
    )
    _, administrator_id = _log_in(client, ADMINISTRATOR_EMAIL)
    step_view = _merged(
        client,
        administrator,
        project_id,
        administrator_id,
        [_human_step("Check our draft", ["text"])],
    )
    step = str(at(step_view, "items", 0, "new"))
    workflow: dict[str, JsonValue] = {
        "kind": "workflow",
        "name": "Check a fictional draft",
        "description": "",
        "structure": {"kind": "sequence"},
        "steps": [
            {
                "key": "check",
                "step": step,
                "role": "main",
                "start": "automatic",
                "input_bindings": {},
            }
        ],
        "exports": {},
        "derived_from": None,
    }
    change_set, head, items = _propose(
        client,
        contributor,
        project_id,
        [_tool("tool_beside"), {"operation": "create", "content": workflow}],
    )
    review = _approve(client, contributor, change_set, head)
    assert [at(item, "item_id") for item in each(review, "summary", "uncovered")] == [items["tool"]]
    refused = _merge(client, contributor, change_set, head)
    _assert_problem(refused, 409, "review_approvals_missing")
    assert refused.json()["details"]["second_reviewer_items"] == [items["tool"]]


def test_the_loaders_merge_follows_the_authors_column(client: TestClient) -> None:
    project_id, administrator, contributor = _shared_project(client, administrator_value="allowed")
    loaders = {}
    for email in (ADMINISTRATOR_EMAIL, READER_EMAIL):
        api = DmwApiClient(TestClientTransport(client))
        api.log_in(email, PASSWORD)
        loaders[email] = api

    change_set, _, _ = _propose(client, administrator, project_id, [_tool("loaded_by_ada")])
    merge_loader_change_set(loaders[ADMINISTRATOR_EMAIL], change_set.rsplit("/", 1)[1], "Seed.")
    assert client.get(change_set, headers=administrator).json()["change_set"]["state"] == "merged"

    change_set, _, _ = _propose(client, contributor, project_id, [_tool("loaded_by_bo")])
    with pytest.raises(SeedingFailedError, match="lack a curator"):
        merge_loader_change_set(loaders[READER_EMAIL], change_set.rsplit("/", 1)[1], "Seed.")
    assert client.get(change_set, headers=contributor).json()["change_set"]["state"] == "open"
