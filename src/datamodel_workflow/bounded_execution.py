"""One interruptible, network-disabled subprocess boundary for offline tools."""

from __future__ import annotations

import multiprocessing
import socket
import threading
from collections.abc import Callable, Mapping
from multiprocessing.connection import Connection, wait
from multiprocessing.process import BaseProcess
from typing import TypeVar, cast

from .errors import IntegrityViolation, InvalidRequest, ResourceNotFound

T = TypeVar("T")
# Process.start() polls the global child registry.  A concurrent close must not
# invalidate a handle already captured by that poll, particularly on Windows.
_process_lifecycle = threading.Lock()


def _reject_network(*_args: object, **_kwargs: object) -> None:
    raise RuntimeError("network access is disabled for validation")


def _disable_network() -> None:
    """Called inside a spawned child, after multiprocessing established its pipe."""
    setattr(socket, "socket", _reject_network)  # noqa: B010 - replace constructor in child
    setattr(socket, "create_connection", _reject_network)  # noqa: B010


def _execute(connection: Connection, function: Callable[..., object],
             args: tuple[object, ...], kwargs: Mapping[str, object]) -> None:
    """Run one socket-free call and report its value or bounded failure."""
    try:
        _disable_network()
        connection.send((True, function(*args, **kwargs)))
    except Exception as error:  # noqa: BLE001 - process boundary returns failures
        connection.send((False, type(error).__name__, str(error)[:10_000]))
    finally:
        connection.close()


def _stop_process(process: BaseProcess | None) -> None:
    """Reap a started child and release its process handle."""
    if process is None:
        return
    if process.pid is not None:
        if process.is_alive():
            process.terminate()
        process.join(timeout=1)
        if process.is_alive():
            process.kill()
            process.join()
    with _process_lifecycle:
        process.close()


def run_bounded(
    function: Callable[..., T],
    args: tuple[object, ...],
    *,
    seconds: float,
    label: str,
    kwargs: Mapping[str, object] | None = None,
) -> T:
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe(duplex=False)
    process = None
    try:
        process = context.Process(target=_execute, args=(child, function, args, kwargs or {}), daemon=True)
        with _process_lifecycle:
            process.start()
        child.close()
        ready = wait([parent, process.sentinel], timeout=seconds)
        if not ready:
            raise TimeoutError(f"{label} exceeded {seconds:g} seconds")
        if parent not in ready and not parent.poll(0):
            raise ValueError(f"{label} worker exited without a result")
        try:
            result = parent.recv()
        except EOFError as exc:
            raise ValueError(f"{label} worker exited without a result") from exc
        if not isinstance(result, tuple) or not result:
            raise ValueError(f"{label} worker returned an invalid result")
        if result[0] is True and len(result) == 2:
            return cast(T, result[1])
        if result[0] is False and len(result) == 3:
            # Preserve deliberate domain failures across the process boundary.
            # Unknown exceptions retain the generic failure path, never client status.
            if result[1] == InvalidRequest.__name__:
                raise InvalidRequest(result[2])
            if result[1] == ResourceNotFound.__name__:
                raise ResourceNotFound(result[2])
            if result[1] == IntegrityViolation.__name__:
                raise IntegrityViolation(result[2])
            raise ValueError(f"{result[1]}: {result[2]}")
        raise ValueError(f"{label} worker returned an invalid result")
    finally:
        child.close()
        try:
            _stop_process(process)
        finally:
            parent.close()
