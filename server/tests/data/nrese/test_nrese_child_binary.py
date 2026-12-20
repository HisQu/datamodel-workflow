"""The pinned NRESE as the server's child (`server_process.py`; ADR-0049 decision 4): it starts,
classifies and leaves no process behind. The exchange lane copies the binary out of the NRESE
image it builds (DMW_TEST_NRESE_BINARY); the behaviours are stated in `../test_nrese_child.py`.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Final

import pytest

from dmw.data.nrese.client import NreseReasoning
from dmw.data.nrese.server_process import NreseServer
from tests.data.test_nrese_child import _gone

BINARY: Final = os.environ.get("DMW_TEST_NRESE_BINARY")


@pytest.mark.skipif(not BINARY, reason="the exchange lane provides NRESE's binary")
@pytest.mark.asyncio
async def test_the_pinned_nrese_runs_as_a_child_and_leaves_nothing(tmp_path: Path) -> None:
    assert BINARY is not None
    data = tmp_path / "nrese-data"
    data.mkdir()
    server = NreseServer(
        Path(BINARY),
        data_directory=data,
        response_limit_bytes=16 * 1024 * 1024,
        idle_stop_seconds=None,
    )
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
