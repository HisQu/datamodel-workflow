"""Johannes, 9 Dec 16:02: "we also need thread visibility controls for subannotators so that they
can't see the threads of each other when we do this". A project switches See others' Runs off
for its Contributors: each of them then lists, opens, searches and follows live only the Runs
they started, host or wrote in; a curator and the project's administrators still see every Run,
and a project that switched nothing off is as before (PRV-141).
Fictional people and data only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from tests.api.project_groups import leave_project_group, project_group_id
from tests.api.run_members import Member, start_run, switch_off
from tests.api.threads_setup import (
    ENTRY,
    SERVER_ORIGIN,
    ApiWorld,
    build_api_world,
    connected_connector,
    pair_connector,
    receive_until,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import at, each, facts_of, through_entry, workflow_of

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from dmw.kernel.config import DmwSettings

pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def settings(tmp_path: Path) -> Iterator[DmwSettings]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=f"""
        [threads.connector_hub]
        public_origin = "{SERVER_ORIGIN}"
        [threads.live_updates]
        session_recheck_seconds = 1
    """,
    )
    try:
        yield settings
    finally:
        release_test_database(settings)


@pytest.fixture
def world(settings: DmwSettings) -> Iterator[ApiWorld]:
    with TestClient(create_app(settings)) as client:
        yield build_api_world(client)


def _talk(world: ApiWorld, member: Member, text: str, workflow: str | None = None) -> str:
    """A Run the administrator starts, free or from `workflow`, and makes live on their
    connector; the member writes in it, and so has written in a Run they neither started nor
    host."""
    title = "Fictional talk" if workflow is None else "Fictional reading"
    thread_id = start_run(world, world.headers, title, workflow)
    with connected_connector(world):
        attached = world.client.post(
            f"/api/threads/{thread_id}/attach",
            json={"connector_id": world.connector_id},
            headers=world.headers,
        )
        assert attached.status_code == 200, attached.text
        _say(world, member, thread_id, text)
    return thread_id


def _fork(world: ApiWorld, headers: dict[str, str], title: str, parent: str) -> str:
    forked = world.client.post(
        f"/api/threads/{parent}/fork",
        json={
            "at_entry": 1,
            "title": title,
            "bindings": None,
            "workflow": None,
            "continue_with_step": None,
            "client_request_id": f"fork-{title.replace(' ', '-')}",
        },
        headers=headers,
    )
    assert forked.status_code == 201, forked.text
    return str(forked.json()["thread_id"])


def _hand_over(world: ApiWorld, thread_id: str, member: Member) -> None:
    """The host hands the Run to the member at their request: the hand-off's entry is the
    host's, so the member hosts it without having written in it."""
    client = world.client
    connector_id, private_key = pair_connector(client, member.headers)
    online = replace(world, connector_id=connector_id, private_key=private_key)
    with connected_connector(online):
        asked = client.post(
            f"/api/threads/{thread_id}/host-requests",
            json={"connector_id": connector_id},
            headers=member.headers,
        )
        assert asked.status_code == 201, asked.text
        thread = client.get(f"/api/threads/{thread_id}", headers=world.headers).json()
        approved = client.post(
            f"/api/host-offers/{asked.json()['offer_id']}/approve",
            json={"expected_last_entry_number": through_entry(thread)},
            headers=world.headers,
        )
        assert approved.status_code == 200, approved.text


def _say(world: ApiWorld, member: Member, thread_id: str, text: str) -> None:
    said = world.client.post(
        f"/api/threads/{thread_id}/messages",
        json={"text": text, "client_message_id": f"{member.user_id}:{text.replace(' ', '-')}"},
        headers=member.headers,
    )
    assert said.status_code == 201, said.text


