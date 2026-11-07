"""Setting up a fictional project over HTTP for the Thread routes' tests: a first
administrator, a corpus with one invented entry, an annotation Workflow, a paired
connector speaking `dmw-connector/1` over the test client's WebSocket, and a Thread."""

from __future__ import annotations

import base64
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dmw.kernel.ids import generate_uuid7
from dmw.kernel.json_forms import compact_json_text
from tests.content.mongo_support import SETUP_TOKEN
from tests.threads.fictional_threads import (
    ANNOTATION_PROMPT,
    LABELS,
    annotation_step,
    capability_report,
    instance_data_step,
    one_step_workflow,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from fastapi.testclient import TestClient
    from httpx2 import Response
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from dmw.content.public.project import OntologyModuleContent, ShapesContent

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


def _new(view: dict[str, JsonValue], kind: str) -> str:
    items = view["items"]
    assert isinstance(items, list)
    (reference,) = (
        item["new"] for item in items if isinstance(item, dict) and item["kind"] == kind
    )
    return str(reference)


def message(
    message_type: str, payload: dict[str, JsonValue], in_reply_to: str | None = None
) -> str:
    return compact_json_text(
        {
            "protocol": "dmw-connector/1",
            "message_id": str(generate_uuid7()),
            "type": message_type,
            "sent_at": "2026-10-19T12:00:00.000Z",
            "in_reply_to": in_reply_to,
            "payload": payload,
        }
    )


@contextmanager
def connector_session(
    client: TestClient,
    connector_id: str,
    private_key: Ed25519PrivateKey,
    features: Sequence[str] = (),
) -> Iterator[WebSocketTestSession]:
    """A paired connector's socket, signed in with its device key and speaking `features`,
    after its hello, until the block ends."""
    with client.websocket_connect("/api/connectors/live", subprotocols=[SUBPROTOCOL]) as session:
        challenge = session.receive_json()
        assert challenge["type"] == "auth.challenge"
        nonce = challenge["payload"]["nonce"]
        signed = private_key.sign(
            f"dmw-connector-auth/1\n{SERVER_ORIGIN}\n{connector_id}\n{nonce}".encode()
        )
        session.send_text(
            message(
                "auth.response",
                {
                    "connector_id": connector_id,
                    "signature": base64.urlsafe_b64encode(signed).rstrip(b"=").decode(),
                    "connector_version": "0.0.1-fictional",
                    "protocol_versions": [1],
                    "features": list(features),
                },
            )
        )
        assert session.receive_json()["type"] == "connection.welcome"
        session.send_text(
            message(
                "connector.hello",
                {
                    "report": capability_report(),
                    "running_turns": [],
                    "live_agent_sessions": [],
                    "pending_result_turn_ids": [],
                },
            )
        )
        # With `workspaces/1`, the server tells it of the host's workspaces first.
        receive_until(session, "connector.hello.ack")
        yield session


@contextmanager
def connected_connector(world: ApiWorld) -> Iterator[WebSocketTestSession]:
    """The world's connector socket, speaking no feature, until the block ends."""
    with connector_session(world.client, world.connector_id, world.private_key) as session:
        yield session


def receive_until(session: WebSocketTestSession, message_type: str) -> dict[str, JsonValue]:
    while True:
        received: dict[str, JsonValue] = session.receive_json()
        if received["type"] == message_type:
            return received


def accept_turn(session: WebSocketTestSession, start: dict[str, JsonValue]) -> None:
    """Accept a started turn, and return once the server has stored the acceptance, so the
    turn's agent may call DMW's tools. `turn.accepted` has no answer, but the hub handles a
    connection's frames in order: the heartbeat sent after it is answered only then."""
    turn_id = start["turn_id"]
    session.send_text(message("turn.accepted", {"turn_id": turn_id, "attempt": start["attempt"]}))
    session.send_text(message("heartbeat", {"running_turn_ids": [turn_id], "free_turn_slots": 0}))
    receive_until(session, "heartbeat.ack")


def publish_workflow(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    *,
    annotation_destination: str = "knowledge_data",
    model: tuple[OntologyModuleContent | ShapesContent, ...] | None = None,
) -> tuple[str, str]:
    """Publish a one-step annotation Workflow in the project: its reference and the content
    version holding it."""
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
    workflow = one_step_workflow(_new(view, "step"), start="automatic")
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
) -> ApiWorld:
    """`model` (ontology modules and shapes) makes the step an instance-data extraction;
    `entry` is the text of the one document, `1/1`."""
    _ok(
        client.post(
            "/api/accounts/first-administrator",
            json={
                "setup_token": SETUP_TOKEN,
                "email": EMAIL,
                "password": PASSWORD,
                "display_name": "Ada Fictional",
            },
        ),
        201,
    )
    bearer = _ok(
        client.post(
            "/api/accounts/sessions",
            json={"email": EMAIL, "password": PASSWORD, "transport": "bearer"},
        ),
        201,
    )
    headers = {"Authorization": f"Bearer {bearer['session_token']}"}
    cookie_session = client.post(
        "/api/accounts/sessions", json={"email": EMAIL, "password": PASSWORD, "transport": "cookie"}
    )
    assert cookie_session.status_code == 201, cookie_session.text
    cookie = f"dmw_session={cookie_session.cookies['dmw_session']}"
    client.cookies.clear()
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
    documents = listing["documents"]
    assert isinstance(documents, list)
    assert isinstance(documents[0], dict)
    document = str(documents[0]["reference"])
    workflow_ref, content_version = publish_workflow(
        client,
        headers,
        project_id,
        annotation_destination=annotation_destination,
        model=model,
    )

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
                    "reply_tools": {"dmw": [], "skill_servers": [], "agent_skills": []},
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
        project_id=project_id,
        connector_id=str(approved["connector_id"]),
        private_key=private_key,
        thread_body=thread,
    )
