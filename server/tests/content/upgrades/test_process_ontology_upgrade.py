"""The move to the DMW process ontology 1.0.0 through DMW's own versioning, end to end over
MongoDB (V13, V15, V21): a project on release 2 gets one system change, "Process ontology
1.0.0", merged through the review's merge, in which every item that named an old term gets
its next version and every pin of a replaced version moves; its open change sets move with
it; a second run changes nothing; a system change its review refuses stays open with its
findings; and the installation replays the library's history into its own project, leaving
a library that needs no system change. Fictional projects and items only."""

from __future__ import annotations

import json
from functools import partial
from typing import TYPE_CHECKING, Final
from unittest.mock import Mock

import pytest

from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.content.upgrades.process_ontology_1.currentness import needs_next_version
from dmw.content.upgrades.process_ontology_1.preflight import UpgradeState
from dmw.content.upgrades.process_ontology_1.upgrade import SYSTEM_CHANGE_TITLE
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.seeding import DmwApiClient
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.loader_change_sets import merge_loader_change_set
from tests.api.library_extraction import LIBRARY
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP, ShippedLibraryStarts
from tests.content.fictional_definitions import note_step
from tests.content.upgrades.release_2 import (
    QUESTION_FILE,
    QUESTION_ID,
    RELEASE_2_SHAPES,
    SHAPES_ID,
    STEP_FILE,
    STEP_ID,
    WORKFLOW_ID,
    content_of,
    shapes,
    workflow_file,
)
from tests.content.upgrades.upgrade_runs import (
    latest_of,
    merged_change_set,
    new_project,
    run,
    runs,
    stale_items,
    stored_by_a_release_2_server,
    upgrade_of,
)
from tests.seed.seed_files import item_file_codec
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
)

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.api.resources import ApplicationResources
    from dmw.content.public.versioning import ChangeSetRecord

pytestmark = pytest.mark.mongo_integration


def _release_2_project(api: DmwApiClient, client: TestClient) -> str:
    """A step whose prose names old terms, a Workflow pinning it, a shape and a question in
    release 2's terms."""
    project_id = new_project(api, "Fictional release 2")
    with stored_by_a_release_2_server(client):
        _release_2_items(api, project_id)
    return project_id


def _release_2_items(api: DmwApiClient, project_id: str) -> None:
    merged_change_set(
        api,
        project_id,
        "Fictional release 2 items",
        [
            {"operation": "create", "item_id": STEP_ID, "content": content_of(STEP_FILE)},
            {
                "operation": "create",
                "item_id": SHAPES_ID,
                "content": shapes("Fictional step uses", RELEASE_2_SHAPES),
            },
            {
                "operation": "create",
                "item_id": QUESTION_ID,
                "content": content_of(QUESTION_FILE),
            },
        ],
    )
    step = api.item_reference(project_id, STEP_ID)
    assert step is not None
    merged_change_set(
        api,
        project_id,
        "Fictional Workflow",
        [
            {
                "operation": "create",
                "item_id": WORKFLOW_ID,
                "content": content_of(workflow_file(step)),
            }
        ],
    )


def test_a_release_2_project_moves_in_one_system_change(client: TestClient) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = _release_2_project(api, client)
    assert stale_items(api, project_id, latest_of(api, project_id))
    # An open change set on the earlier basis, editing the step.
    step = api.item_reference(project_id, STEP_ID)
    assert step is not None
    edited = {**STEP_FILE, "instructions": "Say which dmwp:Port is missing."}
    open_change = api.propose_change_set(
        project_id,
        "Fictional open edit",
        [
            {
                "operation": "replace",
                "item_id": STEP_ID,
                "content": content_of(edited),
                "based_on": step.split("@", 1)[1],
            }
        ],
    )

    moved = run(client, project_id, user.id)

    assert moved.state is UpgradeState.CURRENT
    latest = latest_of(api, project_id)
    assert stale_items(api, project_id, latest) == []
    merged = api.change_sets(project_id, state="merged")
    assert [change.title for change in merged].count(SYSTEM_CHANGE_TITLE) == 1
    # The Workflow pins the step's next version, made in the same change.
    workflow = api.item_reference(project_id, WORKFLOW_ID)
    assert workflow is not None
    pinned = json.loads(api.item_file(workflow))["steps"][0]["step"]
    assert pinned == api.item_reference(project_id, STEP_ID)
    assert pinned != step
    # The open change set got the same rewrite of the item it changed; the items it leaves
    # as they were come from `main` when it merges.
    review = api.review(open_change.change_set.change_set_id)
    assert review.review.head != open_change.head
    changed = [item.new for item in review.review.items]
    assert [item.item_id for item in review.review.items] == [STEP_ID]
    codec = item_file_codec()
    assert not any(needs_next_version(api.item_file(str(new)), codec) for new in changed)

    # The review's merge admitted it, and holds the installation's decision.
    system = next(change for change in merged if change.title == SYSTEM_CHANGE_TITLE)
    assert [
        (decision["kind"], decision["reviewer"])
        for decision in _decisions(api, system.change_set_id)
    ] == [("merge", user.id)]

    # A second run finds nothing to do.
    assert run(client, project_id, user.id).state is UpgradeState.CURRENT
    again = api.change_sets(project_id, state="merged")
    assert [change.title for change in again].count(SYSTEM_CHANGE_TITLE) == 1
    assert latest_of(api, project_id) == latest