def _two_documents(world: ApiWorld) -> str:
    """The bound corpus with a second document; its new version."""
    corpus, version = str(at(world.thread_body, "facts", "bindings", "corpus_version")).split("@")
    imported = world.client.post(
        f"/api/corpora/{corpus}/imports",
        json={
            "mode": "upsert",
            "expected_version": version,
            "segmentation": None,
            "documents": [{"key": "1/2", "text": f"{ENTRY} Twice.", "metadata": {}}],
        },
        headers=world.headers,
    )
    assert imported.status_code == 200, imported.text
    return str(at(imported.json(), "version"))


def _planned_batch(world: ApiWorld, corpus_version: str, key: str = "fictional-batch") -> str:
    """A batch over the corpus's two documents, planned by whom `world` signs in and whose
    connector is connected; it lists its Runs."""
    facts = facts_of(world.thread_body)
    planned = world.client.post(
        f"/api/projects/{world.project_id}/batches",
        headers=world.headers,
        json={
            "title": "Fictional batch",
            "workflow": workflow_of(world.thread_body),
            "content_version": at(facts, "bindings", "content_version"),
            "corpus_version": corpus_version,
            "scope": {"corpus": "bound"},
            "settings": {
                "concurrency": 1,
                "human_steps": "queue",
                "change_sets": {"mode": "per_item"},
            },
            "thread_settings": facts["settings"],
            "connector_id": world.connector_id,
            "client_request_id": key,
        },
    )
    assert planned.status_code == 201, planned.text
    return str(at(planned.json(), "batch_id"))


def _control(world: ApiWorld, batch: str, control: str) -> None:
    done = world.client.post(f"/api/batches/{batch}/{control}", headers=world.headers)
    assert done.status_code == 200, done.text


def _project_batches(world: ApiWorld, member: Member, **page: str | int) -> dict[str, JsonValue]:
    listed = world.client.get(
        f"/api/projects/{world.project_id}/batches", params=page, headers=member.headers
    )
    assert listed.status_code == 200, listed.text
    body: dict[str, JsonValue] = listed.json()
    return body


def _starters(listed: dict[str, JsonValue]) -> dict[str, str]:
    """Each listed batch and who started it."""
    lines = [*each(listed, "unfinished"), *each(listed, "finished")]
    return {str(at(line, "batch_id")): str(at(line, "created_by")) for line in lines}


def _listed(world: ApiWorld, member: Member, **following: str) -> set[str]:
    listed = world.client.get(
        f"/api/projects/{world.project_id}/threads", params=following, headers=member.headers
    )
    assert listed.status_code == 200, listed.text
    return {str(at(line, "thread_id")) for line in each(listed.json())}


def _counted(world: ApiWorld, member: Member, item: str) -> object:
    counted = world.client.get(
        f"/api/projects/{world.project_id}/threads/count",
        params={"workflow": item},
        headers=member.headers,
    )
    assert counted.status_code == 200, counted.text
    return at(counted.json(), "count")


def _recent(world: ApiWorld, member: Member, item: str) -> object:
    recent = world.client.post(
        f"/api/projects/{world.project_id}/threads/recent-workflows",
        json={"among": [item], "limit": 3},
        headers=member.headers,
    )
    assert recent.status_code == 200, recent.text
    return at(recent.json(), "workflows")


def _found(world: ApiWorld, member: Member, query: str) -> set[str]:
    found = world.client.get("/api/search/threads", params={"query": query}, headers=member.headers)
    assert found.status_code == 200, found.text
    return {str(at(hit, "thread_id")) for hit in each(found.json())}


def _output_refusal(world: ApiWorld, headers: dict[str, str], output: str) -> str:
    """Why the bindings may not bind this Run entry as an output: binding one reads it."""
    bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(bindings, dict)
    asked = world.client.post(
        f"/api/projects/{world.project_id}/threads/start-workflows",
        json={"bindings": {**bindings, "context_outputs": [output]}},
        headers=headers,
    )
    assert asked.status_code == 422, asked.text
    return str(at(asked.json(), "details", "rule"))


