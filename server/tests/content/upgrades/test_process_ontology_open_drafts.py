"""Open and sent-back change sets moved by the DMW process ontology 1.0.0 upgrade, end to end
over MongoDB and Git with full pin admission (V13, V21):
- a draft changing a definition with untouched bindings carries its library pin move in the
  same commit, passes admission, keeps the rest of its bindings intact, and merges;
- an unmovable draft is left untouched with one structured warning without a traceback naming
  the project, change set, head, error code and problems, while later drafts still move;
- for an already-migrated project with unmoved drafts, the next start moves them once and a
  further start changes nothing.

Fictional projects and items only."""

from __future__ import annotations

import json
import logging
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.content.process.definition_rules import UNRESOLVED_REFERENCE
from dmw.content.project.item_kinds import ProjectItemKind, item_path
from dmw.content.upgrades.process_ontology_1.preflight import UpgradeState
from dmw.content.upgrades.process_ontology_1.upgrade import SYSTEM_CHANGE_TITLE
from dmw.content.versioning.ports import CommitDescription, WriteFile
from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.seeding import DmwApiClient
from dmw.seeding.loader_change_sets import merge_loader_change_set
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.upgrades.release_2 import (
    STEP_FILE,
    STEP_ID,
    WORKFLOW_ID,
    content_of,
    file_bytes,
    workflow_file,
)
from tests.content.upgrades.upgrade_runs import (
    admit_every_pin,
    installation_standing_of,
    latest_of,
    merged_change_set,
    new_project,
    stored_by_a_release_2_server,
    upgrade_of,
)
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.api.resources import ApplicationResources
    from dmw.content.upgrades.process_ontology_1.preflight import ProjectPreflight

pytestmark = pytest.mark.mongo_integration

BINDINGS_ID: Final = "019a1111-0000-7000-8000-000000000031"
NOTES_ID: Final = "019a1111-0000-7000-8000-000000000032"
SECOND_WORKFLOW_ID: Final = "019a1111-0000-7000-8000-000000000033"
FOREIGN_STEP_ID: Final = "019a1111-0000-7000-8000-000000000034"
BINDINGS_DESCRIPTION: Final = "Fictional project bindings kept intact."


def _bindings(
    module: str, libraries: dict[str, JsonValue], roles: dict[str, JsonValue] | None = None
) -> JsonValue:
    body: dict[str, JsonValue] = {"module": module, "libraries": libraries}
    if roles is not None:
        body["roles"] = roles
    return {
        "kind": "artifact",
        "name": "Project bindings",
        "description": BINDINGS_DESCRIPTION,
        "media_type": "application/json",
        "schema": "dmw-bindings/1",
        "derived_from": [],
        "content": body,
    }


def _release_2_library_and_project(
    api: DmwApiClient, client: TestClient, *, second_workflow: bool = False
) -> tuple[str, str, str]:
    """A release-2 library and pinning project; `(library_id, project_id, old_step_ref)`."""
    library_id = new_project(api, "Fictional release 2 library")
    with stored_by_a_release_2_server(client):
        merged_change_set(
            api,
            library_id,
            "Fictional library release 2",
            [
                {"operation": "create", "content": _bindings("library", {})},
                {"operation": "create", "item_id": STEP_ID, "content": content_of(STEP_FILE)},
            ],
        )
    old_lib_version = latest_of(api, library_id)
    old_step_ref = api.item_reference(library_id, STEP_ID)
    assert old_step_ref is not None
    project_id = new_project(api, "Fictional pinning project")
    notes: JsonValue = {
        "kind": "artifact",
        "name": "Fictional notes",
        "description": "Bound to notes.",
        "media_type": "application/json",
        "schema": "fictional-notes/1",
        "derived_from": [],
        "content": {"note": "Fictional"},
    }
    edits: list[JsonValue] = [
        {"operation": "create", "item_id": NOTES_ID, "content": notes},
        {
            "operation": "create",
            "item_id": BINDINGS_ID,
            "content": _bindings("project", {library_id: old_lib_version}, {"notes": NOTES_ID}),
        },
        {
            "operation": "create",
            "item_id": WORKFLOW_ID,
            "content": content_of(workflow_file(old_step_ref)),
        },
    ]
    if second_workflow:
        second = {**workflow_file(old_step_ref), "item_id": SECOND_WORKFLOW_ID, "name": "Second"}
        edits.append(
            {"operation": "create", "item_id": SECOND_WORKFLOW_ID, "content": content_of(second)}
        )
    with stored_by_a_release_2_server(client):
        merged_change_set(api, project_id, "Fictional project pinning library", edits)
    return library_id, project_id, old_step_ref