def test_the_move_skips_a_proposal_not_ready_and_moves_the_others(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: quality lead S4's fix-1 decision (1 Nov, provisional): a change set whose
    proposal isn't ready takes no commit but its own first write, so the move leaves it to
    its own retry and still moves the open change sets opened before and after it."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = _release_2_project(api, client)
    step = api.item_reference(project_id, STEP_ID)
    assert step is not None
    edited = {**STEP_FILE, "instructions": "Say which dmwp:Port is missing."}
    edit: JsonValue = {
        "operation": "replace",
        "item_id": STEP_ID,
        "content": content_of(edited),
        "based_on": step.split("@", 1)[1],
    }
    propose = partial(api.propose_change_set, project_id, edits=[edit])
    before = propose("Fictional edit before")
    with monkeypatch.context() as patch:  # It stops in its checks, before it is ready.
        patch.setattr(ProjectChangeSetService, "run_checks", Mock(side_effect=RuntimeError("stop")))
        with pytest.raises(SeedingFailedError, match="500 internal_error"):
            propose("Fictional pending edit", client_key="fictional pending")
    after = propose("Fictional edit after")
    listed = {change.title for change in api.change_sets(project_id, state="open")}
    assert "Fictional pending edit" not in listed, "a pending proposal is its retry's alone"
    pending = _open_keyed(client, project_id, "fictional pending")
    assert pending.last_keyed_commit is None, "a keyed proposal keys its commit once ready"
    pending_head = api.review(str(pending.change_set_id)).review.head

    run(client, project_id, user.id)

    assert api.review(str(pending.change_set_id)).review.head == pending_head
    for opened in (before, after):
        assert api.review(opened.change_set.change_set_id).review.head != opened.head


def _open_keyed(client: TestClient, project_id: str, client_key: str) -> ChangeSetRecord:
    """The open change set proposed under `client_key`, found by its key as its retry finds
    it (D-11): no list offers a proposal that isn't ready."""
    resources: ApplicationResources = client.app_state["application_resources"]
    content = resources.content

    async def found() -> ChangeSetRecord:
        change_set_id = await content.project_change_sets.open_keyed_change_set(
            ProjectId.parse(project_id), client_key
        )
        assert change_set_id is not None
        return await content.change_sets.change_set(change_set_id)

    assert client.portal is not None
    return client.portal.call(found)


def _decisions(api: DmwApiClient, change_set_id: str) -> list[dict[str, JsonValue]]:
    """The review decisions on the change set, newest first."""
    review = api.json("GET", f"/content/change-sets/{change_set_id}/review")
    assert isinstance(review, dict)
    decisions = review["decisions"]
    assert isinstance(decisions, list)
    return [decision for decision in decisions if isinstance(decision, dict)]


def _stored_as_it_is(
    client: TestClient, api: DmwApiClient, project_id: str, actor: str, edits: list[JsonValue]
) -> None:
    """Items as a release 2 server stored them, whatever its checks found: merged by the
    change-set primitive, which no review admits now."""
    resources: ApplicationResources = client.app_state["application_resources"]
    assert client.portal is not None
    proposed = api.propose_change_set(project_id, "Fictional stored items", edits)
    with stored_by_a_release_2_server(client):
        client.portal.call(
            partial(
                resources.content.change_sets.merge_change_set,
                ChangeSetId.parse(proposed.change_set.change_set_id),
                reviewed_head=GitObjectId.parse(proposed.head),
                actor=UserId.parse(actor),
                reason="Fictional stored items",
            )
        )


INCONSISTENT_MODULE: Final = """@prefix ex: <https://example.invalid/letters#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ex:Monk a owl:Class . ex:Monastery a owl:Class .
ex:Monk owl:disjointWith ex:Monastery .
ex:gerold a ex:Monk , ex:Monastery .
"""
_FAILING_QUESTION: Final[JsonValue] = {
    "kind": "competency_question",
    "question": "Is there a fictional abbey?",
    "sparql": "ASK { <https://example.invalid/letters#Abbey> ?p ?o }",
    "expected_result": {"kind": "boolean", "value": True},
    "example_answer": "Yes: the abbey of the fictional letters.",
    "tags": ["fictional"],
}


@pytest.mark.parametrize(
    "blocker",
    [
        {"operation": "create", "content": _FAILING_QUESTION},
        {
            "operation": "create",
            "content": {
                "kind": "ontology_module",
                "name": "Letters",
                "turtle": INCONSISTENT_MODULE,
            },
        },
    ],
    ids=["unacknowledged-failing-check", "inconsistent-model"],
)
def test_a_system_change_its_review_refuses_stays_open_with_its_findings(
    client: TestClient, blocker: JsonValue
) -> None:
    """The review's merge rules hold for the installation too: a check that fails needs a
    curator's acknowledgement, and an inconsistent data model never merges. The system
    change stays open for its curators, and the project waits for it."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = new_project(api, "Fictional project under review")
    step: JsonValue = {"operation": "create", "item_id": STEP_ID, "content": content_of(STEP_FILE)}
    _stored_as_it_is(client, api, project_id, user.id, [step, blocker])
    before = latest_of(api, project_id)

    assert ProjectId.parse(project_id) not in runs(client, project_id, user.id)

    assert latest_of(api, project_id) == before
    system = [
        change
        for change in api.change_sets(project_id, state="open")
        if change.title == SYSTEM_CHANGE_TITLE
    ]
    assert len(system) == 1
    assert api.review(system[0].change_set_id).open_findings.failing_check_ids
    assert _decisions(api, system[0].change_set_id) == []
    assert client.portal is not None
    with pytest.raises(DmwError, match="waiting for its move"):
        client.portal.call(upgrade_of(client).require_runnable, ProjectId.parse(project_id))


def test_a_project_that_keeps_system_changes_for_its_curators_waits_for_them(
    client: TestClient,
) -> None:
    """MA-C1 (Johannes, 2026-10-28: "accepted as default and configurable in permissions"):
    with the project's rule `installation_merges_system_changes` off, the installation
    proposes its system change and leaves it open; the project waits until a curator
    merges it, and its open change sets then move with it."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = _release_2_project(api, client)
    step = api.item_reference(project_id, STEP_ID)
    assert step is not None
    open_change = api.propose_change_set(
        project_id,
        "Fictional open edit",
        [
            {
                "operation": "replace",
                "item_id": STEP_ID,
                "content": content_of(
                    {**STEP_FILE, "instructions": "Say which dmwp:Port is missing."}
                ),
                "based_on": step.split("@", 1)[1],
            }
        ],
    )
    settings = api.json("GET", f"/projects/{project_id}/settings")
    assert isinstance(settings, dict)
    rules = settings["rules"]
    assert isinstance(rules, dict)
    assert rules["installation_merges_system_changes"] is True
    api.json(
        "PUT",
        f"/projects/{project_id}/settings",
        json_body={
            "rules": {**rules, "installation_merges_system_changes": False},
            "reason": "Fictional: our curators merge system changes.",
        },
    )

    assert run(client, project_id, user.id).state is UpgradeState.UPGRADABLE

    system = [
        change
        for change in api.change_sets(project_id, state="open")
        if change.title == SYSTEM_CHANGE_TITLE
    ]
    assert len(system) == 1
    assert _decisions(api, system[0].change_set_id) == []
    assert client.portal is not None
    with pytest.raises(DmwError, match="waiting for its move"):
        client.portal.call(upgrade_of(client).require_runnable, ProjectId.parse(project_id))
    assert api.review(open_change.change_set.change_set_id).review.head == open_change.head
    # Before any start, the hold names the system change it waits for, for its curators.
    hold = api.json("GET", f"/projects/{project_id}/threads/start-hold")
    assert isinstance(hold, dict)
    assert hold["waits_for_curators"] is False
    assert hold["change_set_id"] == str(system[0].change_set_id)

    merge_loader_change_set(api, system[0].change_set_id, SYSTEM_CHANGE_TITLE)

    client.portal.call(upgrade_of(client).require_runnable, ProjectId.parse(project_id))
    assert api.json("GET", f"/projects/{project_id}/threads/start-hold") is None
    moved = api.review(open_change.change_set.change_set_id).review
    assert moved.head != open_change.head
    codec = item_file_codec()
    assert not any(needs_next_version(api.item_file(str(item.new)), codec) for item in moved.items)


CITATION_ID: Final = "019a1111-0000-7000-8000-000000000021"
DERIVED_ID: Final = "019a1111-0000-7000-8000-000000000022"
NOTE_ID: Final = "019a1111-0000-7000-8000-000000000023"


def test_a_version_named_in_prose_or_an_artifact_stays_as_it_is(client: TestClient) -> None:
    """PG-5: the system change moves the pins a definition's structured fields name, so the
    project is current afterwards. A description and a value an artifact records that name the
    replaced version keep it, and so does the lineage an item records, an artifact's
    `derived_from` among them (FR-WF-7, PK-12 Sol R3-3), and a text a step declares as an
    input's default, read against the release 2 project's own data types (C1-01): neither
    artifact nor that step gets a next version."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = new_project(api, "Fictional citations")
    with stored_by_a_release_2_server(client):
        merged_change_set(
            api,
            project_id,
            "Fictional step",
            [{"operation": "create", "item_id": STEP_ID, "content": content_of(STEP_FILE)}],
        )
        step = api.item_reference(project_id, STEP_ID)
        assert step is not None
        citation: dict[str, JsonValue] = {
            "kind": "artifact",
            "name": "Fictional citation",
            "description": "Cites a step version.",
            "media_type": "application/json",
            "schema": "fictional-citation/1",
            "derived_from": [],
            "content": {"citation": step},
        }
        merged_change_set(
            api,
            project_id,
            "Fictional Workflow and citation",
            [
                {
                    "operation": "create",
                    "item_id": WORKFLOW_ID,
                    "content": content_of({**workflow_file(step), "description": step}),
                },
                {"operation": "create", "item_id": CITATION_ID, "content": citation},
                {
                    "operation": "create",
                    "item_id": DERIVED_ID,
                    "content": {**citation, "name": "Fictional notes", "derived_from": [step]},
                },
                {
                    "operation": "create",
                    "item_id": NOTE_ID,
                    "content": note_step("Note the step", "text", step).model_dump(
                        mode="json", by_alias=True
                    ),
                },
            ],
        )
    cited = api.item_reference(project_id, CITATION_ID)
    noted = api.item_reference(project_id, NOTE_ID)

    assert run(client, project_id, user.id).state is UpgradeState.CURRENT

    workflow = api.item_reference(project_id, WORKFLOW_ID)
    assert workflow is not None
    moved = json.loads(api.item_file(workflow))
    assert moved["steps"][0]["step"] == api.item_reference(project_id, STEP_ID) != step
    assert moved["description"] == step
    assert api.item_reference(project_id, CITATION_ID) == cited
    derived = api.item_reference(project_id, DERIVED_ID)
    assert derived is not None
    assert json.loads(api.item_file(derived))["derived_from"] == [step]
    assert api.item_reference(project_id, NOTE_ID) == noted


@pytest.mark.library_install
@pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)
def test_the_installation_replays_the_library_history_into_its_own_project(
    shipped_library_starts: ShippedLibraryStarts,
) -> None:
    """The seed load is the library's system change (V21): at a start, the installation
    replays the library's history, which passes through release 2's held states, into the
    DMW project, which only it changes; `items/` brings every item, shapes and questions
    included, to 1.0.0, so it needs no system change."""
    first = shipped_library_starts.first
    assert len(first.merged_change_sets) >= len(list((LIBRARY / "history").glob("*.json")))
    assert first.process_ontology is UpgradeState.CURRENT