def _live(world: ApiWorld, member: Member) -> WebSocketTestSession:
    return world.client.websocket_connect(
        f"/api/threads/live?dmw_session={member.session_tag}",
        headers={"origin": "http://testserver", "cookie": member.cookie},
    )


def test_an_annotator_without_see_others_runs_reaches_only_their_own_runs(
    world: ApiWorld,
) -> None:
    client = world.client
    bea = Member(world, "Bea", SystemGroup.CONTRIBUTORS)
    cleo = Member(world, "Cleo", SystemGroup.CONTRIBUTORS)
    dan = Member(world, "Dan", SystemGroup.READERS, SystemGroup.CURATORS)
    talk = _talk(world, bea, "A fictional remark")
    beas = _fork(world, bea.headers, "Fictional heron notes", talk)
    cleos = _fork(world, cleo.headers, "Fictional heron survey", talk)
    _say(world, cleo, cleos, "A fictional egret")
    hosted = _fork(world, world.headers, "Fictional pond notes", talk)
    _hand_over(world, hosted, bea)
    every = {world.thread_id, talk, beas, cleos, hosted}
    # Nothing switched off: everyone reads every Run, as before.
    assert _listed(world, bea) >= every
    assert _found(world, bea, "heron") == {beas, cleos}

    switch_off(world, SystemGroup.CONTRIBUTORS, "view", "propose")
    switch_off(world, SystemGroup.READERS, "view")
    # Bea lists the Run she wrote in, the one she hosts and her own, never Cleo's nor the
    # administrator's she never touched, and finds only hers.
    assert _listed(world, bea) == {talk, beas, hosted}
    assert client.get(f"/api/threads/{hosted}", headers=bea.headers).status_code == 200
    assert _found(world, bea, "heron") == {beas}
    assert _found(world, bea, "egret") == set(), "nor in the entries of others' Runs"
    for path in (f"/api/threads/{cleos}", f"/api/threads/{cleos}/entries"):
        refused = client.get(path, headers=bea.headers)
        assert refused.status_code == 404, refused.text
        assert refused.json()["code"] == "resource_not_found"
    forks = client.get(f"/api/threads/{talk}/forks", headers=bea.headers)
    assert {str(at(line, "thread_id")) for line in each(forks.json())} == {beas, hosted}
    # Binding a Run's output reads it: Bea can't bind one of Cleo's; the administrator gets as
    # far as the entry itself, which is no output.
    assert _output_refusal(world, bea.headers, f"{cleos}#1") == "is not of this project"
    assert _output_refusal(world, world.headers, f"{cleos}#1") == "is not a final checked output"
    # A curator and the project's administrators still see every Run.
    assert _listed(world, dan) >= every
    assert _found(world, dan, "heron") == {beas, cleos}
    assert _found(world, dan, "egret") == {cleos}
    assert client.get(f"/api/threads/{cleos}", headers=world.headers).status_code == 200

    with _live(world, bea) as live:
        live.send_json({"type": "subscribe", "thread_id": cleos, "after_entry": 0})
        problem = receive_until(live, "error")["problem"]
        assert at(problem, "code") == "resource_not_found"
        live.send_json({"type": "subscribe_project", "project_id": world.project_id, "limit": 20})
        lines = each(receive_until(live, "thread_list"), "threads")
        assert {str(at(line, "thread_id")) for line in lines} == {talk, beas, hosted}
        # A new Run of someone else never reaches Bea; her own comes after it.
        others_new = _fork(world, world.headers, "Fictional heron recount", world.thread_id)
        beas_new = _fork(world, bea.headers, "Fictional heron reply", talk)
        while True:
            listed = str(at(receive_until(live, "thread_listed"), "thread", "thread_id"))
            assert listed not in {world.thread_id, cleos, others_new}
            if listed == beas_new:
                break