def _upgrade_both(
    client: TestClient, library_id: str, project_id: str, actor: str
) -> dict[ProjectId, ProjectPreflight]:
    assert client.portal is not None
    return client.portal.call(
        partial(
            upgrade_of(client).upgrade_installation,
            [ProjectId.parse(library_id), ProjectId.parse(project_id)],
            actor=UserId.parse(actor),
            admission=admit_every_pin,
            standing=installation_standing_of(client),
        )
    )


def _propose_workflow_draft(
    api: DmwApiClient, project_id: str, item_id: str, step_pin: str, description: str
) -> tuple[str, str]:
    """Propose a draft replacing `item_id` (leaving bindings untouched); `(change_set_id, head)`."""
    ref = api.item_reference(project_id, item_id)
    assert ref is not None
    name = "Name a port" if item_id == WORKFLOW_ID else "Second"
    body = {**workflow_file(step_pin), "item_id": item_id, "name": name, "description": description}
    proposed = api.propose_change_set(
        project_id,
        f"Fictional draft: {description}",
        [
            {
                "operation": "replace",
                "item_id": item_id,
                "content": content_of(body),
                "based_on": ref.split("@", 1)[1],
            }
        ],
    )
    return proposed.change_set.change_set_id, proposed.head


def _reviewed_items(api: DmwApiClient, change_set_id: str) -> dict[str, dict[str, JsonValue]]:
    review = api.review(change_set_id).review
    return {
        item.item_id: json.loads(api.item_file(str(item.new)))
        for item in review.items
        if item.new is not None
    }


def _first_step_pin(workflow: dict[str, JsonValue]) -> JsonValue:
    steps = workflow["steps"]
    assert isinstance(steps, list)
    assert isinstance(steps[0], dict)
    return steps[0]["step"]


def _bindings_body(bindings: dict[str, JsonValue]) -> dict[str, JsonValue]:
    body = bindings["content"]
    assert isinstance(body, dict)
    return body


def _send_back(api: DmwApiClient, change_set_id: str, head: str) -> None:
    api.json(
        "POST",
        f"/content/change-sets/{change_set_id}/decisions",
        json_body={"kind": "request_changes", "reviewed_head": head, "comment": "Fictional note."},
    )


def _hold_system_changes(api: DmwApiClient, project_id: str) -> None:
    settings_body = api.json("GET", f"/projects/{project_id}/settings")
    assert isinstance(settings_body, dict)
    rules = settings_body["rules"]
    assert isinstance(rules, dict)
    api.json(
        "PUT",
        f"/projects/{project_id}/settings",
        json_body={
            "rules": {**rules, "installation_merges_system_changes": False},
            "reason": "Fictional: hold system change for curator merge.",
        },
    )


