"""NRESE as the server's child (`server_process.py`; ADR-0049 decision 4), against a stand-in
program (`fake_nrese_server.py`) with NRESE's start line and none of its engine; the pinned
binary's own test is `nrese/test_nrese_child_binary.py`, in the exchange lane.

Spec: the module's docstring and rule stop-processes-by-tree: the child answers on the address
its start log names, with the token made for it; it sees none of the server's environment; a
log it floods never stops it; stop, restart and idle stop leave no process of it; and no NRESE
outlives a server that is killed. POSIX only, as NRESE is (G-19).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.data.nrese.server_process import NreseServer
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.data.nrese.client import NreseClient

FAKE: Final = Path(__file__).with_name("fake_nrese_server.py")
LIMIT: Final = 16 * 1024 * 1024
PINNED: Final = "0123456789abcdef0123456789abcdef01234567"

pytestmark = pytest.mark.skipif(os.name != "posix", reason="NRESE runs on POSIX only (G-19)")


def _binary(tmp_path: Path, build_id: str) -> Path:
    """An executable that runs the stand-in with this test's Python, as a build `build_id`."""
    binary = tmp_path / "nrese-server"
    binary.write_text(
        f'#!/bin/sh\nexport FAKE_BUILD_ID="{build_id}"\nexec "{sys.executable}" "{FAKE}"\n'
    )
    binary.chmod(0o755)
    return binary


@pytest.fixture
def fake_binary(tmp_path: Path) -> Path:
    return _binary(tmp_path, f"nrese-server fake nrese:draft-check/2 {PINNED}")


def _server(binary: Path, tmp_path: Path, idle_stop_seconds: float | None = None) -> NreseServer:
    data = tmp_path / "nrese-data"
    data.mkdir(exist_ok=True)
    return NreseServer(
        binary,
        expected_revision=PINNED,
        data_directory=data,
        response_limit_bytes=LIMIT,
        idle_stop_seconds=idle_stop_seconds,
    )


def _get(client: NreseClient, path: str) -> dict[str, object]:
    with urllib.request.urlopen(client.root + path, timeout=5) as answer:  # noqa: S310 - loopback
        loaded: dict[str, object] = json.loads(answer.read())
    return loaded


async def _pid(server: NreseServer) -> int:
    async with server.client() as client:
        pid = (await asyncio.to_thread(_get, client, "/pid"))["pid"]
    assert isinstance(pid, int)
    return pid


