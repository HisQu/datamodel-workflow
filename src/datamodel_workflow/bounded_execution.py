"""One interruptible, network-disabled subprocess boundary for offline tools."""

from __future__ import annotations

import multiprocessing
import socket
from collections.abc import Callable
from multiprocessing.connection import wait


def _reject_network(*_args: object, **_kwargs: object) -> None:
    raise RuntimeError("network access is disabled for validation")


def disable_network() -> None:
    """Called inside a spawned child, after multiprocessing established its pipe."""
    setattr(socket, "socket", _reject_network)  # noqa: B010 - replace constructor in child
    setattr(socket, "create_connection", _reject_network)  # noqa: B010


def run_bounded(
    worker: Callable[..., None],
    args: tuple[object, ...],
    *,
    seconds: float,
    label: str,
) -> object:
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe(duplex=False)
    process = context.Process(target=worker, args=(child, *args), daemon=True)
    process.start()
    child.close()
    try:
        ready = wait([parent, process.sentinel], timeout=seconds)
        if not ready:
            raise TimeoutError(f"{label} exceeded {seconds:g} seconds")
        if parent not in ready and not parent.poll(0):
            raise ValueError(f"{label} worker exited without a result")
        try:
            return parent.recv()
        except EOFError as exc:
            raise ValueError(f"{label} worker exited without a result") from exc
    finally:
        if process.is_alive():
            process.terminate()
        process.join(timeout=1)
        parent.close()
