"""The pinned NRESE as the server's child (`server_process.py`; ADR-0049 decision 4): it starts,
classifies and leaves no process behind. The exchange lane copies the binary out of the NRESE
image it builds (DMW_TEST_NRESE_BINARY); the behaviours are stated in `../test_nrese_child.py`.
"""

from __future__ import annotations

import asyncio
import os
import re
from pathlib import Path
from typing import Final

import pytest

from dmw.data.nrese.client import NreseReasoning
from dmw.data.nrese.server_process import NreseServer
from dmw.kernel.errors import DmwError, ErrorCode
from tests.data.test_nrese_child import _gone

BINARY: Final = os.environ.get("DMW_TEST_NRESE_BINARY")
JUSTFILE: Final = Path(__file__).parents[4] / "justfile"
"""The pin's one home: `nrese_commit`, which the lane's image is built from."""

pytestmark = [
    pytest.mark.skipif(not BINARY, reason="the exchange lane provides NRESE's binary"),
    pytest.mark.asyncio,
]


def _server(tmp_path: Path, expected_revision: str | None) -> NreseServer:
    assert BINARY is not None
    data = tmp_path / "nrese-data"
    data.mkdir(parents=True)
    return NreseServer(
        Path(BINARY),
        expected_revision=expected_revision,
        data_directory=data,
        response_limit_bytes=16 * 1024 * 1024,
        idle_stop_seconds=None,
    )


async def test_the_pinned_nrese_runs_as_a_child_and_leaves_nothing(tmp_path: Path) -> None:
    server = _server(tmp_path, expected_revision=None)
    try:
        async with server.client() as client:
            repository = "dmw-child-test"
            await asyncio.to_thread(
                lambda: client.create_repository(
                    repository, NreseReasoning.DISABLED, query_timeout_ms=10_000, seconds=10.0
                )
            )
            answer = await asyncio.to_thread(client.classification, repository, 10.0)
            wrapper = server.process_id
    finally:
        await server.stop()
    assert answer.consistent is True
    assert wrapper is not None
    assert _gone(wrapper)


async def test_a_pinned_server_takes_this_binary_exactly_when_it_names_the_pin(
    tmp_path: Path,
) -> None:
    """R3 on the real binary. OWL-RS's image builds without NRESE_BUILD_REVISION, so the
    exchange lane's binary names no revision and is refused; a binary built with the pin (the
    fleet's, and the server image's under R2) is taken."""
    unchecked = _server(tmp_path, expected_revision=None)
    try:
        async with unchecked.client() as client:
            build = await asyncio.to_thread(client.build_id, 10.0)
    finally:
        await unchecked.stop()
    pinned = re.search(r'^nrese_commit := "([0-9a-f]{40})"$', JUSTFILE.read_text(), re.MULTILINE)
    assert pinned is not None
    server = _server(tmp_path / "pinned", expected_revision=pinned.group(1))
    try:
        if build.split()[-1] == pinned.group(1):
            async with server.client():
                pass
        else:
            with pytest.raises(DmwError) as refused:
                async with server.client():
                    pass
            assert refused.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    finally:
        await server.stop()
