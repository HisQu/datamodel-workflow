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
from tests.api.routes.data.test_instance_data_routes import _ok
from tests.api.threads_setup import SUBPROTOCOL, message
from tests.support import at, each
from tests.threads.fictional_threads import capability_report
from tests.threads.process_support import TOOL_RUNS
from tests.threads.tool_run_support import input_value, run_finished, runtime_of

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
        self.draft = ""
        """The agent's draft file (threads.md T-3b), which the receiver gives each `draft.read`."""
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
                    "features": [TOOL_RUNS, "workspaces/1", "step_drafts/1"],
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
                if kind == "draft.read":
                    self._answer_draft_read(str(received["message_id"]))
                    continue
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

    def _answer_draft_read(self, request_id: str) -> None:
        data = self.draft.encode()
        answer = json.loads(
            message(
                "draft.read.answer",
                {
                    "outcome": {
                        "kind": "read",
                        "text": self.draft,
                        "sha256": f"sha256:{hashlib.sha256(data).hexdigest()}",
                        "size_bytes": len(data),
                    }
                },
            )
        )
        answer["in_reply_to"] = request_id
        self._socket.send(compact_json_text(answer))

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
        """Finishes a tool run with `outputs`, each output's value by its name (`tool_runs/2`)."""
        self.accept(start)
        self.send("turn.finished", run_finished(start, outputs, runtime=runtime))
        self.finished_ack(start)

    def finished_ack(self, start: dict[str, JsonValue]) -> None:
        self.wait_for("turn.finished.ack", lambda p: p["turn_id"] == start["turn_id"])
        with self._condition:
            self._running_turns.discard(str(start["turn_id"]))

    def convert(self, start: dict[str, JsonValue], expected_commit: str) -> None:
        frozen = input_value(start, "source")
        assert at(frozen, "commit") == expected_commit
        commit = base64.b64decode(str(at(frozen, "commit_object")))
        assert _git_object("commit", commit) == expected_commit
        # The source version's selected files, as a file set (`tool_runs/2`).
        base = str(at(start, "file_read", "url")) + "/source"
        headers = {"Authorization": f"Bearer {at(start, 'file_read', 'token')}"}
        page = _ok(self.state.client.get(base, headers=headers))
        assert page["next_offset"] is None
        (entry,) = each(page, "entries")
        assert at(entry, "path") == "files/rg_json/rg1.json"
        blob = str(at(entry, "digest")).removeprefix("git-blob-sha1:")
        files = _ok(
            self.state.client.post(
                base + "/contents", json={"paths": [at(entry, "path")]}, headers=headers
            )
        )
        (file,) = each(files, "files")
        content = base64.b64decode(str(at(file, "base64")))
        assert _git_object("blob", content) == blob
        subtree = _git_object("tree", b"100644 rg1.json\0" + bytes.fromhex(blob))
        tree = _git_object("tree", b"40000 rg_json\0" + bytes.fromhex(subtree))
        assert tree == at(frozen, "tree")
        assert commit.startswith(f"tree {tree}\n".encode())
        entries: dict[str, JsonValue] = json.loads(content)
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
            {"corpus": value, "report": "Fictional conversion."},
            runtime_of(start, runtime_version="3.13.5", environment_digest="sha256:" + "a" * 64),
        )

    def expand(self, start: dict[str, JsonValue]) -> None:
        units = input_value(start, "units")
        assert isinstance(units, list)
        self.finish_tool(start, {"expanded": units}, runtime_of(start))

    def close(self) -> None:
        self._stopped.set()
        self._lifecycle.close()
        self._receiver.join(10)
        if hasattr(self, "_heartbeat"):
            self._heartbeat.join(10)
        assert not self._receiver.is_alive(), "Fake connector receiver did not stop."