def test_a_batch_is_listed_to_who_started_it_and_to_who_sees_every_run(world: ApiWorld) -> None:
    """Spec: workflows.md, As built: batch runs: a batch lists its Runs, so without See others'
    Runs a reader finds only the batches they started, whatever child Run of another's they
    read: in the lines, the numbers, `older` and as a page's cursor."""
    client = world.client
    bea = Member(world, "Bea", SystemGroup.CONTRIBUTORS)
    cleo = Member(world, "Cleo", SystemGroup.CONTRIBUTORS)
    dan = Member(world, "Dan", SystemGroup.READERS, SystemGroup.CURATORS)
    corpus_version = _two_documents(world)
    with connected_connector(world) as connector:
        older = _planned_batch(world, corpus_version, "fictional-older")
        _control(world, older, "cancel")
        adas = _planned_batch(world, corpus_version)
        _control(world, adas, "start")
        receive_until(connector, "turn.start")
        items = each(client.get(f"/api/batches/{adas}/items", headers=world.headers).json())
        child = next(str(run) for run in (at(item, "thread_id") for item in items) if run)
        _say(world, bea, child, "A fictional remark")
    adas_page = client.get(f"/api/batches/{adas}", headers=world.headers)
    host = str(at(adas_page.json(), "created_by"))
    connector_id, private_key = pair_connector(client, bea.headers)
    hers = replace(world, headers=bea.headers, connector_id=connector_id, private_key=private_key)
    with connected_connector(hers):
        beas = _planned_batch(hers, corpus_version)
        _control(hers, beas, "cancel")
    everyone = {older: host, adas: host, beas: bea.user_id}
    listed = _project_batches(world, bea)
    assert (listed["total"], _starters(listed)) == (3, everyone)
    page = _project_batches(world, bea, limit=1)
    assert at(page, "older", "finished") is True
    page = _project_batches(world, bea, limit=1, before=beas)
    assert _starters(page) == {older: host}, "only the finished one before hers"
    assert (page["unfinished"], page["restarted"]) == ([], False)
    page = _project_batches(world, bea, limit=1, before=adas)
    assert at(page, "finished", 0, "batch_id") == beas, "Ada's never finished: from the newest"
    assert (page["unfinished"], page["restarted"]) == ([], True)

    switch_off(world, SystemGroup.CONTRIBUTORS, "view", "propose")
    switch_off(world, SystemGroup.READERS, "view")
    assert client.get(f"/api/threads/{child}", headers=bea.headers).status_code == 200
    listed = _project_batches(world, bea, limit=1)
    assert (listed["total"], _starters(listed)) == (1, {beas: bea.user_id})
    assert at(listed, "older", "finished") is False
    batches = f"/api/projects/{world.project_id}/batches"
    for path in (
        f"/api/batches/{adas}",
        f"/api/batches/{adas}/items",
        f"{batches}?before={adas}",
        f"{batches}?before={older}",
    ):
        assert client.get(path, headers=bea.headers).status_code == 404, path
    nothing = _project_batches(world, cleo)
    assert (nothing["total"], _starters(nothing)) == (0, {})
    listed = _project_batches(world, dan)
    assert (listed["total"], _starters(listed)) == (3, everyone)
    assert at(listed, "own") == {"waiting_for_human": 0, "paused": 0, "running": 0}, "none is Dan's"


