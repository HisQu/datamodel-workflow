"""Real-socket fictional connector, not an implementation of the RG converter.

The converter turn reads the authorized source tree/blobs over HTTP, verifies Git
objects, and uploads invented JSONL itself. The real converter is covered in tools/rg.
"""

from __future__ import annotations

import base64
import hashlib
import json
import threading
import time
from collections import defaultdict
from contextlib import ExitStack
from typing import TYPE_CHECKING

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect
from websockets.typing import Subprotocol

from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from tests.api.routes.data.test_instance_data_routes import _ok
from tests.api.threads_setup import SUBPROTOCOL, message
from tests.support import at, each
from tests.threads.fictional_threads import capability_report, finished_payload

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue

    from tests.mvp3.live_stack import RoundTrip


def _git_object(kind: str, content: bytes) -> str:
    return hashlib.sha1(  # noqa: S324 - Git's object format, not a security primitive
        f"{kind} {len(content)}\0".encode() + content
    ).hexdigest()


class FakeConnector:
    """One paired PC; a receiver owns recv and keeps unrelated message types queued."""

    def __init__(self, state: RoundTrip, label: str) -> None:
        self.state = state
        self._private_key = Ed25519PrivateKey.generate()
        public = self._private_key.public_key().public_bytes_raw()
        authorization = state.post(
            "/api/connectors/device-authorizations",
            {
                "public_key": base64.urlsafe_b64encode(public).rstrip(b"=").decode(),
                "label": label,
                "platform": {"os": "linux", "arch": "x64"},
                "connector_version": "0.0.1-fictional",
            },
            status=201,
        )
        approved = state.post(
            f"/api/connectors/device-authorizations/{authorization['user_code']}/approve",
            {},
            headers=state.administrator_headers,
            status=201,
        )
        self.connector_id = str(approved["connector_id"])
        self._condition = threading.Condition()
        self._messages: dict[str, list[dict[str, JsonValue]]] = defaultdict(list)
        self.workspace_events: list[tuple[str, dict[str, JsonValue]]] = []
        self._stopped = threading.Event()
        self._failure: Exception | None = None
        self._running_turns: set[str] = set()
        self._lifecycle = ExitStack()
        self._socket = self._lifecycle.enter_context(
            connect(
                state.origin.replace("http://", "ws://") + "/api/connectors/live",
                subprotocols=[Subprotocol(SUBPROTOCOL)],
                proxy=None,
                open_timeout=10,
            )
        )
        self._receiver = threading.Thread(target=self._receive, daemon=True)
        self._receiver.start()
        try:
            challenge = self.wait_for("auth.challenge")
            signed = self._private_key.sign(
                f"dmw-connector-auth/1\n{state.origin}\n{self.connector_id}\n{challenge['nonce']}".encode()
            )
            self.send(
                "auth.response",
                {
                    "connector_id": self.connector_id,
                    "signature": base64.urlsafe_b64encode(signed).rstrip(b"=").decode(),
                    "connector_version": "0.0.1-fictional",
                    "protocol_versions": [1],
                    "features": [
                        "tool_runs/1",
                        "source_inputs/1",
                        "source_versions/1",
                        "workspaces/1",
                    ],
                },
            )
            welcome = self.wait_for("connection.welcome")
            self._heartbeat_interval = int(str(welcome["heartbeat_interval_seconds"]))
            self.send(
                "connector.hello",
                {
                    "report": capability_report(),
                    "running_turns": [],
                    "live_agent_sessions": [],
                    "pending_result_turn_ids": [],
                },
            )
            self.wait_for("connector.hello.ack")
            self._heartbeat = threading.Thread(target=self._heartbeats, daemon=True)
            self._heartbeat.start()
        except BaseException:
            self.close()
            raise

    def send(self, kind: str, payload: dict[str, JsonValue]) -> None:
        self._socket.send(message(kind, payload))

    def _receive(self) -> None:
        try:
            while not self._stopped.is_set():
                received: dict[str, JsonValue] = json.loads(self._socket.recv())
                kind = str(received["type"])
                payload = received["payload"]
                assert isinstance(payload, dict)
                with self._condition:
                    self._messages[kind].append(payload)
                    if kind in {"workspace.changed", "workspace.source_moved"}:
                        self.workspace_events.append((kind, payload))
                    self._condition.notify_all()
        except Exception as error:  # noqa: BLE001 - report receiver failures to the test thread
            if not self._stopped.is_set():
                with self._condition:
                    self._failure = error
                    self._condition.notify_all()

    def _heartbeats(self) -> None:
        while not self._stopped.wait(self._heartbeat_interval / 2):
            try:
                with self._condition:
                    running: list[JsonValue] = list(self._running_turns)
                self.send(
                    "heartbeat",
                    {"running_turn_ids": running, "free_turn_slots": 0 if running else 1},
                )
            except ConnectionClosed:
                return

    def wait_for(
        self,
        kind: str,
        predicate: Callable[[dict[str, JsonValue]], bool] | None = None,
        timeout: float = 30,
    ) -> dict[str, JsonValue]:
        deadline = time.monotonic() + timeout
        with self._condition:
            while True:
                for index, payload in enumerate(self._messages[kind]):
                    if predicate is None or predicate(payload):
                        return self._messages[kind].pop(index)
                if self._failure is not None:
                    detail = f"{self.connector_id}: socket failed waiting for {kind}"
                    raise AssertionError(detail) from self._failure
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    detail = (
                        f"{self.connector_id}: no {kind}; queued types: "
                        f"{[k for k, v in self._messages.items() if v]}"
                    )
                    raise AssertionError(detail)
                self._condition.wait(remaining)

    def accept(self, start: dict[str, JsonValue]) -> None:
        with self._condition:
            self._running_turns.add(str(start["turn_id"]))
        self.send("turn.accepted", {"turn_id": start["turn_id"], "attempt": start["attempt"]})

    def finish_tool(
        self,
        start: dict[str, JsonValue],
        outputs: dict[str, JsonValue],
        runtime: dict[str, JsonValue],
    ) -> None:
        self.accept(start)
        self.send(
            "turn.finished",
            {
                "turn_id": start["turn_id"],
                "attempt": start["attempt"],
                "outcome": "completed",
                "tool_run": {
                    "runtime": runtime,
                    "run_digest": str(at(start, "tool", "run_digest")),
                    "memoized": False,
                    "outputs": outputs,
                    "usage": finished_payload(str(start["turn_id"]))["usage"],
                },
                "provider_contact": "none",
                "problem": None,
                "started_at": "2026-10-20T09:00:00.000Z",
                "finished_at": "2026-10-20T09:00:01.000Z",
            },
        )
        self.finished_ack(start)

    def finished_ack(self, start: dict[str, JsonValue]) -> None:
        self.wait_for("turn.finished.ack", lambda p: p["turn_id"] == start["turn_id"])
        with self._condition:
            self._running_turns.discard(str(start["turn_id"]))

    def convert(self, start: dict[str, JsonValue], expected_commit: str) -> None:
        frozen = at(start, "tool", "inputs", "source", "value")
        assert at(frozen, "commit") == expected_commit
        commit = base64.b64decode(str(at(frozen, "commit_object")))
        assert _git_object("commit", commit) == expected_commit
        base = str(at(start, "source_read", "url")) + "/source"
        headers = {"Authorization": f"Bearer {at(start, 'source_read', 'token')}"}
        page = _ok(self.state.client.get(base + "/tree", headers=headers))
        assert at(page, "source") == at(frozen, "source")
        assert page["next_offset"] is None
        (entry,) = each(page, "entries")
        assert at(entry, "path") == "rg_json/rg1.json"
        blob = str(at(entry, "blob"))
        response = self.state.client.get(base + "/blobs/" + blob, headers=headers)
        assert response.status_code == 200, response.text
        assert _git_object("blob", response.content) == blob
        subtree = _git_object("tree", b"100644 rg1.json\0" + bytes.fromhex(blob))
        tree = _git_object("tree", b"40000 rg_json\0" + bytes.fromhex(subtree))
        assert tree == at(frozen, "tree")
        assert commit.startswith(f"tree {tree}\n".encode())
        entries: dict[str, JsonValue] = response.json()
        documents = b"".join(
            compact_json_text({"key": key, "text": text}).encode() + b"\n"
            for key, text in entries.items()
        )
        uploaded = _ok(
            self.state.client.put(
                str(at(start, "output_upload", "url")) + "/corpus",
                content=documents,
                headers={"Authorization": f"Bearer {at(start, 'output_upload', 'token')}"},
            )
        )
        value: JsonValue = {
            "documents": uploaded,
            "document_count": len(entries),
            "segmentation": None,
        }
        self.finish_tool(
            start,
            {
                "corpus": {"kind": "corpus_import", "value": value, "digest": jcs_digest(value)},
                "report": {
                    "kind": "text",
                    "value": "Fictional conversion.",
                    "digest": jcs_digest("Fictional conversion."),
                },
            },
            {
                "runtime": "python",
                "runtime_version": "3.13.5",
                "sdk_version": "1.0.0",
                "environment_digest": "sha256:" + "a" * 64,
            },
        )

    def expand(self, start: dict[str, JsonValue]) -> None:
        units = at(start, "tool", "inputs", "units", "value")
        assert isinstance(units, list)
        self.finish_tool(
            start,
            {
                "expanded": {"kind": "text_units", "value": units, "digest": jcs_digest(units)},
            },
            {"runtime": "node", "runtime_version": "24.3.0", "sdk_version": "1.0.0"},
        )

    def close(self) -> None:
        self._stopped.set()
        self._lifecycle.close()
        self._receiver.join(10)
        if hasattr(self, "_heartbeat"):
            self._heartbeat.join(10)
        assert not self._receiver.is_alive(), "Fake connector receiver did not stop."
