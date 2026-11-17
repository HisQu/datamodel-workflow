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
from tests.support import at, each, through_entry

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from tests.e2e.sandbox_seed import Account

pytestmark = pytest.mark.mongo_integration


def _bearer(client: TestClient, account: Account) -> dict[str, str]:
    session = {"email": account.person.email, "password": account.password, "transport": "bearer"}
    started = _ok(client.post("/api/accounts/sessions", json=session), 201)
    return {"Authorization": f"Bearer {at(started, 'session_token')}"}


def _refused_releasing(details: object) -> None:
    assert at(details, "refusal") == "missing_permission", details
    assert at(details, "remedy", "needs") == "release", details


def _offered(client: TestClient, run: str, headers: dict[str, str]) -> dict[object, object]:
    """The Run's viewer actions for whoever `headers` sign in, by name."""
    seen = _ok(client.get(f"/api/threads/{run}", headers=headers))
    return {at(action, "action"): action for action in each(seen, "viewer", "actions")}


def _held_release_is_offered(
    client: TestClient, run: str, as_host: dict[str, str], as_releaser: dict[str, str]
) -> None:
    """The staged Run whose host may no longer release: the host, who is asked, gets the
    remedy; a releaser, who isn't, is told the host can't answer, and what the host lacks (the
    walk on 710adf694, fault 1), and may fork it."""
    to_host = _offered(client, run, as_host)
    _refused_releasing(to_host["answer_request"])
    assert at(to_host["post_message"], "refusal") is None, "the host writes in it"
    to_releaser = _offered(client, run, as_releaser)
    assert at(to_releaser["answer_request"], "refusal") == "host_lacks_permission"
    assert at(to_releaser["answer_request"], "remedy", "needs") == "release"
    assert at(to_releaser["fork"], "refusal") is None


def _fork_decision(
    client: TestClient, run: str, at_entry: int, headers: dict[str, str]
) -> dict[str, JsonValue]:
    preview = client.post(
        f"/api/threads/{run}/fork-preview", json={"at_entry": at_entry}, headers=headers
    )
    decision = _ok(preview)["decision"]
    assert isinstance(decision, dict)
    return decision


def _fork(client: TestClient, run: str, at_entry: int, headers: dict[str, str]) -> int:
    body: JsonValue = {
        "at_entry": at_entry,
        "title": "Fork of the fictional register",
        "bindings": None,
        "workflow": None,
        "continue_with_step": None,
        "client_request_id": f"fork-{run}-{at_entry}",
    }
    return client.post(f"/api/threads/{run}/fork", json=body, headers=headers).status_code


def _forks_are_decided_by_their_own_plan(
    client: TestClient,
    *,
    threads: str,
    start: JsonValue,
    release: str,
    as_releaser: dict[str, str],
    as_contributor: dict[str, str],
) -> None:
    """Sol's round on 2912df2bd, P2 1: a Run started without release steps, then switched to the
    release: a contributor may open its fork, and the preview decides each fork as the fork
    route does, by its own plan's process schema: open at the entry before the switch, refused
    with the remedy after it."""
    started = _ok(client.post(threads, json=start, headers=as_releaser), 201)
    run = str(at(started, "thread_id"))
    switch: JsonValue = {
        "event": "started",
        "workflow": release,
        "expected_last_entry_number": through_entry(started),
    }
    switched = _ok(
        client.post(f"/api/threads/{run}/workflow-actions", json=switch, headers=as_releaser), 201
    )
    after = at(switched, "number")
    assert isinstance(after, int)
    assert at(_offered(client, run, as_contributor)["fork"], "refusal") is None
    assert at(_fork_decision(client, run, 1, as_contributor), "allowed") is True
    _refused_releasing(_fork_decision(client, run, after, as_contributor))
    assert _fork(client, run, 1, as_contributor) == 201
    assert _fork(client, run, after, as_contributor) == 403


def test_only_people_who_may_release_start_the_library_release_and_answer_its_steps(
    tmp_path: Path,
) -> None:
    """Spec: Johannes, 17 Nov 09:07 (IM-DATA-MODEL, Releasing): only people who may release may
    start and answer a release Run; nobody finds out at its end. Module B names the library's
    release Workflow as one that gives a release; under the shipped defaults only project
    administrators may release (`release_roles`). Konrad contributes: the start's decision says
    beforehand that Konrad may not start it, and the start refuses Konrad, each for
    `make_release` with its remedy. On Bruno's Run the "what" step waits for Bruno, which is what
    Konrad is told and what refuses Konrad's answer (the walk on ba58c3c7c, fault 1); Konrad may
    open its fork, whose preview, a start of the release, refuses it with the remedy (fault 3;
    Sol's round on 2912df2bd, P2 1). Bruno answers it; Clara, who reads, starts nothing. On the
    Run Konrad hosts and may no longer answer, its host is given the remedy, and Bruno, who may
    answer, is told to fork it."""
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

        def start(key: str, workflow: str | None = release) -> JsonValue:
            return {
                "title": "Release the fictional register",
                "workflow": workflow,
                "bindings": bindings,
                "settings": None,
                "client_request_id": f"release-{key}",
            }

        threads = f"/api/projects/{project_id}/threads"
        question: JsonValue = {"workflow": release, "bindings": bindings}
        decided = client.post(f"{threads}/start-decision", json=question, headers=as_konrad)
        _refused_releasing(_ok(decided))
        allowed = client.post(f"{threads}/start-decision", json=question, headers=as_bruno)
        assert at(_ok(allowed), "allowed") is True
        reader = _bearer(client, accounts["reader"])
        by_reader = client.post(threads, json=start("reader"), headers=reader)
        assert by_reader.status_code == 403, by_reader.text
        by_konrad = client.post(threads, json=start("konrad"), headers=as_konrad)
        assert by_konrad.status_code == 403, by_konrad.text
        _refused_releasing(at(by_konrad.json(), "details"))

        thread = str(
            at(_ok(client.post(threads, json=start("bruno"), headers=as_bruno), 201), "thread_id")
        )
        step = waiting_step(demo, thread)
        assert at(step, "step_key") == "what"
        to_konrad = _offered(client, thread, as_konrad)
        assert at(to_konrad["answer_request"], "refusal") == "saved_not_host"
        assert at(to_konrad["answer_request"], "remedy") is None
        assert at(to_konrad["fork"], "refusal") is None
        _refused_releasing(_fork_decision(client, thread, 1, as_konrad))
        _forks_are_decided_by_their_own_plan(
            client,
            threads=threads,
            start=start("switched", None),
            release=release,
            as_releaser=as_bruno,
            as_contributor=as_konrad,
        )
        _held_release_is_offered(client, world.held_release, as_konrad, as_bruno)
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
        assert by_konrad.status_code == 409, by_konrad.text
        answered = client.post(inputs, json=answer("bruno"), headers=as_bruno)
        assert answered.status_code == 201, answered.text