def test_an_open_draft_changing_a_definition_moves_its_untouched_bindings_pin(
    client: TestClient,
) -> None:
    """Spec: Contract A & D(1): a project with an open draft that changes a definition pinning
    a library item and leaves bindings untouched moves in one commit carrying the library pin
    move, passes pin admission, keeps everything else in its bindings intact, and merges."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    library_id, project_id, old_step_ref = _release_2_library_and_project(api, client)
    draft_id, draft_head = _propose_workflow_draft(
        api, project_id, WORKFLOW_ID, old_step_ref, "Curator's draft edit of the Workflow."
    )

    results = _upgrade_both(client, library_id, project_id, user.id)

    assert results[ProjectId.parse(library_id)].state is UpgradeState.CURRENT
    assert results[ProjectId.parse(project_id)].state is UpgradeState.CURRENT
    review = api.review(draft_id)
    assert review.review.head != draft_head
    assert review.open_findings.check_run_missing is False
    assert review.open_findings.failing_check_ids == []
    new_library_version = latest_of(api, library_id)
    new_step_ref = api.item_reference(library_id, STEP_ID)
    assert new_step_ref is not None
    assert new_step_ref != old_step_ref

    items = _reviewed_items(api, draft_id)
    assert set(items) == {WORKFLOW_ID, BINDINGS_ID}
    assert _first_step_pin(items[WORKFLOW_ID]) == new_step_ref
    assert items[WORKFLOW_ID]["description"] == "Curator's draft edit of the Workflow."
    assert items[BINDINGS_ID]["description"] == BINDINGS_DESCRIPTION
    assert _bindings_body(items[BINDINGS_ID])["libraries"] == {library_id: new_library_version}
    assert _bindings_body(items[BINDINGS_ID])["roles"] == {"notes": NOTES_ID}
    # Untouched bindings moved to the exact same blob as main, so bindings never conflicts on merge.
    assert api.item_reference(project_id, BINDINGS_ID) == next(
        str(item.new) for item in review.review.items if item.item_id == BINDINGS_ID
    )


def _step_entry(key: str, step: str) -> dict[str, JsonValue]:
    return {"input_bindings": {}, "key": key, "role": "main", "start": "on_request", "step": step}


def _commit_unadmitted_workflow(
    client: TestClient,
    *,
    change_set_id: str,
    expected_head: str,
    actor: str,
    lib_step_ref: str,
    foreign_step_ref: str,
) -> str:
    """Write a draft commit directly to Git (as an older server before strict admission could)
    pinning both a stale library step and an unadmitted step from an unpinned project."""
    resources: ApplicationResources = client.app_state["application_resources"]
    assert client.portal is not None
    broken_workflow: dict[str, JsonValue] = {
        **workflow_file(lib_step_ref),
        "item_id": WORKFLOW_ID,
        "description": "Draft pinning an unavailable step.",
        "steps": [
            _step_entry("from_lib", lib_step_ref),
            _step_entry("from_other", foreign_step_ref),
        ],
    }
    raw = file_bytes(broken_workflow)
    head = client.portal.call(
        partial(
            resources.content.change_sets.commit_to_change_set,
            ChangeSetId.parse(change_set_id),
            expected_head=GitObjectId.parse(expected_head),
            changes=(
                WriteFile(item_path(ProjectItemKind.WORKFLOW, ItemId.parse(WORKFLOW_ID)), raw),
            ),
            description=CommitDescription(
                message="Pre-admission draft", author=UserId.parse(actor)
            ),
        )
    )
    return str(head)


def test_an_unmovable_draft_warns_and_does_not_stop_later_drafts(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    """Spec: Contract B & D(2): with two open drafts where the first visited cannot be moved,
    the second is still moved, the first is left untouched, and one warning without a traceback
    names the project, the first change set, its head, the error code and the problems."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    library_id, project_id, old_step_ref = _release_2_library_and_project(
        api, client, second_workflow=True
    )
    foreign_project = new_project(api, "Fictional unpinned project")
    merged_change_set(
        api,
        foreign_project,
        "Fictional foreign step",
        [
            {
                "operation": "create",
                "item_id": FOREIGN_STEP_ID,
                "content": content_of(
                    {**STEP_FILE, "item_id": FOREIGN_STEP_ID, "instructions": "Plain foreign step."}
                ),
            }
        ],
    )
    foreign_step = api.item_reference(foreign_project, FOREIGN_STEP_ID)
    assert foreign_step is not None

    # Open the valid draft first so the broken draft (opened second, listed newest-first) is
    # visited BEFORE the valid draft.
    good_id, good_head = _propose_workflow_draft(
        api, project_id, SECOND_WORKFLOW_ID, old_step_ref, "Valid draft."
    )
    broken_id, broken_initial_head = _propose_workflow_draft(
        api, project_id, WORKFLOW_ID, old_step_ref, "Initial broken draft."
    )
    broken_head = _commit_unadmitted_workflow(
        client,
        change_set_id=broken_id,
        expected_head=broken_initial_head,
        actor=user.id,
        lib_step_ref=old_step_ref,
        foreign_step_ref=foreign_step,
    )
    assert [c.change_set_id for c in api.change_sets(project_id, state="open")] == [
        broken_id,
        good_id,
    ]

    with caplog.at_level(logging.WARNING):
        _upgrade_both(client, library_id, project_id, user.id)

    # Answer first: the second draft was still moved and passes admission.
    assert api.review(good_id).review.head != good_head
    new_step_ref = api.item_reference(library_id, STEP_ID)
    assert new_step_ref is not None
    good_items = _reviewed_items(api, good_id)
    assert _first_step_pin(good_items[SECOND_WORKFLOW_ID]) == new_step_ref
    assert _bindings_body(good_items[BINDINGS_ID])["libraries"] == {
        library_id: latest_of(api, library_id)
    }

    # The broken draft stays untouched; no anonymous event-handler failure; one warning without
    # traceback naming project, change set, head, error code and problems.
    assert api.review(broken_id).review.head == broken_head
    assert [
        r for r in caplog.records if r.name == "dmw.kernel.events" and r.levelno >= logging.ERROR
    ] == []
    warnings = [
        r
        for r in caplog.records
        if r.name.startswith("dmw.content.upgrades.process_ontology_1")
        and r.levelno == logging.WARNING
        and getattr(r, "dmw_fields", {}).get("change_set") == broken_id
    ]
    assert len(warnings) == 1
    assert warnings[0].exc_info is None
    fields: object = getattr(warnings[0], "dmw_fields", None)
    assert isinstance(fields, dict)
    assert fields["project"] == project_id
    assert fields["change_set"] == broken_id
    assert fields["head"] == broken_head
    assert fields["error_code"] == "definition_invalid"
    problems = str(fields.get("problems", ""))
    assert "edits.0.content.steps.1.step" in problems
    assert UNRESOLVED_REFERENCE in problems


