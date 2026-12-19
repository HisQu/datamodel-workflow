"""Setting up a fictional project over HTTP for the Thread routes' tests: a first
administrator, a corpus with one invented entry, an annotation Workflow, a paired
connector speaking `dmw-connector/1` over the test client's WebSocket, and a Thread."""

from __future__ import annotations

import base64
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dmw.content.public.process import PromptContent, StepContent, WorkflowContent
from dmw.kernel.ids import generate_uuid7
from dmw.kernel.json_forms import compact_json_text
from tests.api.connector_heartbeat import beating
from tests.content.mongo_support import SETUP_TOKEN
from tests.support import at, each
from tests.threads.batch_support import TALK_PROMPT, offering_talk, talk_step_content
from tests.threads.fictional_threads import (
    ANNOTATION_PROMPT,
    LABELS,
    annotation_step,
    capability_report,
    instance_data_step,
    one_step_workflow,
)
from tests.threads.process_support import tool_step

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from fastapi.testclient import TestClient
    from httpx2 import Response
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from dmw.content.public.project import OntologyModuleContent, ShapesContent

type Report = dict[str, JsonValue]
SERVER_ORIGIN: Final = "https://dmw.example.invalid"
EMAIL: Final = "ada.fictional@example.invalid"
PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional
SUBPROTOCOL: Final = "dmw-connector.v1"
ENTRY: Final = "Ortwin Fabelmann, cleric.\n1. Asks for a benefice in Sonstwo; granted."
SEGMENTATION: Final[dict[str, JsonValue]] = {
    "format": "dmw-segmentation/1",
    "document_segment_type": "entry",
    "rules": {
        "entry": {
            "boundary_pattern": r"(?m)^\d+\.\s",
            "leading_segment_type": "head",
            "repeated_segment_type": "subentry",
            "trim_whitespace": True,
        }
    },
}


@dataclass
class ApiWorld:
    client: TestClient
    headers: dict[str, str]
    cookie: str
    """The `cookie` header of the administrator's cookie session."""
    session_tag: str
    """That cookie session's tag, which its browser tab names in every request."""
    project_id: str
    connector_id: str
    private_key: Ed25519PrivateKey
    thread_body: dict[str, JsonValue]

    @property
    def thread_id(self) -> str:
        return str(self.thread_body["thread_id"])


def _ok(response: Response, status: int = 200) -> dict[str, JsonValue]:
    assert response.status_code == status, response.text
    body: dict[str, JsonValue] = response.json()
    return body


def _new(view: dict[str, JsonValue], kind: str, *, besides: str | None = None) -> str:
    """The change set's one new item of `kind`, beside the one named `besides`."""
    items = view["items"]
    assert isinstance(items, list)
    (reference,) = (
        item["new"]
        for item in items
        if isinstance(item, dict) and item["kind"] == kind and item["new"] != besides
    )
    return str(reference)


def message(
    message_type: str, payload: dict[str, JsonValue], *, message_id: str | None = None
) -> str:
    return compact_json_text(
        {
            "protocol": "dmw-connector/1",
            "message_id": message_id or str(generate_uuid7()),
            "type": message_type,
            "sent_at": "2026-10-19T12:00:00.000Z",
            "in_reply_to": None,
            "payload": payload,
        }
    )


@contextmanager
def connected_connector(
    world: ApiWorld, features: Sequence[str] = ("run_boxes/1",), report: Report | None = None
) -> Iterator[WebSocketTestSession]:
    """The connector socket, authenticated and after its hello, until the block ends; by default
    with run boxes (T-3b, `tests.api.draft_support`) and `capability_report()`. It sends a
    heartbeat every interval the server's welcome names while the test works elsewhere, as a
    PC's connector does, and none while the test waits on it (`connector_heartbeat`)."""
    with world.client.websocket_connect(
        "/api/connectors/live", subprotocols=[SUBPROTOCOL]
    ) as session:
        interval = _authenticate(world, session, features, report or capability_report())
        with beating(session, interval, _heartbeat) as socket:
            yield socket


def _heartbeat() -> str:
    return message("heartbeat", {"running_turn_ids": [], "free_turn_slots": None})


