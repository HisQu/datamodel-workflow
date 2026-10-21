"""Cancelling a driver's pending connect closes its socket before shutdown returns."""

from __future__ import annotations

import asyncio
import socket

import pytest
from pymongo.pool_options import PoolOptions

from dmw.kernel.persistence import mongo as mongo_connect


@pytest.mark.asyncio
@pytest.mark.parametrize("connect_fails", [False, True])
async def test_cancelled_connect_drains_and_closes_the_socket(
    monkeypatch: pytest.MonkeyPatch, *, connect_fails: bool
) -> None:
    started, finish = asyncio.Event(), asyncio.Event()
    raw = socket.socket()

    async def connect(_address: tuple[str, int], _options: PoolOptions) -> socket.socket:
        started.set()
        await finish.wait()
        if connect_fails:
            raw.close()
            message = "Fictional connection refusal"
            raise OSError(message)
        return raw

    monkeypatch.setattr(mongo_connect, "_driver_connect", connect)
    pending = asyncio.create_task(
        mongo_connect.cancellation_safe_connect(("127.0.0.1", 1), PoolOptions())
    )
    try:
        await started.wait()
        pending.cancel()
        await asyncio.sleep(0)
        assert not pending.done(), "shutdown waits for the socket's owner to finish"
        finish.set()
        with pytest.raises(asyncio.CancelledError):
            await pending
        assert raw.fileno() == -1
    finally:
        finish.set()
        raw.close()
        if not pending.done():
            await asyncio.gather(pending, return_exceptions=True)
