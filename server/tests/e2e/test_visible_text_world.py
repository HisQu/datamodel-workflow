"""The visible-text checks' fictional world (tests/e2e/visible_text_world.py): its project's data
model is the one its accepted instance data was extracted with, and with the library's release
Workflow its walk's release step can start. Fictional people and content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import ProjectRole
from dmw.api.application import create_app
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.seeding import DmwApiClient
from tests.api.threads_setup import _ok
from tests.content.mongo_support import release_test_database
from tests.e2e.acceptance_demo import Demo, waiting_step
from tests.e2e.sandbox_seed import (
    CLARA,
    KONRAD,
    Account,
    Membership,
    administrator,
    approved_member,
    signed_in,
)
from tests.e2e.visible_text_world import MODEL, _stage, release_workflow, world_settings
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def _history(client: TestClient, world: ApiWorld) -> str:
    """The project's model versions and its change sets, for a failure to name."""
    project = f"/api/projects/{world.project_id}/content"
    versions = _ok(client.get(f"{project}/versions", headers=world.headers))
    change_sets = _ok(client.get(f"{project}/change-sets", headers=world.headers))
    return "\n".join(
        [
            "versions, newest first:",
            *(f"  {at(version, 'message')!r}" for version in each(versions)),
            "change sets:",
            *(f"  {at(item, 'state')} {at(item, 'title')!r}" for item in each(change_sets)),
        ]
    )


def test_the_newest_model_version_holds_the_module_the_accepted_data_uses(tmp_path: Path) -> None:
    """The world's statements are accepted instance data typed by its ontology module (`MODEL`),
    so the module is in the project's newest model version: what the Data model page shows by
    default (FR-MODEL-1), not only in the version the extraction ran at."""
    settings = world_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as client:
            world, _ = _stage(client)
            listing = _ok(
                client.get(
                    f"/api/projects/{world.project_id}/content/ontology/terms",
                    headers=world.headers,
                )
            )
            names = [at(module, "name") for module in each(listing, "modules")]
            assert MODEL[0].name in names, f"modules {names}\n{_history(client, world)}"
    finally:
        release_test_database(settings)


def _bearer(client: TestClient, account: Account) -> dict[str, str]:
    session = {"email": account.person.email, "password": account.password, "transport": "bearer"}
    started = _ok(client.post("/api/accounts/sessions", json=session), 201)
    return {"Authorization": f"Bearer {at(started, 'session_token')}"}


def test_whoever_may_not_release_starts_a_release_and_answers_its_first_step_today(
    tmp_path: Path,
) -> None:
    """Today's gap, found by the release screen's package (16 Nov): module A's `make_release`
    is asked when the release itself runs (F17; test_release_workflow.py), not when a Run that
    gives one starts or a person answers its release steps. Under the shipped defaults only
    project administrators may release (`release_roles`); a contributor still starts the
    library's "Release the knowledge data" over the API and answers its "what" step, which the
    web app refuses before the start (`useReleaseStartCheck`). A reader starts nothing."""
    settings = world_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as client:
            world, _ = _stage(client)
            release = release_workflow(world)
            project = world.project_id
            api = DmwApiClient(TestClientTransport(client))
            admin = signed_in(api, administrator(world))
            konrad = approved_member(admin, KONRAD, Membership(project, ProjectRole.CONTRIBUTOR))
            clara = approved_member(admin, CLARA, Membership(project, ProjectRole.READER))
            as_konrad = _bearer(client, konrad)
            overview = _ok(client.get(f"/api/projects/{project}", headers=as_konrad))
            assert "make_release" not in each(overview, "permitted_actions")

            content_version = admin.project_content(project).latest_version

            def start(key: str) -> JsonValue:
                return {
                    "title": "Release the fictional register",
                    "workflow": release,
                    "bindings": {
                        "content_version": content_version,
                        "corpus_version": None,
                        "subject": None,
                    },
                    "settings": None,
                    "client_request_id": f"release-{key}",
                }

            threads = f"/api/projects/{project}/threads"
            by_reader = client.post(threads, json=start("clara"), headers=_bearer(client, clara))
            assert by_reader.status_code == 403, by_reader.text
            thread = str(
                at(
                    _ok(client.post(threads, json=start("konrad"), headers=as_konrad), 201),
                    "thread_id",
                )
            )
            step = waiting_step(Demo(world, admin, project, "", ""), thread)
            assert at(step, "step_key") == "what"
            listed = _ok(
                client.get(
                    f"/api/projects/{project}/knowledge-data/extractions", headers=world.headers
                )
            )
            what: JsonValue = {
                "model_version": content_version.split("@")[1],
                "members": [str(at(listed, "items", 0, "source"))],
                "expected_latest_version": 0,
            }
            answer = {
                "answers_entry": step["request_entry"],
                "result": {
                    "output_kind": "value",
                    "value_kind": "release_request",
                    "value": what,
                    "digest": jcs_digest(what),
                },
                "client_request_id": "what-konrad",
            }
            answered = client.post(
                f"/api/threads/{thread}/human-inputs", json=answer, headers=as_konrad
            )
            assert answered.status_code == 201, answered.text
    finally:
        release_test_database(settings)