def test_the_count_of_a_workflows_runs_holds_only_those_its_reader_reads(world: ApiWorld) -> None:
    """Spec: threads.md, what each route needs: another's Run also needs `read_others_runs`,
    unless the reader started, hosts or wrote in it. So of four Runs that follow the Workflow,
    a curator counts four, Bea the one she started, Cleo the two of the administrator's she
    wrote in or hosts, and Eve, who takes part in none, none. Nor is the Workflow recently used
    to Eve, who reads no Run started from it."""
    workflow = workflow_of(world.thread_body)
    assert workflow is not None
    item = workflow.split("@", 1)[0]
    bea = Member(world, "Bea", SystemGroup.CONTRIBUTORS)
    cleo = Member(world, "Cleo", SystemGroup.CONTRIBUTORS)
    dan = Member(world, "Dan", SystemGroup.READERS, SystemGroup.CURATORS)
    eve = Member(world, "Eve", SystemGroup.CONTRIBUTORS)
    readers = (dan, bea, cleo, eve)
    beas = start_run(world, bea.headers, "Fictional heron reading", workflow)
    written = _talk(world, cleo, "A fictional remark", workflow)
    hosted = start_run(world, world.headers, "Fictional pond reading", workflow)
    _hand_over(world, hosted, cleo)
    # A Run Bea takes part in that follows no Workflow is hers to list, never to count here.
    talk = _talk(world, bea, "A fictional aside")
    every = {world.thread_id, beas, written, hosted}
    assert [_counted(world, reader, item) for reader in readers] == [4, 4, 4, 4]
    assert [_recent(world, reader, item) for reader in readers] == [[item]] * 4

    switch_off(world, SystemGroup.CONTRIBUTORS, "view", "propose")
    switch_off(world, SystemGroup.READERS, "view")
    assert [_counted(world, reader, item) for reader in readers] == [4, 1, 2, 0]
    assert [_recent(world, reader, item) for reader in readers] == [[item], [item], [item], []]
    # The list beside it holds the same Runs for the same reader.
    assert _listed(world, dan, workflow=item) == every
    assert _listed(world, bea, workflow=item) == {beas}
    assert _listed(world, cleo, workflow=item) == {written, hosted}
    assert _listed(world, eve, workflow=item) == set()
    assert _listed(world, bea) == {beas, talk}


def test_a_live_list_closes_once_its_reader_stops_seeing_others_runs(world: ApiWorld) -> None:
    bea = Member(world, "Bea", SystemGroup.CONTRIBUTORS)
    with _live(world, bea) as live:
        live.send_json({"type": "subscribe_project", "project_id": world.project_id, "limit": 20})
        lines = each(receive_until(live, "thread_list"), "threads")
        assert world.thread_id in {str(at(line, "thread_id")) for line in lines}
        switch_off(world, SystemGroup.CONTRIBUTORS, "view", "propose")
        with pytest.raises(WebSocketDisconnect) as closed:
            _receive_until_closed(live)
        assert closed.value.code == 4403


def test_someone_out_of_the_project_is_refused_for_view_or_told_not_found(world: ApiWorld) -> None:
    """What the web app's window asks its projects again for (web-app.md WA-15): a write names the
    missing View before the permission the write needs, a Run answers as if it didn't exist, and
    the project list, which the window then reads, lacks the project."""
    client, project_id = world.client, world.project_id
    bea = Member(world, "Bea", SystemGroup.CONTRIBUTORS)
    readers = project_group_id(client, world.headers, project_id, SystemGroup.READERS)
    listed = client.get("/api/projects", headers=bea.headers)
    assert project_id in {str(at(project, "id")) for project in each(listed.json())}
    leave_project_group(client, world.headers, project_id, SystemGroup.CONTRIBUTORS, bea.user_id)

    written = client.delete(
        f"/api/accounts/groups/{readers}/members/{bea.user_id}", headers=bea.headers
    )
    assert written.status_code == 403, written.text
    assert at(written.json(), "code") == "permission_denied"
    assert at(written.json(), "details", "remedy", "needs") == "view"

    run = client.get(f"/api/threads/{world.thread_id}", headers=bea.headers)
    assert run.status_code == 404, run.text
    assert at(run.json(), "code") == "resource_not_found"
    assert at(run.json(), "details", "resource_kind") == "thread"

    listed = client.get("/api/projects", headers=bea.headers)
    assert project_id not in {str(at(project, "id")) for project in each(listed.json())}


def _receive_until_closed(live: WebSocketTestSession) -> None:
    while True:
        live.receive_json()
