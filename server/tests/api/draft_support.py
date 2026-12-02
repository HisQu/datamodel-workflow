"""An agent step's draft file, as a test's agent and connector give it (threads.md T-3b).

The agent writes its statements into the draft, one JSON object per line, then calls
`check_instance_data` or `submit_instance_data`. The server asks the turn's connector for
the file (`draft.read`) while the call waits, so the call runs on its own thread and this
test's connector answers with the draft's text, digest and size.
"""

from __future__ import annotations

import hashlib
import threading
from typing import TYPE_CHECKING

from dmw.kernel.ids import generate_uuid7
from dmw.kernel.json_forms import compact_json_text
from dmw.threads import read_instance_data_draft
from tests.api.routes.threads.test_threads_routes import _tool
from tests.api.threads_setup import message

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from dmw.threads import InstanceDataDraft
    from tests.api.threads_setup import ApiWorld

_CALL_SECONDS = 60


def draft_text(statements: Sequence[JsonValue], prefixes: str = "") -> str:
    """The draft file: the prefixes line, if any, then one statement per line."""
    lines = [compact_json_text({"prefixes": prefixes})] if prefixes else []
    lines.extend(compact_json_text(statement) for statement in statements)
    return "".join(f"{line}\n" for line in lines)


def parsed_draft(statements: Sequence[JsonValue], prefixes: str = "") -> InstanceDataDraft:
    """The draft as the server reads it from the connector's answer."""
    data = draft_text(statements, prefixes).encode()
    return read_instance_data_draft(
        data.decode(), sha256=f"sha256:{hashlib.sha256(data).hexdigest()}", size_bytes=len(data)
    )


def _answer(connector: WebSocketTestSession, request: dict[str, JsonValue], text: str) -> None:
    data = text.encode()
    outcome: dict[str, JsonValue] = {
        "kind": "read",
        "text": text,
        "sha256": f"sha256:{hashlib.sha256(data).hexdigest()}",
        "size_bytes": len(data),
    }
    connector.send_text(
        compact_json_text(
            {
                "protocol": "dmw-connector/1",
                "message_id": str(generate_uuid7()),
                "type": "draft.read.answer",
                "sent_at": "2026-10-19T12:00:00.000Z",
                "in_reply_to": request["message_id"],
                "payload": {"outcome": outcome},
            }
        )
    )


def draft_tool(
    world: ApiWorld,
    connector: WebSocketTestSession,
    token: str,
    tool: str,
    text: str,
    *,
    arguments: dict[str, JsonValue] | None = None,
) -> dict[str, JsonValue]:
    """`tool` called by the turn's agent with its draft `text`: the MCP result. A call the
    server answers without reading the draft ends with a heartbeat, so this never waits for
    a `draft.read` that does not come."""
    results: list[dict[str, JsonValue]] = []
    answered = threading.Event()

    def run() -> None:
        try:
            results.append(_tool(world, token, tool, arguments or {}))
        finally:
            answered.set()
            connector.send_text(
                message("heartbeat", {"running_turn_ids": [], "free_turn_slots": 0})
            )

    call = threading.Thread(target=run, daemon=True)
    call.start()
    while True:
        received: dict[str, JsonValue] = connector.receive_json()
        if received["type"] == "draft.read":
            _answer(connector, received, text)
        elif received["type"] == "heartbeat.ack" and answered.is_set():
            break
    call.join(_CALL_SECONDS)
    assert results, f"{tool} did not answer"
    return results[0]