def _authenticate(
    world: ApiWorld, session: WebSocketTestSession, features: Sequence[str], report: Report
) -> int:
    """The heartbeat interval the server's welcome names, in seconds."""
    challenge = session.receive_json()
    assert challenge["type"] == "auth.challenge"
    nonce = challenge["payload"]["nonce"]
    signed = world.private_key.sign(
        f"dmw-connector-auth/1\n{SERVER_ORIGIN}\n{world.connector_id}\n{nonce}".encode()
    )
    session.send_text(
        message(
            "auth.response",
            {
                "connector_id": world.connector_id,
                "signature": base64.urlsafe_b64encode(signed).rstrip(b"=").decode(),
                "connector_version": "0.0.1-fictional",
                "protocol_versions": [1],
                "features": list(features),
            },
        )
    )
    welcome = session.receive_json()
    assert welcome["type"] == "connection.welcome"
    session.send_text(
        message(
            "connector.hello",
            {
                "report": report,
                "running_turns": [],
                "live_agent_sessions": [],
                "pending_result_turn_ids": [],
            },
        )
    )
    # With `workspaces/1`, the server tells it of the host's workspaces first.
    receive_until(session, "connector.hello.ack")
    return int(welcome["payload"]["heartbeat_interval_seconds"])


def receive_until(session: WebSocketTestSession, message_type: str) -> dict[str, JsonValue]:
    while True:
        received: dict[str, JsonValue] = session.receive_json()
        if received["type"] == message_type:
            return received


def heard(session: WebSocketTestSession, running_turn_ids: Sequence[str] = ()) -> None:
    """Return once the server has handled every frame sent before: the hub handles a
    connection's frames in order, so the answer to a heartbeat sent now comes only then. It
    waits for that heartbeat's own answer, not one the connector's heartbeat had asked for."""
    heartbeat_id = str(generate_uuid7())
    running: list[JsonValue] = list(running_turn_ids)
    beat: dict[str, JsonValue] = {"running_turn_ids": running, "free_turn_slots": 0}
    session.send_text(message("heartbeat", beat, message_id=heartbeat_id))
    while receive_until(session, "heartbeat.ack")["in_reply_to"] != heartbeat_id:
        pass


def accept_turn(session: WebSocketTestSession, start: dict[str, JsonValue]) -> None:
    """Accept a started turn, and return once the server has stored the acceptance, so the
    turn's agent may call DMW's tools. `turn.accepted` has no answer (`heard`)."""
    turn_id = start["turn_id"]
    session.send_text(message("turn.accepted", {"turn_id": turn_id, "attempt": start["attempt"]}))
    heard(session, [str(turn_id)])


INSTANCE_DATA_CHECK: Final = tool_step(
    "builtin:run_checks@1",
    name="Check the instance data",
    inputs={"instance_data": {"source": "input", "input": "instance_data"}},
    input_slots={"instance_data": {"accepts": ["instance_data"], "required": True}},
)


INSTANCE_DATA_REVIEW: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Review the instance data",
            "description": "A participant confirms or corrects the fictional statements.",
            "instructions": "Confirm the statements, or correct them.",
            "inputs": {"instance_data": {"accepts": ["instance_data"], "required": True}},
            "response": {"kind": "review_output", "input": "instance_data", "comment": "optional"},
        },
    }
)


def checked_workflow(
    workflow: WorkflowContent, check_step: str, key: str = "check"
) -> WorkflowContent:
    """`workflow`'s steps, then `check_step` (`key`) on the instance data of its first."""
    steps = workflow.model_dump(mode="json")["steps"]
    assert isinstance(steps, list)
    steps.append(
        {
            "key": key,
            "step": check_step,
            "role": "main",
            "start": "automatic",
            "input_bindings": {"instance_data": {"from_step": "annotate", "part": "result"}},
        }
    )
    return WorkflowContent.model_validate({**workflow.model_dump(mode="json"), "steps": steps})


def _commit(
    client: TestClient,
    headers: dict[str, str],
    change_set_id: str,
    view: dict[str, JsonValue],
    content: StepContent | PromptContent,
) -> tuple[dict[str, JsonValue], str]:
    """`content` created in the change set: the new view and the new item's reference."""
    known = {str(item["new"]) for item in each(view, "items") if isinstance(item, dict)}
    view = _ok(
        client.post(
            f"/api/content/change-sets/{change_set_id}/commits",
            json={
                "expected_head": view["head"],
                "edits": [{"operation": "create", "content": content.model_dump(mode="json")}],
            },
            headers=headers,
        )
    )
    (reference,) = (
        str(item["new"])
        for item in each(view, "items")
        if isinstance(item, dict) and str(item["new"]) not in known
    )
    return view, reference


