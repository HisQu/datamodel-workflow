"""mcp-endpoint.md, Results in parts, through the endpoint: a running turn's agent reads a
result larger than one answer to its end in parts, each answer within the limit, and every
tool's published output schema allows a part."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.routes.threads.test_threads_routes import _rpc, _started_turn, _tool
from tests.api.threads_setup import SERVER_ORIGIN, accept_turn, build_api_world, connected_connector
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import at

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

INLINE_LIMIT: Final = 1200
"""The setting's least."""
RESULT_CAP: Final = 30_000
"""The most a result may be, so that with `INLINE_LIMIT` it still takes at most half a turn's
calls."""
LONG_ENTRY: Final = " ".join(f"Petrus Fictus {number} cler. Fictae dioc." for number in range(150))
"""A fictional document of about 5,000 characters: its read is larger than one answer."""


@pytest.fixture
def small_answers_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
            f"[threads.mcp_endpoint]\nmaximum_inline_result_characters = {INLINE_LIMIT}\n"
            f"maximum_tool_result_characters = {RESULT_CAP}\n"
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client, entry=LONG_ENTRY)
    finally:
        release_test_database(settings)


def test_a_read_over_the_limit_is_read_to_its_end_in_parts(
    small_answers_world: ApiWorld,
) -> None:
    world = small_answers_world
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        token = str(at(start, "mcp", "token"))
        accept_turn(connector, start)
        listed = at(_rpc(world, token, "tools/list"), "result", "tools")
        assert isinstance(listed, list)
        schemas = {str(at(tool, "name")): at(tool, "outputSchema") for tool in listed}
        assert at(schemas["read_source_text"], "anyOf", 1, "required") == [
            "result",
            "tool",
            "part",
            "parts",
            "text",
        ]

        answer = _tool(world, token, "read_source_text", {"reference": "1/1"})
        assert answer["isError"] is False, answer
        texts = [str(at(answer, "structuredContent", "text"))]
        parts = at(answer, "structuredContent", "parts")
        assert isinstance(parts, int)
        assert parts > 1
        result = str(at(answer, "structuredContent", "result"))
        for part in range(2, parts + 1):
            more = _tool(world, token, "read_result_part", {"result": result, "part": part})
            assert more["isError"] is False, more
            assert len(str(at(more, "content", 0, "text"))) <= INLINE_LIMIT
            texts.append(str(at(more, "structuredContent", "text")))

    read = json.loads("".join(texts))
    assert read["text"] == LONG_ENTRY
    entries = world.client.get(
        f"/api/threads/{world.thread_id}/entries", headers=world.headers
    ).json()["entries"]
    calls = [entry["payload"] for entry in entries if entry["payload"]["kind"] == "tool_call"]
    assert [call["tool"] for call in calls] == ["read_source_text"] + ["read_result_part"] * (
        parts - 1
    )
    assert all(call["outcome"] == "ok" for call in calls)