def _gone(pid: int, seconds: float = 5.0) -> bool:
    """Whether `pid` is gone (or a zombie nobody reaps yet) within `seconds`."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            state = Path(f"/proc/{pid}/status").read_text()
        except (FileNotFoundError, ProcessLookupError):  # gone, also while it was read
            return True
        if "\nState:\tZ" in state:
            return True
        time.sleep(0.05)
    return False


@pytest.mark.asyncio
async def test_the_child_answers_where_its_start_log_says_with_its_own_token(
    fake_binary: Path, tmp_path: Path
) -> None:
    server = _server(fake_binary, tmp_path)
    try:
        async with server.client() as client:
            build = await asyncio.to_thread(client.build, 5.0)
    finally:
        await server.stop()
    assert build.version == "fake"


@pytest.mark.asyncio
async def test_the_child_sees_none_of_the_servers_environment(
    fake_binary: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DMW_FICTIONAL_SECRET", "not for NRESE")
    server = _server(fake_binary, tmp_path)
    try:
        async with server.client() as client:
            names = (await asyncio.to_thread(_get, client, "/env"))["names"]
    finally:
        await server.stop()
    assert isinstance(names, list)
    assert "DMW_FICTIONAL_SECRET" not in names
    # What NRESE gets, and what the stand-in's own script, shell and Python (locale) add.
    allowed = {"PATH", "NO_COLOR", "PWD", "FAKE_BUILD_ID", "SHLVL", "_", "LC_CTYPE"}
    assert {name for name in names if not name.startswith("NRESE_")} <= allowed


@pytest.mark.parametrize(
    "build_id",
    [
        "nrese-server fake nrese:draft-check/2 ffffffffffffffffffffffffffffffffffffffff",
        "nrese-server fake nrese:draft-check/2",
    ],
    ids=["another revision", "no revision"],
)
@pytest.mark.asyncio
async def test_a_build_other_than_the_pinned_one_is_never_used(
    tmp_path: Path, build_id: str
) -> None:
    """ADR-0049, version skew: the start fails, and no process of the child is left."""
    server = _server(_binary(tmp_path, build_id), tmp_path)
    try:
        with pytest.raises(DmwError) as refused:
            async with server.client():
                pass
        assert refused.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
        assert server.process_id is None
        assert _gone(int((tmp_path / "nrese-data" / "pid").read_text()))
    finally:
        await server.stop()


@pytest.mark.asyncio
async def test_a_child_that_floods_its_log_keeps_answering(
    fake_binary: Path, tmp_path: Path
) -> None:
    server = _server(fake_binary, tmp_path)
    try:
        async with server.client() as client:
            for _ in range(3):  # 384 KiB in all, several times what a pipe holds
                await asyncio.to_thread(_get, client, "/flood")
            assert await asyncio.wait_for(asyncio.to_thread(client.ready, 5.0), 10)
    finally:
        await server.stop()


@pytest.mark.asyncio
async def test_stop_leaves_no_process_of_the_child(fake_binary: Path, tmp_path: Path) -> None:
    server = _server(fake_binary, tmp_path)
    pid = await _pid(server)
    wrapper = server.process_id
    await server.stop()
    assert wrapper is not None
    assert _gone(pid)
    assert _gone(wrapper)


@pytest.mark.asyncio
async def test_restart_ends_the_whole_child_and_the_next_use_starts_a_fresh_one(
    fake_binary: Path, tmp_path: Path
) -> None:
    server = _server(fake_binary, tmp_path)
    try:
        before = await _pid(server)
        await server.restart("a fictional distrust")
        assert _gone(before)
        assert await _pid(server) != before
    finally:
        await server.stop()


@pytest.mark.asyncio
async def test_a_wrapper_killed_from_outside_leaves_no_nrese_after_the_restart(
    fake_binary: Path, tmp_path: Path
) -> None:
    """Its group may outlive it (NRESE and the wrapper's reader), so its closed input ends it."""
    server = _server(fake_binary, tmp_path)
    try:
        before = await _pid(server)
        wrapper = server.process_id
        assert wrapper is not None
        os.kill(wrapper, 9)  # SIGKILL from outside, by its own PID
        assert await asyncio.to_thread(_gone, wrapper)
        await server.restart("a fictional distrust")
        assert await asyncio.to_thread(_gone, before)
        assert await _pid(server) != before
    finally:
        await server.stop()


@pytest.mark.asyncio
async def test_an_idle_child_stops_and_holds_nothing(fake_binary: Path, tmp_path: Path) -> None:
    server = _server(fake_binary, tmp_path, idle_stop_seconds=0.2)
    try:
        pid = await _pid(server)
        assert await asyncio.to_thread(_gone, pid)  # idle for 0.2 s, then stopped
    finally:
        await server.stop()


def test_no_nrese_outlives_a_server_that_is_killed(fake_binary: Path, tmp_path: Path) -> None:
    """A parent that started the child and is killed with SIGKILL (no stop runs): the child's
    input closes with the parent, and the wrapper ends NRESE."""
    data = tmp_path / "nrese-data"
    data.mkdir()
    parent = f"""
import asyncio, json, sys, urllib.request
from pathlib import Path
from dmw.data.nrese.server_process import NreseServer
async def main():
    server = NreseServer(Path({str(fake_binary)!r}), expected_revision={PINNED!r},
                         data_directory=Path({str(data)!r}),
                         response_limit_bytes=1024, idle_stop_seconds=None)
    async with server.client() as client:
        with urllib.request.urlopen(client.root + "/pid", timeout=5) as answer:
            print(json.loads(answer.read())["pid"], flush=True)
        await asyncio.sleep(3600)
asyncio.run(main())
"""
    process = subprocess.Popen(  # noqa: S603 - this test's own Python and code
        [sys.executable, "-c", parent], stdout=subprocess.PIPE, env=os.environ.copy()
    )
    assert process.stdout is not None
    with process.stdout:
        try:
            pid = int(process.stdout.readline())
        finally:
            process.kill()  # SIGKILL on POSIX: no stop of the parent runs
            process.wait(timeout=10)
    gone = _gone(pid, seconds=10.0)
    if not gone:  # never leave the stand-in running on the test host
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, 9)
    assert gone