def _stage_held_migration_with_drafts(
    client: TestClient,
) -> tuple[str, str, str, tuple[str, str], tuple[str, str]]:
    """Create a release-2 library and pinning project with an open draft and a sent-back draft,
    then run the upgrade with system changes held so a curator can merge it before the next boot."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    library_id, project_id, old_step_ref = _release_2_library_and_project(
        api, client, second_workflow=True
    )
    open_draft = _propose_workflow_draft(api, project_id, WORKFLOW_ID, old_step_ref, "Open draft.")
    sent_back = _propose_workflow_draft(
        api, project_id, SECOND_WORKFLOW_ID, old_step_ref, "Sent-back draft."
    )
    _send_back(api, *sent_back)
    _hold_system_changes(api, project_id)
    results = _upgrade_both(client, library_id, project_id, user.id)
    assert results[ProjectId.parse(project_id)].state is UpgradeState.UPGRADABLE
    (system_change,) = [
        c for c in api.change_sets(project_id, state="open") if c.title == SYSTEM_CHANGE_TITLE
    ]
    return library_id, project_id, system_change.change_set_id, open_draft, sent_back


def test_a_later_start_moves_unmoved_drafts_once_and_is_idempotent(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Spec: Contract C & D(3): for an already-migrated project with unmoved open and sent-back
    drafts, the next start moves them once, and a further start changes nothing."""
    settings = mongo_test_settings(tmp_path)
    try:
        with running_application(tmp_path, restartable=settings) as client:
            library_id, project_id, system_id, (open_id, open_head), (sb_id, sb_head) = (
                _stage_held_migration_with_drafts(client)
            )

        # Restart 1: merge the system change before startup upgrade runs (leaving drafts
        # unmoved), then run the next start's upgrade to recover them.
        with TestClient(create_app(settings)) as restarted:
            api = DmwApiClient(TestClientTransport(restarted))
            user = api.log_in(CURATOR_EMAIL, PASSWORD)
            merge_loader_change_set(api, system_id, SYSTEM_CHANGE_TITLE)
            assert api.review(open_id).review.head == open_head
            assert api.review(sb_id).review.head == sb_head
            recovered = _upgrade_both(restarted, library_id, project_id, user.id)
            assert recovered[ProjectId.parse(project_id)].state is UpgradeState.CURRENT

            open_after = api.review(open_id).review
            sb_after = api.review(sb_id).review
            assert open_after.head != open_head
            assert sb_after.head != sb_head
            assert sb_after.change_set.state == "sent_back"
            new_step_ref = api.item_reference(library_id, STEP_ID)
            new_lib = latest_of(api, library_id)
            assert new_step_ref is not None
            for draft_id, wf_id in ((open_id, WORKFLOW_ID), (sb_id, SECOND_WORKFLOW_ID)):
                items = _reviewed_items(api, draft_id)
                assert _first_step_pin(items[wf_id]) == new_step_ref
                assert _bindings_body(items[BINDINGS_ID])["libraries"] == {library_id: new_lib}
            post_id, post_head = _propose_workflow_draft(
                api, project_id, WORKFLOW_ID, new_step_ref, "After move."
            )
            merged_before = [c.change_set_id for c in api.change_sets(project_id, state="merged")]

        # Restart 2: idempotent — neither moved draft nor the post-migration draft changes.
        with (
            caplog.at_level(logging.INFO, logger="dmw.content.upgrades.process_ontology_1"),
            TestClient(create_app(settings)) as again,
        ):
            api = DmwApiClient(TestClientTransport(again))
            user = api.log_in(CURATOR_EMAIL, PASSWORD)
            caplog.clear()
            second = _upgrade_both(again, library_id, project_id, user.id)
            assert second[ProjectId.parse(project_id)].state is UpgradeState.CURRENT
            assert api.review(open_id).review.head == open_after.head
            assert api.review(sb_id).review.head == sb_after.head
            assert api.review(post_id).review.head == post_head
            assert [
                c.change_set_id for c in api.change_sets(project_id, state="merged")
            ] == merged_before
            assert any(
                "Process ontology 1.0.0: nothing to upgrade" in r.getMessage()
                for r in caplog.records
            )
    finally:
        release_test_database(settings)
