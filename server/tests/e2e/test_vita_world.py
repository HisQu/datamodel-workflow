"""The vita walk's fictional world (tests/e2e/vita_world.py) as its release step finds it: the
library's "Release the knowledge data" is offered, and only whoever may release starts it and
answers its steps. Fictional people and content only."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.content.public.process import BaseType
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from tests.api.companion_captures_setup import capture_database
from tests.api.threads_setup import _ok
from tests.e2e.acceptance_demo import waiting_step
from tests.e2e.test_library_knowledge_runs import RELEASE
from tests.e2e.vita_world import stage
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from tests.e2e.sandbox_seed import Account

pytestmark = pytest.mark.mongo_integration


def _bearer(client: TestClient, account: Account) -> dict[str, str]:
    session = {"email": account.person.email, "password": account.password, "transport": "bearer"}
    started = _ok(client.post("/api/accounts/sessions", json=session), 201)
    return {"Authorization": f"Bearer {at(started, 'session_token')}"}


def test_only_people_who_may_release_start_the_library_release_and_answer_its_steps(
    tmp_path: Path,
) -> None:
    """Spec: Johannes, 17 Nov 09:07 (IM-DATA-MODEL, Releasing): only people who may release may
    start and answer a release Run; nobody finds out at its end. Module B names the library's
    release Workflow as one that gives a release; under the shipped defaults only project
    administrators may release (`release_roles`). Konrad contributes: the start's decision says
    before that he may not start it, the start refuses him, and on Bruno's Run its viewer and the
    answer route refuse him the "what" step, each for `make_release` with its remedy. Bruno
    answers it; Clara, who reads, starts nothing."""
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
        accounts = world.seed.accounts

        def may_release(account: Account) -> bool:
            overview = _ok(
                client.get(f"/api/projects/{project_id}", headers=_bearer(client, account))
            )
            return "make_release" in each(overview, "permitted_actions")

        assert may_release(accounts["releaser"])
        assert not may_release(accounts["contributor"])
        as_bruno = _bearer(client, accounts["releaser"])
        as_konrad = _bearer(client, accounts["contributor"])
        bindings: dict[str, JsonValue] = {
            "content_version": content_version,
            "corpus_version": None,
            "subject": None,
        }

        def start(key: str) -> JsonValue:
            return {
                "title": "Release the fictional register",
                "workflow": release,
                "bindings": bindings,
                "settings": None,
                "client_request_id": f"release-{key}",
            }

        def refused_releasing(details: object) -> None:
            assert at(details, "refusal") == "missing_permission", details
            assert at(details, "remedy", "needs") == "release", details

        threads = f"/api/projects/{project_id}/threads"
        question: JsonValue = {"workflow": release, "bindings": bindings}
        decided = client.post(f"{threads}/start-decision", json=question, headers=as_konrad)
        refused_releasing(_ok(decided))
        allowed = client.post(f"{threads}/start-decision", json=question, headers=as_bruno)
        assert at(_ok(allowed), "allowed") is True
        reader = _bearer(client, accounts["reader"])
        by_reader = client.post(threads, json=start("reader"), headers=reader)
        assert by_reader.status_code == 403, by_reader.text
        by_konrad = client.post(threads, json=start("konrad"), headers=as_konrad)
        assert by_konrad.status_code == 403, by_konrad.text
        refused_releasing(at(by_konrad.json(), "details"))

        thread = str(
            at(_ok(client.post(threads, json=start("bruno"), headers=as_bruno), 201), "thread_id")
        )
        step = waiting_step(demo, thread)
        assert at(step, "step_key") == "what"
        seen = _ok(client.get(f"/api/threads/{thread}", headers=as_konrad))
        offered = {at(action, "action"): action for action in each(seen, "viewer", "actions")}
        refused_releasing(offered["answer_request"])
        what: JsonValue = {
            "model_version": content_version.split("@")[1],
            "members": [world.accepted],
            "expected_latest_version": 0,
        }

        def answer(key: str) -> JsonValue:
            return {
                "answers_entry": step["request_entry"],
                "result": {
                    "output_kind": "value",
                    "value_kind": "release_request",
                    "value": what,
                    "digest": jcs_digest(what),
                },
                "client_request_id": f"what-{key}",
            }

        inputs = f"/api/threads/{thread}/human-inputs"
        by_konrad = client.post(inputs, json=answer("konrad"), headers=as_konrad)
        assert by_konrad.status_code == 403, by_konrad.text
        refused_releasing(at(by_konrad.json(), "details"))
        answered = client.post(inputs, json=answer("bruno"), headers=as_bruno)
        assert answered.status_code == 201, answered.text
