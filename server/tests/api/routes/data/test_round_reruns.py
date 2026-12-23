"""Spec (the owner, 15 Dec: "They send a message to the text field, that gets staged, the admin
take that and rerun it on their connector and that shoudl feel seemless"; "the fork is then put
back to the reader after the admin has run that"): a reader of a round writes what is wrong or
missing and sends it; it reaches no agent and no other reader. The round's lead reruns it in one
action: a fork of the Run that made the result, at its review, hosted on the lead's connector,
its agent sent the reader's items. Without a connector of the lead's online nothing is forked.
The result the agent records comes back to that reader alone, through the round, and the
reader's next items continue the same line. MongoDB; the fake connector answers `draft.read`.
Readers need nothing beyond View (the owner, 15 Dec: "peopel with just reader roles in the
project be able to do the workshop workflow"). Fictional people and text only."""

from __future__ import annotations

import csv
import io
from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import SystemGroup
from dmw.data import KNOWLEDGE_DATA_CURATION_KIND
from tests.api.draft_support import draft_text, draft_tool
from tests.api.project_groups import curate_kind, project_group_id
from tests.api.routes.data.knowledge_world import member, ok
from tests.api.routes.data.test_instance_data_drafts import _statement, written_entry
from tests.api.routes.data.test_instance_data_fork_talks import _results_of
from tests.api.routes.data.test_instance_data_routes import PREFIX_LINES
from tests.api.routes.data.test_instance_data_talks import _finish
from tests.api.routes.data.test_reading_round_routes import _label_list
from tests.api.routes.threads.test_threads_routes import _started_turn
from tests.api.test_pinned_library_reads import _merged
from tests.api.threads_setup import accept_turn, connected_connector, receive_until
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration
pytest_plugins = ("tests.api.routes.data.test_instance_data_talks",)  # its `talk_world`

MESSAGE: Final = "The cleric's office is missing (Office)."


def _document(world: ApiWorld, path: str, headers: dict[str, str]) -> dict[str, JsonValue]:
    return ok(world.client.get(f"{path}/documents/1", headers=headers))


def _waiting_result(world: ApiWorld) -> str:
    """The world's Run, its agent step done and its review waiting: its one result."""
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        accept_turn(connector, start)
        token = str(at(start, "mcp", "token"))
        draft = draft_text([_statement("ortwin")], PREFIX_LINES)
        submitted = draft_tool(world, connector, token, "submit_instance_data", draft)
        assert submitted["isError"] is False, submitted
        _finish(connector, start)
        written_entry(world, "human_step_requested")
    (source,) = _results_of(world, world.thread_id)
    return source


def _readers_view_only(world: ApiWorld) -> None:
    """The world project's Readers group narrowed to the View grant alone."""
    readers = project_group_id(world.client, world.headers, world.project_id, SystemGroup.READERS)
    view_only = {"grants": [{"permission": "view"}], "reason": None}
    narrowed = world.client.put(
        f"/api/accounts/groups/{readers}/grants", headers=world.headers, json=view_only
    )
    assert narrowed.status_code == 204, narrowed.text


def _opened_round(world: ApiWorld, source: str, *annotators: str) -> str:
    """A round over the result, its lead the world's administrator: its path."""
    client, lead, project = world.client, world.headers, world.project_id
    lead_id = str(at(ok(client.get("/api/accounts/sessions/current", headers=lead)), "user", "id"))
    curate_kind(client, lead, project, lead_id, KNOWLEDGE_DATA_CURATION_KIND)
    errors, slots = (
        str(at(each(_merged(client, lead, project, lead_id, [edit]), "items")[0], "new"))
        for edit in (_label_list("Errors", "wrong_value"), _label_list("Slots", "office"))
    )
    opening = {
        "title": "Fictional round",
        "annotators": list(annotators),
        "documents": [{"sources": [source]}],
        "error_types": errors,
        "slot_types": slots,
    }
    rounds = f"/api/projects/{project}/knowledge-data/reading-rounds"
    opened = ok(client.post(rounds, headers=lead, json=opening), 201)
    return f"/api/knowledge-data/reading-rounds/{at(opened, 'round_id')}"


