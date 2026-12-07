"""The process checks as the semantic gate, end to end over MongoDB (process-governance.md
PG-3, PG-5, ADR-0021): a project pinning the DMW library checks every change set that touches
a process item on its process graph with the library's process shapes and questions, in the
same check run. A failing check is an open finding the merging curator acknowledges; a
violation the change brings blocks the merge, one the project already held does not
(reviews.md R-3, Q-40 revised 29 Oct). The library is installed as every start installs it,
into the installation's own project (ADR-0037). Fictional items only."""

from __future__ import annotations

import time
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.seeding import DmwApiClient
from dmw.seeding.replay_titles import replayed_change_set_id
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP, ShippedLibraryWorld
from tests.api.test_dmw_library import _log_in_headers
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
)
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from httpx2 import Response
    from pydantic import JsonValue

pytestmark = pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)

PINNED_WITHIN_SECONDS: Final = 60.0
SHAPES_ITEM_ID: Final = "01a158ff-b22c-7065-9593-fedc1bdcf4b9"
UNDESCRIBED_PROMPT: Final[dict[str, JsonValue]] = {
    "kind": "prompt",
    "name": "Fictional prompt without a description",
    "text": "Read {document}.\n",
}


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_a_process_violation_is_an_open_finding_in_the_same_check_run(
    shipped_library_world: ShippedLibraryWorld,
) -> None:
    client = shipped_library_world.client
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    session = client.post(
        "/api/accounts/sessions",
        json={"email": CURATOR_EMAIL, "password": PASSWORD, "transport": "bearer"},
    ).json()
    headers = {"Authorization": f"Bearer {session['session_token']}"}
    # A name of its own: the shipped library world is shared, and no two active projects share one.
    created = client.post(
        "/api/projects", json={"name": "Fictional project with a violation"}, headers=headers
    )
    assert created.status_code == 201, created.text
    project_id = str(created.json()["id"])
    _wait_until_pinned(client, headers, project_id)
    proposed = api.propose_change_set(
        project_id,
        "Add a prompt without a description",
        [{"operation": "create", "content": UNDESCRIBED_PROMPT}],
    )
    change_set_id = proposed.change_set.change_set_id

    view = client.get(f"/api/content/change-sets/{change_set_id}", headers=headers).json()
    review = api.review(change_set_id)

    checks = view["checks"]
    assert checks["status"] == "fail"
    assert all(result["status"] != "fail" for result in checks["results"])
    process = checks["process"]
    assert process["status"] == "fail"
    # Reasoning comes first in both reports (F72), each under IDs of its own.
    model_ids = {result["check_id"] for result in checks["results"]}
    process_ids = [result["check_id"] for result in process["results"]]
    assert process_ids[:2] == ["process:consistency", "process:unsatisfiable_classes"]
    assert model_ids.isdisjoint(process_ids)
    # The library's process shapes check the project's change set (PG-5).
    (shapes,) = [r for r in process["results"] if r["check_id"].startswith(SHAPES_ITEM_ID)]
    assert any(
        finding["message"].startswith("PS-1:") and finding["severity"] == "violation"
        for finding in shapes["findings"]
    )
    assert shapes["check_id"] in review.open_findings.failing_check_ids
    assert review.open_findings.needs_acknowledgement


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_the_library_history_replays_merge_on_their_model_checks_alone(
    shipped_library_world: ShippedLibraryWorld,
) -> None:
    """A history's replay runs no process checks (`replays_recorded_history`): they would read
    today's process graph, which its recorded version was never checked on. Its model checks
    run and it merges. The library's history replays Workflows and steps, so before this every
    such replay stored process results nobody acted on."""
    client = shipped_library_world.client
    headers = _log_in_headers(client)
    library = shipped_library_world.starts.first.library
    merged = client.get(
        f"/api/projects/{library}/content/change-sets",
        params={"state": "merged", "limit": 1000},
        headers=headers,
    )
    assert merged.status_code == 200, merged.text
    replays = [
        str(entry["change_set_id"])
        for entry in merged.json()
        if replayed_change_set_id(str(entry["title"])) is not None
    ]
    assert replays, "The shipped library replays its history."
    for change_set_id in replays:
        view = client.get(f"/api/content/change-sets/{change_set_id}", headers=headers)
        assert view.status_code == 200, view.text
        checks = view.json()["checks"]
        assert checks["results"], change_set_id
        assert checks["process"] is None, change_set_id


