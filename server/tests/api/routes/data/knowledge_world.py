"""Helpers of the knowledge-data HTTP world (its fixtures are in this folder's conftest):
a fake connector annotates the invented entry, a curator accepts it in its acceptance
step, members join. Other
route tests reuse them. Fictional people, devices and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.accounts import SystemGroup
from tests.api.account_signup import verify_and_approve
from tests.api.project_groups import curate_kind, project_group_id
from tests.api.routes.data.acceptance import add_acceptance_workflow, decide_in_review
from tests.api.routes.threads.test_threads_routes import _started_turn, _tool
from tests.api.threads_setup import (
    accept_turn,
    connected_connector,
    message,
    receive_until,
)
from tests.support import at
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from httpx2 import Response
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional
IRI_BASE: Final = "http://dmw.example.invalid/id"


def ok(response: Response, status: int = 200) -> dict[str, JsonValue]:
    assert response.status_code == status, response.text
    body: dict[str, JsonValue] = response.json()
    return body


def member(world: ApiWorld, email: str, joins: SystemGroup | None) -> tuple[dict[str, str], str]:
    """Someone invited by the world's administrator, carrying the world project's starter group
    `joins` (GS-7) or into no project, signed in: their headers and account ID."""
    groups = (
        []
        if joins is None
        else [project_group_id(world.client, world.headers, world.project_id, joins)]
    )
    invitation = ok(
        world.client.post(
            "/api/accounts/invitations",
            headers=world.headers,
            json={"email": email, "account_role": "member", "groups": groups},
        ),
        201,
    )
    ok(
        world.client.post(
            "/api/accounts/invitations/acceptance",
            json={
                "acceptance_token": invitation["acceptance_token"],
                "password": PASSWORD,
                "display_name": "Fictional member",
            },
        ),
        201,
    )
    verify_and_approve(world.client, email, world.headers)
    session = ok(
        world.client.post(
            "/api/accounts/sessions",
            json={"email": email, "password": PASSWORD, "transport": "bearer"},
        ),
        201,
    )
    return {"Authorization": f"Bearer {session['session_token']}"}, str(
        at(session, "session", "user", "id")
    )


def annotated(world: ApiWorld) -> None:
    """The step runs on the fake connector, which submits two annotations and finishes."""
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        token = str(at(start, "mcp", "token"))
        accept_turn(connector, start)
        submitted = _tool(
            world,
            token,
            "submit_annotations",
            {
                "annotations": [
                    {"segment_path": "head", "quote": "Ortwin Fabelmann", "label": "person"},
                    {"segment_path": "subentry.1", "quote": "Sonstwo", "label": "place"},
                ]
            },
        )
        assert submitted["isError"] is False, submitted
        connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
        receive_until(connector, "turn.finished.ack")


def curated(world: ApiWorld) -> tuple[str, str, dict[str, str]]:
    """An annotated, accepted result: its source, its route path, and a reader's headers."""
    client = world.client
    annotated(world)
    listed = ok(
        client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    source = str(at(listed, "items", 0, "source"))
    thread_id, entry = source.split("#")
    path = f"/api/knowledge-data/extractions/{thread_id}/{entry}"
    administrator = str(
        at(ok(client.get("/api/accounts/sessions/current", headers=world.headers)), "user", "id")
    )
    curate_kind(client, world.headers, world.project_id, administrator, "label_list")
    add_acceptance_workflow(client, world.headers, world.project_id, administrator)
    decide_in_review(client, world.headers, source)
    reader, _ = member(world, "bo.reader@example.invalid", SystemGroup.READERS)
    return source, path, reader