def _agent_answers(fork: ApiWorld, leads: WebSocketTestSession) -> dict[str, JsonValue]:
    """The talk's turn on the lead's connector, answered with a corrected result: its start."""
    talk = receive_until(leads, "turn.start")["payload"]
    assert isinstance(talk, dict)
    accept_turn(leads, talk)
    corrected = draft_text(
        [
            _statement("ortwin"),
            {
                "turtle": 'entity:ortwin ex:name "Ortwin, cleric" .',
                "evidence": [{"segment_path": "head", "quote": "cleric"}],
            },
        ],
        PREFIX_LINES,
    )
    token = str(at(talk, "mcp", "token"))
    submitted = draft_tool(fork, leads, token, "submit_instance_data", corrected)
    assert submitted["isError"] is False, submitted
    _finish(leads, talk)
    # The review asks again after the talk's output; the next rerun forks there.
    output = int(str(written_entry(fork, "step_output")["number"]))
    written_entry(fork, "human_step_requested", after=output)
    return talk


def test_a_readers_sent_items_are_rerun_by_the_lead_and_come_back_to_that_reader_alone(
    talk_world: ApiWorld,
) -> None:
    world = talk_world
    client, lead = world.client, world.headers
    source = _waiting_result(world)
    rita, rita_id = member(world, "rita.lesefeld@example.invalid", SystemGroup.READERS)
    theo, theo_id = member(world, "theo.textfeld@example.invalid", SystemGroup.READERS)
    _readers_view_only(world)  # judging, commenting and sending need no more than View
    path = _opened_round(world, source, rita_id, theo_id)
    sent = f"{path}/documents/1/sent"

    assert client.put(sent, headers=rita).status_code == 422, "nothing written, nothing to send"
    ok(
        client.put(
            f"{path}/documents/1/verdicts", headers=rita, json={"number": 1, "verdict": "accept"}
        )
    )
    # A comment on marked words keeps where they lie, so her page draws it there again.
    comment = {
        "description": "The cleric's office is missing.",
        "quote": "cleric",
        "place": {"start": 8, "end": 14},
        "slot_type": "office",
    }
    reading = {"missing": [comment], "seconds_added": 5}
    ok(client.put(f"{path}/documents/1/reading", headers=rita, json=reading))
    (own,) = each(_document(world, path, rita), "readings")
    assert each(own, "missing") == [comment]
    ok(client.put(sent, headers=rita))
    assert [at(s, "annotator") for s in each(_document(world, path, lead), "sent")] == [rita_id]
    assert each(_document(world, path, theo), "sent") == [], "another reader's items stay theirs"

    rerun = {"reader": rita_id, "message": MESSAGE, "client_request_id": "rerun-1"}
    offline = client.post(f"{path}/documents/1/reruns", headers=lead, json=rerun)
    assert offline.status_code == 409, offline.text
    assert at(offline.json(), "code") == "connector_offline"
    forks = client.get(f"/api/threads/{world.thread_id}/forks", headers=lead)
    assert forks.json() == [], "refused before anything is forked"

    with connected_connector(world) as leads:
        taken = ok(client.post(f"{path}/documents/1/reruns", headers=lead, json=rerun), 201)
        assert at(taken, "talk_sent") is True, taken
        run = str(at(taken, "run"))
        fork = replace(world, thread_body=ok(client.get(f"/api/threads/{run}", headers=lead)))
        talk = _agent_answers(fork, leads)
        (returned,) = _results_of(world, run)

        for reads_it in (rita, lead):
            ok(client.get(path, headers=reads_it))  # a round with a rerun still reads
        (back,) = each(_document(world, path, rita), "reruns")
        assert (at(back, "run"), at(back, "result"), at(back, "working")) == (run, returned, False)
        assert each(_document(world, path, theo), "reruns") == [], "blind stays blind"
        withdrawn = client.delete(sent, headers=rita)
        assert withdrawn.status_code == 409, "taken: no longer hers to withdraw"

        # Sent again, the reader's items continue the same line: the next fork is of the rerun.
        ok(client.put(sent, headers=rita))
        again = {**rerun, "client_request_id": "rerun-2"}
        second = ok(client.post(f"{path}/documents/1/reruns", headers=lead, json=again), 201)
        parent = at(ok(client.get(f"/api/threads/{at(second, 'run')}", headers=lead)), "parent")

    assert MESSAGE in str(at(talk, "input")), "the agent reads the reader's items"
    assert str(parent).startswith(f"{run}#")
    exported = client.get(f"{path}/export", headers=lead, params={"table": "missing_items"})
    (row,) = csv.DictReader(io.StringIO(exported.text))
    assert row["description"] == "The cleric's office is missing."
    assert row["staged_at"] != "", "when she sent it"
    assert row["rerun"] == at(second, "run"), "the rerun that took what she sent last"
