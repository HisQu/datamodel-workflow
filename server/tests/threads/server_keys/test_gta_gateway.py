"""The server's GTA gateway against fictional sidecars that never answer a request: a
request that times out is cancelled in GTA, so its tool loop stops spending, and a GTA
that stops reading is unavailable (provider-loops PL-01)."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.server_keys.gta_client import GtaGateway

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.asyncio

_SILENT_GTA = """
import json, sys
with open(sys.argv[1], "a", encoding="utf-8") as record:
    for line in sys.stdin:
        message = json.loads(line)
        record.write(message.get("method", "") + "\\n")
        record.flush()
        if message.get("method") == "initialize":
            print(json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": {}}), flush=True)
        if message.get("method") == "shutdown":
            break
"""


async def test_a_request_that_times_out_is_cancelled_in_gta(tmp_path: Path) -> None:
    script, record = tmp_path / "silent_gta.py", tmp_path / "methods.txt"
    script.write_text(_SILENT_GTA, encoding="utf-8")
    gateway = GtaGateway(
        [sys.executable, str(script), str(record)],
        cache_directory=tmp_path / "cache",
        routes=list,
        idle_stop_seconds=60,
    )
    sent: list[str] = []
    try:
        with pytest.raises(TimeoutError):
            await gateway.call(
                "completion.tool_loop",
                {},
                on_sent=lambda: sent.append("sent"),
                timeout_seconds=0.5,
            )
    finally:
        await gateway.close()

    assert sent == ["sent"]
    assert record.read_text(encoding="utf-8").split() == [
        "initialize",
        "completion.tool_loop",
        "completion.cancel",
        "shutdown",
    ]


_DEAF_GTA = """
import json, os, sys, time
message = json.loads(sys.stdin.readline())
print(json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": {}}), flush=True)
os.close(0)
time.sleep(3)
"""


async def test_a_gta_that_stops_reading_fails_the_request_as_unavailable(tmp_path: Path) -> None:
    """A closed pipe is GTA being unavailable (`DmwError`), which ends the turn, never a bare
    transport error that would skip it."""
    script = tmp_path / "deaf_gta.py"
    script.write_text(_DEAF_GTA, encoding="utf-8")
    gateway = GtaGateway(
        [sys.executable, str(script)],
        cache_directory=tmp_path / "cache",
        routes=list,
        idle_stop_seconds=60,
    )
    failure: DmwError | None = None
    try:
        for _attempt in range(20):  # the closed pipe shows on a write after it closed
            try:
                await gateway.call(
                    "completion.tool_loop", {"padding": "x" * 65536}, timeout_seconds=0.05
                )
            except TimeoutError:
                continue
            except DmwError as error:
                failure = error
                break
    finally:
        await gateway.close()

    assert failure is not None, "every request was written although GTA stopped reading"
    assert failure.code is ErrorCode.DEPENDENCY_UNAVAILABLE
