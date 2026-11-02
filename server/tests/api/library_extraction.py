"""The pinned library extraction world: a fake connector, the seeded fictional library bound
to a project, and its extraction thread. Used by the API tests of the seeded library."""

from __future__ import annotations

import base64
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from dmw.content.process.definition_files import PROCESS_CONTENT_TYPES, lifecycle_field
from dmw.content.process.lifecycle import lifecycle_transition_problem
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.routes.data.test_instance_data_routes import (
    MODEL,
    _ok,
)
from tests.api.threads_setup import SERVER_ORIGIN, SUBPROTOCOL, message, receive_until
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each, facts_of
from tests.threads.fictional_threads import capability_report, finished_payload

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from dmw.seeding import ProcessSeed
    from dmw.seeding.process_seed import SeedItem
    from tests.api.threads_setup import ApiWorld

LIBRARY = Path(__file__).resolve().parents[2] / "seed" / "library"
WORKFLOW = "01a15e6f-3a8e-702a-97f7-3ac811a95a50"


@contextmanager
def connected_connector(world: ApiWorld) -> Iterator[WebSocketTestSession]:
    """The fake connector supports both tool turns and agent turns."""
    with world.client.websocket_connect(
        "/api/connectors/live", subprotocols=[SUBPROTOCOL]
    ) as socket:
        challenge = socket.receive_json()
        nonce = challenge["payload"]["nonce"]
        signature = world.private_key.sign(
            f"dmw-connector-auth/1\n{SERVER_ORIGIN}\n{world.connector_id}\n{nonce}".encode()
        )
        socket.send_text(
            message(
                "auth.response",
                {
                    "connector_id": world.connector_id,
                    "signature": base64.urlsafe_b64encode(signature).rstrip(b"=").decode(),
                    "connector_version": "0.0.1-fictional",
                    "protocol_versions": [1],
                    "features": ["tool_runs/1"],
                },
            )
        )
        assert socket.receive_json()["type"] == "connection.welcome"
        socket.send_text(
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
        assert socket.receive_json()["type"] == "connector.hello.ack"
        yield socket


def prepare(
    socket: WebSocketTestSession, start: dict[str, JsonValue], expanded: JsonValue = None
) -> None:
    """The connector finishes the expand tool's turn with `expanded`; without it, with the
    units unchanged, the answer of an empty abbreviation table."""
    assert at(start, "route", "kind") == "tool_runtime"
    units = at(start, "tool", "inputs", "units", "value") if expanded is None else expanded
    assert isinstance(units, list)
    socket.send_text(
        message(
            "turn.accepted",
            {
                "turn_id": start["turn_id"],
                "attempt": start["attempt"],
            },
        )
    )
    socket.send_text(
        message(
            "turn.finished",
            {
                "turn_id": start["turn_id"],
                "attempt": start["attempt"],
                "outcome": "completed",
                "tool_run": {
                    "runtime": {
                        "runtime": "node",
                        "runtime_version": "24.3.0",
                        "sdk_version": "1.0.0",
                    },
                    "run_digest": str(at(start, "tool", "run_digest")),
                    "memoized": False,
                    "outputs": {
                        "expanded": {
                            "kind": "text_units",
                            "value": units,
                            "digest": jcs_digest(units),
                        }
                    },
                    "usage": finished_payload(str(start["turn_id"]))["usage"],
                },
                "provider_contact": "none",
                "problem": None,
                "started_at": "2026-10-20T09:00:00.000Z",
                "finished_at": "2026-10-20T09:00:01.000Z",
            },
        )
    )
    receive_until(socket, "turn.finished.ack")


def library_thread(world: ApiWorld, library_project_id: str) -> None:
    """Bind the project to the seeded library and start the library extraction thread."""
    bindings = bind_library(world, library_project_id)
    api = DmwApiClient(TestClientTransport(world.client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    world.thread_body = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/threads",
            headers=world.headers,
            json={
                "title": "Extract the fictional entry",
                "workflow": api.item_reference(library_project_id, WORKFLOW),
                "bindings": bindings,
                "settings": facts_of(world.thread_body)["settings"],
                "client_request_id": "library-extraction",
            },
        ),
        201,
    )


def seed_library(world: ApiWorld) -> str:
    """Seed the current library, the costly part of the world; the library's project ID."""
    api = DmwApiClient(TestClientTransport(world.client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    return seed_processes(
        api, current_library(), project_name="Fictional library", user=user
    ).project_id


def current_library() -> ProcessSeed:
    """The shipped library as a new project can hold it, without the history that made it:
    its items but those no new item may be (deprecated ones, which only a history makes).
    The rest pin one another's current versions (`seed/library/repin.py --check`, run by
    tests/seed/test_library_seed.py), so they are their own dependency closure. History replay
    is defended by `test_the_installation_replays_the_library_history_into_its_own_project`
    in tests/content/upgrades/test_process_ontology_upgrade.py; first-start/restart by
    tests/api/test_dmw_library_labels.py and tests/api/test_dmw_library_restart.py, sharing
    tests/api/shipped_library.py's starts."""
    seed = read_process_seed(LIBRARY)
    layers = tuple(
        replace(layer, items=tuple(item for item in layer.items if _may_start(item)))
        for layer in seed.layers
    )
    return replace(seed, layers=layers, history=())


def _may_start(item: SeedItem) -> bool:
    content = item.file.content
    if not isinstance(content, PROCESS_CONTENT_TYPES):
        return True
    return lifecycle_transition_problem(None, lifecycle_field(content)) is None


def bind_library(world: ApiWorld, library_project_id: str) -> dict[str, JsonValue]:
    """Bind the project to the seeded library; the world's Thread bindings at the bound content."""
    client = world.client
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    library_version = api.project_content(library_project_id).latest_version
    roles: dict[str, JsonValue] = {}
    edits: list[JsonValue] = [
        {"operation": "create", "content": item.model_dump(mode="json")} for item in MODEL
    ]
    for number, (role, name, text) in enumerate(
        (
            ("corpus_description", "Fictional register", "An invented register of clerics."),
            (
                "annotation_guideline",
                "Fictional extraction guideline",
                "Extract only explicit facts.",
            ),
            (
                "ontology_conventions",
                "Fictional conventions",
                "Use only the pinned fictional model.",
            ),
        ),
        start=1,
    ):
        # Stable fictional IDs keep the bindings readable.
        item_id = f"019a0000-0000-7000-8000-{number:012d}"
        roles[role] = item_id
        edits.append(
            {
                "operation": "create",
                "item_id": item_id,
                "content": {"kind": "prompt", "name": name, "text": text, "description": text},
            }
        )
    table_id = "019a0000-0000-7000-8000-000000000004"
    roles["abbreviation_table"] = table_id
    edits.append(
        {
            "operation": "create",
            "item_id": table_id,
            "content": {
                "kind": "artifact",
                "name": "Fictional abbreviations",
                "description": "Empty fictional abbreviation table.",
                "derived_from": [],
                "media_type": "application/json",
                "schema": "dmw-abbreviation-table/1",
                "content": {"entries": [], "case_sensitive": True, "source": "Fictional test"},
            },
        }
    )
    edits.append(
        {
            "operation": "create",
            "content": {
                "kind": "artifact",
                "derived_from": [],
                "name": "Fictional bindings",
                "description": "Binds the extraction roles to fictional data.",
                "media_type": "application/json",
                "schema": "dmw-bindings/1",
                "content": {
                    "module": "project",
                    "libraries": {library_project_id: str(library_version)},
                    "roles": roles,
                    "workflows": [WORKFLOW],
                },
            },
        }
    )
    view = _ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            headers=world.headers,
            json={"title": "Bind the fictional extraction project", "edits": edits},
        ),
        201,
    )
    change_set_id = str(at(view, "change_set", "change_set_id"))
    review = api.review(change_set_id)
    # PCQ-5 checks only the project's own Workflows and those its bindings name.
    assert not review.open_findings.needs_acknowledgement, review.open_findings
    api.merge(change_set_id, review.review.head, "Reviewed fictional model and bindings.")
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(bindings, dict)
    return {**bindings, "content_version": f"{content['collection_id']}@{view['head']}"}


def extractions(world: ApiWorld) -> list[dict[str, JsonValue]]:
    listing = _ok(
        world.client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    results = []
    for summary in each(listing, "items"):
        thread, number = str(at(summary, "source")).split("#")
        results.append(
            _ok(
                world.client.get(
                    f"/api/knowledge-data/extractions/{thread}/{number}", headers=world.headers
                )
            )
        )
    return results
