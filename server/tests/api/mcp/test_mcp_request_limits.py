"""The MCP endpoint checks the token before it reads a body, and reads only up to its limit
(security review L-7). Fictional requests only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from tests.api.routes.threads.test_threads_routes import MCP_HEADERS, _started_turn
from tests.api.test_foreign_references import api_world
from tests.api.threads_setup import connected_connector

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

__all__ = ["api_world"]

OVERSIZED: Final = b"x" * (4 * 1024 * 1024 + 1)
"""One byte over threads.mcp_endpoint.maximum_request_bytes (4 MiB)."""


def test_an_oversized_request_without_a_token_is_refused_as_unauthenticated(
    api_world: ApiWorld,
) -> None:
    response = api_world.client.post("/api/mcp", headers=MCP_HEADERS, content=OVERSIZED)

    assert response.status_code == 401


def test_an_oversized_request_with_a_token_is_refused_as_too_large(api_world: ApiWorld) -> None:
    world = api_world
    with connected_connector(world) as connector:
        mcp = _started_turn(world, connector)["mcp"]
        assert isinstance(mcp, dict)
        response = world.client.post(
            "/api/mcp",
            headers={**MCP_HEADERS, "Authorization": f"Bearer {mcp['token']}"},
            content=OVERSIZED,
        )

    assert response.status_code == 413
