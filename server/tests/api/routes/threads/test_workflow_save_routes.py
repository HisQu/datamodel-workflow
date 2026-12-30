"""Spec: reviews.md R-8 over HTTP: a Run offers a save as a process schema only where it holds
an entry the save accepts, names those entries, and the save takes them and pins the step the Run
ran. Whoever may not read the Run is answered as by the Run itself. MongoDB, a fake connector,
no LLM; fictional project."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.account_signup import signed_in_invitee
from tests.api.routes.threads.test_requested_builtin_turns import api_world
from tests.api.threads_setup import accept_turn, connected_connector, message, receive_until
from tests.e2e.run_actions_world import _annotated
from tests.e2e.save_offer_world import FOCUS, checked_run, hand_filled_run, saved_questions
from tests.support import at, each
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from httpx2 import Response
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

__all__ = ["api_world"]


def _refusal(world: ApiWorld, thread_id: str) -> object:
    """Why the Run does not offer the save to its host; `None` where it does."""
    run = world.client.get(f"/api/threads/{thread_id}", headers=world.headers).json()
    (action,) = (
        action
        for action in each(run, "viewer", "actions")
        if at(action, "action") == "save_as_workflow"
    )
    return at(action, "refusal")


def _candidates(world: ApiWorld, thread_id: str) -> dict[str, JsonValue]:
    answered = world.client.get(
        f"/api/threads/{thread_id}/workflow-saves/candidates", headers=world.headers
    )
    assert answered.status_code == 200, answered.text
    body: dict[str, JsonValue] = answered.json()
    return body


def _saved(
    world: ApiWorld,
    thread_id: str,
    saved_at: object,
    entry: object,
    *,
    name: str = "Fictional marking",
    **more: JsonValue,
) -> Response:
    return world.client.post(
        f"/api/threads/{thread_id}/workflow-saves",
        json={
            "name": name,
            "saved_at": saved_at,
            "steps": [{"entry": entry, "key": None, "start": "on_request", **more}],
        },
        headers=world.headers,
    )


def test_a_run_that_did_nothing_yet_does_not_offer_a_save(api_world: ApiWorld) -> None:
    thread_id = str(api_world.thread_id)

    assert _refusal(api_world, thread_id) == "nothing_to_save"
    assert _candidates(api_world, thread_id)["candidates"] == []


def test_a_run_offers_its_tool_step_and_saves_it_pinned(api_world: ApiWorld) -> None:
    thread_id = checked_run(api_world)

    assert _refusal(api_world, thread_id) is None
    offer = _candidates(api_world, thread_id)
    (step,) = each(offer, "candidates")
    assert (at(step, "kind"), at(step, "tool"), at(step, "step_key")) == (
        "step_turn",
        True,
        "checks",
    )
    saved = _saved(api_world, thread_id, offer["saved_at"], at(step, "entry"))
    assert saved.status_code == 201, saved.text
    (pinned,) = each(saved.json(), "steps")
    assert at(pinned, "step") == at(step, "step")


def test_a_run_offers_its_agents_step_and_saves_it_pinned(api_world: ApiWorld) -> None:
    """The reply asked for with no message waiting completes and has no text to become a prompt:
    it is not offered, and its save is refused."""
    world = api_world
    with connected_connector(world) as connector:
        thread_id = _annotated(world, connector)
        run = f"/api/threads/{thread_id}"
        attached = world.client.post(
            f"{run}/attach", json={"connector_id": world.connector_id}, headers=world.headers
        )
        assert attached.status_code == 200, attached.text
        asked = world.client.post(
            f"{run}/turns", json={"kind": "reply", "client_request_id": "r"}, headers=world.headers
        )
        assert asked.status_code == 201, asked.text
        assert at(asked.json(), "payload", "covers") == []
        start = receive_until(connector, "turn.start")["payload"]
        assert isinstance(start, dict)
        accept_turn(connector, start)
        finished = finished_payload(str(start["turn_id"]), answer="Nothing was asked.")
        connector.send_text(message("turn.finished", finished))
        receive_until(connector, "turn.finished.ack")

    assert _refusal(world, thread_id) is None
    offer = _candidates(world, thread_id)
    (step,) = each(offer, "candidates")
    assert step == {
        "entry": at(step, "entry"),
        "kind": "step_turn",
        "tool": False,
        "step_key": "annotate",
        "step": at(step, "step"),
        "preview": "",
        "default_start": "on_request",
        "open_inputs": [],
        "given": [],
    }
    empty = _saved(world, thread_id, offer["saved_at"], at(asked.json(), "number"))
    assert (empty.status_code, at(empty.json(), "code")) == (422, "invalid_value"), empty.text
    saved = _saved(world, thread_id, offer["saved_at"], at(step, "entry"))
    assert saved.status_code == 201, saved.text
    entries = world.client.get(f"{run}/entries", headers=world.headers).json()
    (ran,) = (e for e in each(entries, "entries") if at(e, "number") == at(step, "entry"))
    (pinned,) = each(saved.json(), "steps")
    assert at(pinned, "step") == at(step, "step") == at(ran, "payload", "step")


def test_the_list_names_what_a_save_would_ask_for_in_the_readers_language(
    api_world: ApiWorld,
) -> None:
    thread_id = hand_filled_run(api_world)
    german = {**api_world.headers, "Accept-Language": "de"}
    path = f"/api/threads/{thread_id}/workflow-saves/candidates"
    listed = api_world.client.get(path, headers=german).json()
    write, compare = each(listed, "candidates")

    assert (at(write, "open_inputs"), at(write, "given")) == ([], [])
    assert at(compare, "open_inputs") == [
        {"name": "focus", "label": "Schwerpunkt", "filled_by": None},
        {"name": "note", "label": "Notiz", "filled_by": at(write, "entry")},
    ]
    kept = {"name": "focus", "label": "Schwerpunkt", "value": FOCUS, "kind": "text"}
    assert at(compare, "given") == [kept]
    saved = _saved(api_world, thread_id, at(listed, "saved_at"), at(compare, "entry"))
    assert saved.status_code == 201, saved.text
    where = (api_world, thread_id, at(listed, "saved_at"), at(compare, "entry"))
    refused = _saved(*where, keep=["note"])
    assert (refused.status_code, at(refused.json(), "code")) == (422, "invalid_value")
    saved = _saved(*where, name="Fictional keeping", keep=["focus"])
    assert saved.status_code == 201, saved.text
    assert saved_questions(api_world, api_world.project_id) == {
        "Save as Workflow: Fictional marking": ["compare.focus", "compare.note"],
        "Save as Workflow: Fictional keeping": [f'compare.focus = "{FOCUS}"', "compare.note"],
    }


def test_who_may_not_read_the_run_is_answered_as_by_the_run(api_world: ApiWorld) -> None:
    world = api_world
    outsider, _ = signed_in_invitee(
        world.client, world.headers, "olga.outside@example.invalid", "Olga Outside"
    )
    run = f"/api/threads/{world.thread_id}"
    answers = [
        world.client.get(path, headers=outsider)
        for path in (run, f"{run}/workflow-saves/candidates")
    ]

    assert [answer.status_code for answer in answers] == [404, 404]
    codes = {(at(a.json(), "code"), at(a.json(), "detail")) for a in answers}
    assert len(codes) == 1, "one refusal, the Run's own"
