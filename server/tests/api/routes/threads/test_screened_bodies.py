"""Spec: threads.md T-16. What a person sends to a Run's routes is refused with `secret_detected`
when it holds a known key form, in any field, before anything is stored; the refusal names the
pattern and the field, never the text. Honest words pass. The questions a screen asks while a
person types answer, store nothing and send nothing out. Every key is made up."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final
from uuid import uuid4

import pytest
from pymongo import MongoClient

from dmw.kernel.ids import generate_uuid7
from dmw.kernel.provider_http import ProviderHttp
from tests.api.connector_frames import heartbeat
from tests.api.threads_setup import ApiWorld, _commit, _ok, connected_connector
from tests.support import at, facts_of
from tests.threads.fictional_threads import NOTE_PROMPT, note_step, text_workflow

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.config import DmwSettings

    type Body = dict[str, JsonValue]

pytest_plugins = ("tests.api.routes.threads.test_run_visibility_routes",)  # `world`, `settings`
pytestmark = pytest.mark.mongo_integration

KEY: Final = "ghp_" + "a1B2" * 9
NOTE: Final = "The desk-lamp task-force of ghp_short signs twice."
DEEP: Final = b"[" * 100_000 + b"]" * 100_000
NOBODY: Final = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a"  # no change set or batch ever had this ID


@dataclass(frozen=True)
class NoteRun:
    """A Run whose one step reads a typed text, `note`, and a start of its Workflow."""

    world: ApiWorld
    settings: DmwSettings
    start: Body
    bindings: Body
    run: str

    def post(self, path: str, body: Body) -> tuple[int, Body]:
        answer = self.world.client.post(f"/api{path}", json=body, headers=self.world.headers)
        return answer.status_code, answer.json()

    def stored(self) -> tuple[list[int], list[str]]:
        """How many Runs, entries and batches there are, and the collections that hold the key."""
        mongo = self.settings.mongo
        with MongoClient[dict[str, object]](mongo.connection_url.get_secret_value()) as client:
            database = client[mongo.database_name]
            kinds = ("threads_threads", "threads_entries", "threads_batches")
            counted = [database[kind].count_documents({}) for kind in kinds]
            names = database.list_collection_names()
            holding = [n for n in names if any(KEY in str(each) for each in database[n].find())]
        return counted, holding


@pytest.fixture
def note_run(world: ApiWorld, settings: DmwSettings) -> NoteRun:
    client, headers, project = world.client, world.headers, f"/api/projects/{world.project_id}"
    prompt = {"operation": "create", "content": NOTE_PROMPT.model_dump(mode="json")}
    proposal = {"title": "Fictional notes", "edits": [prompt]}
    view = _ok(client.post(f"{project}/content/change-sets", json=proposal, headers=headers), 201)
    change_set = str(at(view, "change_set", "change_set_id"))
    step = note_step(str(at(view, "items", 0, "new")))
    view, reference = _commit(client, headers, change_set, view, step)
    view, workflow = _commit(client, headers, change_set, view, text_workflow(reference, "note"))
    facts = facts_of(world.thread_body)
    content = str(at(facts, "bindings", "content_version")).partition("@")[0]
    bindings: Body = {
        "content_version": f"{content}@{view['head']}",
        "corpus_version": str(at(facts, "bindings", "corpus_version")),
        "subject": str(at(facts, "bindings", "subject")),
    }
    start: Body = {"workflow": workflow, "bindings": bindings, "settings": facts["settings"]}
    body = {**start, "title": "Fictional notes", "client_request_id": "notes"}
    made = _ok(client.post(f"{project}/threads", json=body, headers=headers), 201)
    return NoteRun(world, settings, start, bindings, str(made["thread_id"]))


def _sent(note_run: NoteRun, said: str) -> list[tuple[str, Body, str]]:
    """What a person can send with `said` in one free field: the path, the body and the field.
    The first five are whole requests the server takes when `said` is honest."""
    world, start = note_run.world, note_run.start
    threads, batches = (f"/projects/{world.project_id}/{kind}" for kind in ("threads", "batches"))
    run = f"/threads/{note_run.run}"
    corpus, changes = (f"/content/{k}change-sets/{NOBODY}" for k in ("corpus-", ""))
    given: Body = {"input_values": {"note": said}}
    begun: Body = {**start, "title": "Notes", "client_request_id": uuid4().hex}
    batch: Body = {
        **{name: note_run.bindings[name] for name in ("content_version", "corpus_version")},
        "title": "Notes",
        "workflow": start["workflow"],
        "scope": {"corpus": "bound"},
        "settings": {"concurrency": 1, "human_steps": "queue", "change_sets": {"mode": "per_item"}},
        "thread_settings": start["settings"],
        "connector_id": world.connector_id,
        "client_request_id": uuid4().hex,
    }
    step: Body = {"kind": "step", "step_key": "annotate", "client_request_id": uuid4().hex}
    seen: Body = {"expected_last_entry_number": 1}
    switch: Body = {**seen, "event": "started", "workflow": start["workflow"]}
    fork: Body = {"at_entry": 1, "client_request_id": uuid4().hex}
    return [
        (threads, {**begun, **given}, "input_values.note"),
        (threads, {**begun, "title": said, "client_request_id": uuid4().hex}, "title"),
        (f"{run}/fork", {**fork, "title": said}, "title"),
        (f"{run}/messages", {"text": said, "client_message_id": uuid4().hex}, "text"),
        (f"{run}/title", {"title": said, "expected_last_entry_number": 2}, "title"),
        (threads, {**begun, "input_values": {"note": [{"as": said}]}}, "input_values.note.as"),
        (threads, {**begun, "input_values": {said: 1}}, "input_values"),
        (f"{run}/fork-offers/1/accept", {"title": said}, "title"),
        (f"{run}/workflow-actions", {**switch, **given}, "input_values.note"),
        (f"{run}/workflow-actions", {**seen, "event": "run_to", **given}, "input_values.note"),
        (f"{run}/turns", {**step, **given}, "input_values.note"),
        (f"{run}/turns", {**step, "parameters": {"note": said}}, "parameters.note"),
        (batches, {**batch, "title": said}, "title"),
        (batches, {**batch, **given}, "input_values.note"),
        (f"{run}/talks", {"review_entry": 1, "request": said}, "request"),
        (f"{run}/human-inputs", {"answers_entry": 1, "comment": said}, "comment"),
        (f"{run}/human-inputs", {"answers_entry": 1, "choice": said}, "choice"),
        (f"/batches/{NOBODY}/acceptances", {"choice": "reject", "comment": said}, "comment"),
        (f"{changes}/decisions", {"kind": "scrap", "comment": said}, "comment"),
        (f"{changes}/merge", {"reason": said}, "reason"),
        (f"{corpus}/merge", {"reason": said}, "reason"),
        (f"{corpus}/scrap", {"reason": said}, "reason"),
    ]


def test_a_known_key_form_is_refused_in_every_field_and_nothing_is_stored(
    note_run: NoteRun,
) -> None:
    before = note_run.stored()
    sent = _sent(note_run, KEY)

    answers = [note_run.post(path, body) for path, body, _ in sent]

    told = [(status, body.get("code"), body.get("details")) for status, body in answers]
    refused = "secret_detected"
    assert told == [
        (422, refused, {"field": field, "pattern": "github_token"}) for _, _, field in sent
    ]
    assert KEY not in str(answers), "the refusal never repeats the text"
    assert note_run.stored() == (before[0], []), "no Run, no entry, no batch, no text"


def test_honest_words_pass_the_same_routes(note_run: NoteRun) -> None:
    answers = [note_run.post(path, body) for path, body, _ in _sent(note_run, NOTE)[:5]]

    assert [status for status, _ in answers] == [201] * 5, answers


@pytest.mark.parametrize(
    ("path", "body", "status"),
    [("messages", rb'{"text":"cut \ud83d","client_message_id":"m"}', 422), ("detach", DEEP, 409)],
    ids=["half a character", "too deep"],  # a test's name goes to its child processes
)
def test_a_body_no_pattern_can_read_is_no_server_error(
    note_run: NoteRun, path: str, body: bytes, status: int
) -> None:
    headers = {**note_run.world.headers, "content-type": "application/json"}
    url = f"/api/threads/{note_run.run}/{path}"

    assert note_run.world.client.post(url, content=body, headers=headers).status_code == status


def test_what_a_screen_asks_while_a_person_types_stores_nothing_and_sends_nothing_out(
    note_run: NoteRun, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each question answers with the value it was given, so the person can still correct it; the
    write that follows is what refuses."""
    called: list[object] = []
    monkeypatch.setattr(ProviderHttp, "exchange_blocking", lambda *sent, **_: called.append(sent))
    threads, run = f"/projects/{note_run.world.project_id}/threads", f"/threads/{note_run.run}"
    given: Body = {"input_values": {"note": KEY}}
    start: Body = {name: note_run.start[name] for name in ("workflow", "bindings")}
    questions: list[tuple[str, Body]] = [
        (f"{threads}/start-preparation", {**start, **given}),
        (f"{run}/step-plans", {"step_key": "annotate", **given}),
        (f"{run}/prompt-parts", {"step_key": "annotate", **given}),
        (f"{run}/workflow-switch", {"workflow": start["workflow"], **given}),
    ]
    with connected_connector(note_run.world) as connector:
        before = note_run.stored()
        answers = [note_run.post(path, body) for path, body in questions]
        asked = str(generate_uuid7())
        connector.send_text(heartbeat(message_id=asked))
        frames = [connector.receive_json()]
        while frames[-1]["in_reply_to"] != asked:
            frames.append(connector.receive_json())
        after = note_run.stored()

    assert [status for status, _ in answers] == [200] * 4, answers
    assert [KEY in str(body) for _, body in answers] == [True] * 4, "each took the value"
    assert after == (before[0], []), "nothing was stored"
    assert KEY not in str(frames), "no connector was sent the value"
    assert called == [], "no provider was called"