def _wait_until_pinned(client: TestClient, headers: dict[str, str], project_id: str) -> None:
    """Return once the new project holds its bindings, which pin the DMW library
    (ADR-0037 D2)."""
    deadline = time.monotonic() + PINNED_WITHIN_SECONDS
    while True:
        listing = client.get(f"/api/projects/{project_id}/content/items", headers=headers)
        if listing.status_code == 200 and any(
            item["name"] == "Project bindings" for item in listing.json()["items"]
        ):
            return
        assert time.monotonic() < deadline, "The project did not pin the DMW library in time."
        time.sleep(0.2)


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_old_violations_never_block_a_clean_change_and_a_new_one_goes_back(
    shipped_library_world: ShippedLibraryWorld,
) -> None:
    """As on the live server after this change: a project already holds a prompt without a
    description, merged before violations blocked. A clean change still merges, with the
    acknowledgement as before; a change that brings a violation is refused whatever is
    acknowledged and is sent back; the editor's check says the same before saving."""
    client = shipped_library_world.client
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    session = client.post(
        "/api/accounts/sessions",
        json={"email": CURATOR_EMAIL, "password": PASSWORD, "transport": "bearer"},
    ).json()
    headers = {"Authorization": f"Bearer {session['session_token']}"}
    # A name of its own: the shipped library world is shared, and no two active projects share one.
    created = client.post(
        "/api/projects", json={"name": "Fictional project with old violations"}, headers=headers
    )
    project_id = str(created.json()["id"])
    _wait_until_pinned(client, headers, project_id)
    old = api.propose_change_set(
        project_id, "Before the rule", [{"operation": "create", "content": UNDESCRIBED_PROMPT}]
    )
    _merge_as_before_the_rule(client, old.change_set.change_set_id, old.head)

    clean = api.propose_change_set(
        project_id, "A described prompt", [{"operation": "create", "content": DESCRIBED_PROMPT}]
    )
    clean_review = _review(client, headers, clean.change_set.change_set_id)
    assert at(clean_review, "merge_blocks", "blocked") is False
    assert _rules(clean_review, "pre_existing") == ["PS-1"]
    merged = _merge(client, headers, clean_review)
    assert merged.status_code == 200, merged.text

    lossy = api.propose_change_set(
        project_id,
        "Another prompt without a description",
        [
            {
                "operation": "create",
                "content": {**UNDESCRIBED_PROMPT, "name": "Fictional second"},
            }
        ],
    )
    lossy_review = _review(client, headers, lossy.change_set.change_set_id)
    assert at(lossy_review, "merge_blocks", "blocked") is True
    assert _rules(lossy_review, "introduced") == ["PS-1"]
    refused = _merge(client, headers, lossy_review)
    assert refused.status_code == 409, refused.text
    assert refused.json()["code"] == "merge_blocked_by_shape_violations"
    sent_back = client.post(
        f"/api/content/change-sets/{lossy.change_set.change_set_id}/decisions",
        headers=headers,
        json={
            "kind": "request_changes",
            "reviewed_head": at(lossy_review, "review", "head"),
            "comment": at(
                lossy_review,
                "merge_blocks",
                "shape_violations",
                "introduced",
                0,
                "finding",
                "message",
            ),
        },
    )
    assert sent_back.status_code == 200, sent_back.text
    assert at(sent_back.json(), "review", "change_set", "state") == "sent_back"

    lossy_draft = _draft_check(client, headers, project_id, UNDESCRIBED_PROMPT)
    kept_draft = _draft_check(client, headers, project_id, DESCRIBED_PROMPT)
    assert [str(at(v, "finding", "message"))[:4] for v in each(lossy_draft, "introduced")] == [
        "PS-1"
    ]
    assert each(kept_draft, "introduced") == []


DESCRIBED_PROMPT: Final[dict[str, JsonValue]] = {
    **UNDESCRIBED_PROMPT,
    "name": "Fictional prompt with a description",
    "description": "Reads one fictional document.",
}


def _merge_as_before_the_rule(client: TestClient, change_set_id: str, head: str) -> None:
    """Merge without the review rules, as content merged before violations blocked is on
    the live server: the content module's own merge, below the review."""
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    client.portal.call(
        partial(
            resources.content.change_sets.merge_change_set,
            ChangeSetId.parse(change_set_id),
            reviewed_head=GitObjectId(head),
            actor=UserId.generate(),
            reason="Merged before the rule.",
        )
    )


def _review(client: TestClient, headers: dict[str, str], change_set_id: str) -> object:
    read = client.get(f"/api/content/change-sets/{change_set_id}/review", headers=headers)
    assert read.status_code == 200, read.text
    return read.json()


def _rules(review: object, which: str) -> list[str]:
    """The PS rule of each violation, `introduced` or `pre_existing`."""
    return [
        str(at(violation, "finding", "message")).split(":")[0]
        for violation in each(review, "merge_blocks", "shape_violations", which)
    ]


def _merge(client: TestClient, headers: dict[str, str], review: object) -> Response:
    checks, conflicts = at(review, "review", "checks"), at(review, "conflict_check")
    return client.post(
        f"/api/content/change-sets/{at(review, 'review', 'change_set', 'change_set_id')}/merge",
        headers=headers,
        json={
            "reviewed_head": at(review, "review", "head"),
            "reason": "Approved.",
            "acknowledgement": {
                "check_run_id": at(checks, "check_run_id") if checks is not None else None,
                "conflict_check_id": (
                    at(conflicts, "conflict_check_id") if conflicts is not None else None
                ),
                "note": "The old violation is known.",
            },
        },
    )


def _draft_check(
    client: TestClient, headers: dict[str, str], project_id: str, content: dict[str, JsonValue]
) -> object:
    checked = client.post(
        f"/api/projects/{project_id}/content/definitions/validate",
        headers=headers,
        json={"content": content, "check_shapes": True},
    )
    assert checked.status_code == 200, checked.text
    return at(checked.json(), "shapes")
