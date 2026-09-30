"""One interruptible, network-disabled subprocess boundary for offline tools."""

from __future__ import annotations

import multiprocessing
import socket
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from multiprocessing.connection import Connection, wait
from multiprocessing.process import BaseProcess
from typing import NoReturn, TypeVar, cast

from .diagnostics import CapturedDiagnostic, DiagnosticCarrier, capture_exception_diagnostic
from .errors import IntegrityViolation, InvalidRequest, ResourceNotFound

T = TypeVar("T")
# Process.start() polls the global child registry.  A concurrent close must not
# invalidate a handle already captured by that poll, particularly on Windows.
_process_lifecycle = threading.Lock()


class SandboxFailure(RuntimeError, DiagnosticCarrier):
    """A worker fault with safe coordinates rather than remote exception text."""

    def __init__(self, diagnostic: CapturedDiagnostic | None) -> None:
        super().__init__("Sandboxed tool failed.")
        self.diagnostic = diagnostic or CapturedDiagnostic((), False, False)


class SandboxIntegrityViolation(IntegrityViolation, DiagnosticCarrier):
    """A worker invariant failure retaining its sanitized operator diagnostic."""

    def __init__(self, diagnostic: CapturedDiagnostic | None) -> None:
        super().__init__("Sandboxed tool integrity check failed.")
        self.diagnostic = diagnostic or CapturedDiagnostic((), False, False)


@dataclass(frozen=True)
class _RemoteFailure:
    """Only explicit caller failures carry public details across the sandbox."""

    kind: str
    type_name: str
    message: str
    request_type: type[InvalidRequest] | None = None
    code: str | None = None
    issues: tuple[dict[str, object], ...] = ()
    diagnostic: CapturedDiagnostic | None = None


def _remote_failure(error: Exception) -> _RemoteFailure:
    type_name = type(error).__name__
    diagnostic = capture_exception_diagnostic(error)
    if isinstance(error, InvalidRequest):
        return _RemoteFailure("request", type_name, error.public_message[:10_000],
                              type(error), error.code, error.issues)
    if isinstance(error, IntegrityViolation):
        return _RemoteFailure("integrity", type_name, "", diagnostic=diagnostic)
    if isinstance(error, ResourceNotFound):
        return _RemoteFailure("missing", type_name, "Requested resource was not found.")
    if isinstance(error, ValueError):
        return _RemoteFailure("parser", type_name, str(error)[:10_000])
    return _RemoteFailure("internal", type_name, "", diagnostic=diagnostic)


def _raise_remote_failure(failure: _RemoteFailure) -> NoReturn:
    if failure.kind == "request" and failure.request_type is not None and failure.code is not None:
        raise failure.request_type(failure.message, code=failure.code, issues=failure.issues)
    if failure.kind == "integrity":
        raise SandboxIntegrityViolation(failure.diagnostic)
    if failure.kind == "missing":
        raise ResourceNotFound(failure.message)
    message = f"{failure.type_name}: {failure.message}"
    if failure.kind == "parser":
        raise ValueError(message)
    raise SandboxFailure(failure.diagnostic)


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
        connection.send((False, _remote_failure(error)))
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
            raise RuntimeError(f"{label} worker exited without a result")
        try:
            result = parent.recv()
        except EOFError as exc:
            raise RuntimeError(f"{label} worker exited without a result") from exc
        if not isinstance(result, tuple) or not result:
            raise RuntimeError(f"{label} worker returned an invalid result")
        if result[0] is True and len(result) == 2:
            return cast(T, result[1])
        if result[0] is False and len(result) == 2 and isinstance(result[1], _RemoteFailure):
            _raise_remote_failure(result[1])
        raise RuntimeError(f"{label} worker returned an invalid result")
    finally:
        child.close()
        try:
            _stop_process(process)
        finally:
            parent.close()
