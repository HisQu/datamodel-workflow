"""Where a Run sits in one person's list, over HTTP: what brings a settled Run back (T-5). Real
path: the staged Run of `build_api_world`. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.routes.threads.test_thread_gaps_routes import _ok, api_world
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration
__all__ = ["api_world"]


def _place(world: ApiWorld, headers: dict[str, str], event: str) -> object:
    """`event` on the world's Run in the list of whoever `headers` sign in; its new state."""
    path = f"/api/threads/{world.thread_id}/placement"
    return at(_ok(world, "POST", path, headers, json={"event": event}), "state")


def _placed(world: ApiWorld, headers: dict[str, str]) -> object:
    """Where the world's Run sits in the list of whoever `headers` sign in."""
    path = f"/api/projects/{world.project_id}/thread-placements"
    (listed,) = each(_ok(world, "GET", path, headers))
    return at(listed, "state")


def test_one_reopen_brings_a_settled_and_ended_run_back_to_its_hosts_list(
    api_world: ApiWorld,
) -> None:
    """T-5: a Run its host settled and ended is open and back in their list after one Reopen. A
    refused Reopen, as the Run is open already, leaves it settled."""
    world = api_world
    thread = f"/api/threads/{world.thread_id}"
    keeps: dict[str, JsonValue] = {"settle_waiting": "keep_waiting"}
    _ok(world, "PATCH", "/api/accounts/users/me/preferences", world.headers, json=keeps)
    assert _place(world, world.headers, "settle") == "settled"
    _ok(world, "POST", f"{thread}/close", world.headers)
    _ok(world, "POST", f"{thread}/reopen", world.headers)
    (line,) = each(_ok(world, "GET", f"/api/projects/{world.project_id}/threads", world.headers))
    assert at(line, "state") == "saved"
    assert _placed(world, world.headers) == "active"

    assert _place(world, world.headers, "settle") == "settled"
    refused = world.client.post(f"{thread}/reopen", headers=world.headers)
    assert (refused.status_code, refused.json()["code"]) == (409, "illegal_state_transition")
    assert _placed(world, world.headers) == "settled"