def _reviewed_with_talk(
    client: TestClient,
    headers: dict[str, str],
    change_set_id: str,
    view: dict[str, JsonValue],
    workflow: WorkflowContent,
) -> tuple[dict[str, JsonValue], WorkflowContent]:
    """`workflow`, then a review of its instance data offering a talk with its agent (F105)."""
    view, prompt = _commit(client, headers, change_set_id, view, TALK_PROMPT)
    view, talk_step = _commit(client, headers, change_set_id, view, talk_step_content(prompt))
    review = offering_talk(INSTANCE_DATA_REVIEW, talk_step)
    view, review_step = _commit(client, headers, change_set_id, view, review)
    return view, checked_workflow(workflow, review_step, key="review")


def publish_workflow(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    *,
    annotation_destination: str = "knowledge_data",
    model: tuple[OntologyModuleContent | ShapesContent, ...] | None = None,
    checked: bool = False,
    talk: bool = False,
) -> tuple[str, str]:
    """Publish a one-step annotation Workflow in the project: its reference and the content
    version holding it. `checked`: `builtin:run_checks@1` runs on the step's instance data
    after it (`check`); `talk`: a person reviews it (`review`), offered a talk with its
    agent."""
    view = _ok(
        client.post(
            f"/api/projects/{project_id}/content/change-sets",
            json={
                "title": "Add the fictional annotation Workflow",
                "edits": [
                    {"operation": "create", "content": ANNOTATION_PROMPT.model_dump(mode="json")},
                    {"operation": "create", "content": LABELS.model_dump(mode="json")},
                    *(
                        {"operation": "create", "content": item.model_dump(mode="json")}
                        for item in model or ()
                    ),
                ],
            },
            headers=headers,
        ),
        201,
    )
    change_set = view["change_set"]
    assert isinstance(change_set, dict)
    change_set_id = str(change_set["change_set_id"])
    step = (
        annotation_step(
            _new(view, "prompt"),
            _new(view, "label_list").split("@")[0],
            required=False,
            destination=annotation_destination,
        )
        if model is None
        else instance_data_step(_new(view, "prompt"), _new(view, "label_list").split("@")[0])
    )
    view = _ok(
        client.post(
            f"/api/content/change-sets/{change_set_id}/commits",
            json={
                "expected_head": view["head"],
                "edits": [{"operation": "create", "content": step.model_dump(mode="json")}],
            },
            headers=headers,
        )
    )
    agent_step = _new(view, "step")
    workflow = one_step_workflow(agent_step, start="automatic")
    if checked:
        view = _ok(
            client.post(
                f"/api/content/change-sets/{change_set_id}/commits",
                json={
                    "expected_head": view["head"],
                    "edits": [
                        {
                            "operation": "create",
                            "content": INSTANCE_DATA_CHECK.model_dump(mode="json"),
                        }
                    ],
                },
                headers=headers,
            )
        )
        workflow = checked_workflow(workflow, _new(view, "step", besides=agent_step))
    if talk:
        view, workflow = _reviewed_with_talk(client, headers, change_set_id, view, workflow)
    view = _ok(
        client.post(
            f"/api/content/change-sets/{change_set_id}/commits",
            json={
                "expected_head": view["head"],
                "edits": [{"operation": "create", "content": workflow.model_dump(mode="json")}],
            },
            headers=headers,
        )
    )
    content = _ok(client.get(f"/api/projects/{project_id}/content", headers=headers))
    content_version = f"{content['collection_id']}@{view['head']}"
    return _new(view, "workflow"), content_version


