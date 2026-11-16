"""The vita walk's fictional world (tests/e2e/vita_world.py) as its release step finds it: the
library's "Release the knowledge data" is offered, and whoever may release, may not, or only
reads gets what today's server gives them. Fictional people and content only."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import ProjectRole
from dmw.api.application import create_app
from dmw.content.public.process import BaseType
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from tests.api.companion_captures_setup import capture_database
from tests.api.threads_setup import _ok
from tests.e2e.acceptance_demo import waiting_step
from tests.e2e.sandbox_seed import KONRAD, Account, Membership, approved_member
from tests.e2e.test_library_knowledge_runs import RELEASE
from tests.e2e.vita_world import stage
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration


def _bearer(client: TestClient, account: Account) -> dict[str, str]:
    session = {"email": account.person.email, "password": account.password, "transport": "bearer"}
    started = _ok(client.post("/api/accounts/sessions", json=session), 201)
    return {"Authorization": f"Bearer {at(started, 'session_token')}"}


def test_the_release_step_offers_the_library_release_and_today_lets_a_contributor_answer_it(
    tmp_path: Path,
) -> None:
    """Spec: the release walk of 16 Nov reached no release step. Here module B names the
    library's release Workflow as one that gives a release, Bruno may release and Clara starts
    nothing. Today's gap, found by the release screen's package: module A's `make_release` is
    asked when the release itself runs (F17; test_release_workflow.py), not when a Run that
    gives one starts or a person answers its release steps. Under the shipped defaults only
    project administrators may release (`release_roles`); a contributor still starts the
    release over the API and answers its "what" step, which the web app refuses before the
    start (`useReleaseStartCheck`)."""
    with capture_database(tmp_path) as settings, TestClient(create_app(settings)) as client:
        world = stage(client)
        project = world.project
        demo = project.demo
        project_id = demo.project_id
        release = project.library_reference(RELEASE)
        content_version = demo.latest()
        query = urlencode({"version": content_version.split("@")[1], "gives": BaseType.RELEASE})
        giving = demo.get(f"/projects/{project_id}/content/workflows-giving?{query}")
        assert release in giving, giving

        def may_release(account: Account) -> bool:
            overview = _ok(
                client.get(f"/api/projects/{project_id}", headers=_bearer(client, account))
            )
            return "make_release" in each(overview, "permitted_actions")

        konrad = approved_member(demo.api, KONRAD, Membership(project_id, ProjectRole.CONTRIBUTOR))
        assert may_release(world.seed.accounts["releaser"])
        assert not may_release(konrad)

        def start(key: str) -> JsonValue:
            bindings: dict[str, JsonValue] = {
                "content_version": content_version,
                "corpus_version": None,
                "subject": None,
            }
            return {
                "title": "Release the fictional register",
                "workflow": release,
                "bindings": bindings,
                "settings": None,
                "client_request_id": f"release-{key}",
            }

        threads = f"/api/projects/{project_id}/threads"
        reader = _bearer(client, world.seed.accounts["reader"])
        by_reader = client.post(threads, json=start("reader"), headers=reader)
        assert by_reader.status_code == 403, by_reader.text
        as_konrad = _bearer(client, konrad)
        started = _ok(client.post(threads, json=start("konrad"), headers=as_konrad), 201)
        thread = str(at(started, "thread_id"))
        step = waiting_step(demo, thread)
        assert at(step, "step_key") == "what"
        what: JsonValue = {
            "model_version": content_version.split("@")[1],
            "members": [world.accepted],
            "expected_latest_version": 0,
        }
        result = {
            "output_kind": "value",
            "value_kind": "release_request",
            "value": what,
            "digest": jcs_digest(what),
        }
        answer = {
            "answers_entry": step["request_entry"],
            "result": result,
            "client_request_id": "what-konrad",
        }
        answered = client.post(
            f"/api/threads/{thread}/human-inputs", json=answer, headers=as_konrad
        )
        assert answered.status_code == 201, answered.text