def build_api_world(
    client: TestClient,
    *,
    annotation_destination: str = "knowledge_data",
    model: tuple[OntologyModuleContent | ShapesContent, ...] | None = None,
    entry: str = ENTRY,
    checked: bool = False,
    talk: bool = False,
    reply_dmw_tools: tuple[str, ...] = (),
    administrator: tuple[str, str] | None = None,
    project_id: str | None = None,
) -> ApiWorld:
    """`model` (ontology modules and shapes) makes the step an instance-data extraction;
    `entry` is the text of the one document, `1/1`; `checked` and `talk` as
    `publish_workflow` says; `reply_dmw_tools`, the Thread's reply tools. `administrator`:
    the e-mail and password of one who exists, else Ada Fictional is made the first; she
    works in `project_id`, else in a new project."""
    email, password = administrator or (EMAIL, PASSWORD)
    if administrator is None:
        first = {"setup_token": SETUP_TOKEN, "email": EMAIL, "password": PASSWORD}
        made = client.post(
            "/api/accounts/first-administrator", json={**first, "display_name": "Ada Fictional"}
        )
        _ok(made, 201)
    signs_in = {"email": email, "password": password}
    bearer = _ok(
        client.post("/api/accounts/sessions", json={**signs_in, "transport": "bearer"}), 201
    )
    headers = {"Authorization": f"Bearer {bearer['session_token']}"}
    cookie_session = client.post("/api/accounts/sessions", json={**signs_in, "transport": "cookie"})
    assert cookie_session.status_code == 201, cookie_session.text
    cookie = f"dmw_session={cookie_session.cookies['dmw_session']}"
    session_tag = str(cookie_session.json()["session"]["session_tag"])
    client.cookies.clear()
    if project_id is None:
        project = _ok(
            client.post("/api/projects", json={"name": "Fictional project"}, headers=headers), 201
        )
        project_id = str(project["id"])
    corpus = _ok(
        client.post(
            f"/api/projects/{project_id}/corpora",
            json={"name": "Fictional register", "segmentation": SEGMENTATION},
            headers=headers,
        ),
        201,
    )
    imported = _ok(
        client.post(
            f"/api/corpora/{corpus['corpus_id']}/imports",
            json={
                "mode": "upsert",
                "expected_version": None,
                "segmentation": None,
                "documents": [{"key": "1/1", "text": entry, "metadata": {}}],
            },
            headers=headers,
        )
    )
    corpus_version = str(imported["version"])
    listing = _ok(
        client.get(
            f"/api/corpora/{corpus['corpus_id']}/versions/{corpus_version.split('@')[1]}/documents",
            headers=headers,
        )
    )
    document = str(at(listing, "documents", 0, "reference"))
    workflow_ref, content_version = publish_workflow(
        client,
        headers,
        project_id,
        annotation_destination=annotation_destination,
        model=model,
        checked=checked,
        talk=talk,
    )

    connector_id, private_key = pair_connector(client, headers)
    thread = _ok(
        client.post(
            f"/api/projects/{project_id}/threads",
            json={
                "title": "Annotate the fictional entry",
                "workflow": workflow_ref,
                "bindings": {
                    "content_version": content_version,
                    "corpus_version": corpus_version,
                    "subject": document,
                },
                "settings": {
                    "route": {"kind": "agent", "agent_id": "fake", "model_id": None},
                    "step_routes": {},
                    "permission_profile": "dmw_tools_only",
                    "reply_tools": {
                        "dmw": list(reply_dmw_tools),
                        "skill_servers": [],
                        "agent_skills": [],
                    },
                    "reply_item_kinds": [],
                    "agent_instructions": None,
                    "history_preamble": "full_history@1",
                },
                "client_request_id": "start-1",
            },
            headers=headers,
        ),
        201,
    )
    return ApiWorld(
        client=client,
        headers=headers,
        cookie=cookie,
        session_tag=session_tag,
        project_id=project_id,
        connector_id=connector_id,
        private_key=private_key,
        thread_body=thread,
    )


def pair_connector(client: TestClient, headers: dict[str, str]) -> tuple[str, Ed25519PrivateKey]:
    """A fictional connector, paired by device authorization and approved as `headers` signs
    in: its ID and the key it signs its challenges with."""
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes_raw()
    started = _ok(
        client.post(
            "/api/connectors/device-authorizations",
            json={
                "public_key": base64.urlsafe_b64encode(public_key).rstrip(b"=").decode(),
                "label": "Fictional laptop",
                "platform": {"os": "linux", "arch": "x64"},
                "connector_version": "0.0.1-fictional",
            },
        ),
        201,
    )
    approved = _ok(
        client.post(
            f"/api/connectors/device-authorizations/{started['user_code']}/approve", headers=headers
        ),
        201,
    )
    return str(approved["connector_id"]), private_key
