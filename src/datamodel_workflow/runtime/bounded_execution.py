"""One interruptible, network-disabled subprocess boundary for offline tools."""

from __future__ import annotations

import atexit
import math
import multiprocessing
import pickle
import tempfile
import time
import socket
import ssl
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from multiprocessing.connection import _ConnectionBase, wait
from multiprocessing.process import BaseProcess
from pathlib import Path
from typing import BinaryIO, NoReturn, cast

from ..rdf.graphs import RdfParseError
from datamodel_workflow.runtime.settings.sandbox import SandboxPolicy
from .sandbox_imports import forbid_lazy_imports, preload_offline_tools

from ..core.diagnostics import (
    CapturedDiagnostic,
    DiagnosticCarrier,
    capture_exception_diagnostic,
)
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)

# Process.start() polls the global child registry.  A concurrent close must not
# invalidate a handle already captured by that poll, particularly on Windows.
_process_lifecycle = threading.Lock()

_PUBLICATION_COMPLETED = b"\x01"
_STARTUP_FAILED = b"\x00"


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
        return _RemoteFailure(
            "request",
            type_name,
            error.public_message[:10_000],
            type(error),
            error.code,
            error.issues,
        )
    if isinstance(error, IntegrityViolation):
        return _RemoteFailure("integrity", type_name, "", diagnostic=diagnostic)
    if isinstance(error, ResourceNotFound):
        return _RemoteFailure("missing", type_name, "Requested resource was not found.")
    if isinstance(error, RdfParseError):
        return _RemoteFailure("rdf_parser", "ValueError", str(error)[:10_000])
    if isinstance(error, ValueError):
        return _RemoteFailure("parser", type_name, str(error)[:10_000])
    return _RemoteFailure("internal", type_name, "", diagnostic=diagnostic)


def _raise_remote_failure(failure: _RemoteFailure) -> NoReturn:
    if (
        failure.kind == "request"
        and failure.request_type is not None
        and failure.code is not None
    ):
        raise failure.request_type(
            failure.message, code=failure.code, issues=failure.issues
        )
    if failure.kind == "integrity":
        raise SandboxIntegrityViolation(failure.diagnostic)
    if failure.kind == "missing":
        raise ResourceNotFound(failure.message)
    message = f"{failure.type_name}: {failure.message}"
    if failure.kind == "rdf_parser":
        raise RdfParseError(message)
    if failure.kind == "parser":
        raise ValueError(message)
    raise SandboxFailure(failure.diagnostic)


def _reject_network(*_args: object, **_kwargs: object) -> None:
    raise RuntimeError("network access is disabled for validation")


def _disable_network() -> None:
    """Deny the supported tools' socket entry points before task deserialization.

    ssl is preloaded with its original base class, then its socket constructor
    and wrapping entry point are denied too. This is an offline-tool boundary,
    not an OS sandbox capable of containing arbitrary malicious Python code.
    """
    for name in (
        "socket",
        "SocketType",
        "create_connection",
        "create_server",
        "socketpair",
        "fromfd",
        "fromshare",
        "getaddrinfo",
        "gethostbyname",
        "gethostbyname_ex",
        "gethostbyaddr",
    ):
        if hasattr(socket, name):
            setattr(socket, name, _reject_network)
    setattr(ssl, "SSLSocket", _reject_network)  # noqa: B010
    setattr(ssl.SSLContext, "wrap_socket", _reject_network)  # noqa: B010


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


class _LimitedWriter:
    """Enforce the envelope limit while pickle writes, before memory can balloon."""

    def __init__(self, stream: BinaryIO, limit: int) -> None:
        self.stream = stream
        self.remaining = limit

    def write(self, data: bytes) -> int:
        if len(data) > self.remaining:
            raise ValueError("Sandbox transport size limit exceeded")
        self.remaining -= len(data)
        return self.stream.write(data)


def _publish(path: Path, value: object, limit: int) -> None:
    temporary = path.with_suffix(".pending")
    try:
        with temporary.open("wb") as stream:
            pickle.dump(
                value, _LimitedWriter(stream, limit), protocol=pickle.HIGHEST_PROTOCOL
            )
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _load(path: Path, limit: int) -> object:
    if path.stat().st_size > limit:
        raise ValueError("Sandbox transport size limit exceeded")
    with path.open("rb") as stream:
        return pickle.load(stream)


def _execute_request(request: Path, limit: int) -> tuple[bool, object]:
    """Keep task arguments out of the persistent worker loop's locals."""
    try:
        function, args, kwargs = cast(
            tuple[Callable[..., object], tuple[object, ...], Mapping[str, object]],
            _load(request, limit),
        )
        return True, function(*args, **kwargs)
    except Exception as error:
        return False, _remote_failure(error)
    finally:
        request.unlink(missing_ok=True)


def _worker(
    directory: str, limit: int, extra_module: str | None, connection: _ConnectionBase
) -> None:
    root = Path(directory)
    try:
        preload_offline_tools(extra_module)
        _disable_network()
        forbid_lazy_imports()
    except Exception as error:
        _publish(root / "startup_failure", _remote_failure(error), limit)
        connection.send_bytes(_STARTUP_FAILED)
        return
    connection.send_bytes(_PUBLICATION_COMPLETED)
    task = 0
    while connection.recv_bytes(1) == _PUBLICATION_COMPLETED:
        request, response = root / f"request-{task}", root / f"response-{task}"
        result = _execute_request(request, limit)
        try:
            _publish(response, result, limit)
        except Exception as error:
            _publish(response, (False, _remote_failure(error)), limit)
        connection.send_bytes(_PUBLICATION_COMPLETED)
        del result
        # Each exclusive lease publishes one new indexed request. Old reply or
        # deletion-pending names cannot acknowledge or replay later work.
        task += 1


@dataclass
class _Worker:
    process: BaseProcess
    directory: tempfile.TemporaryDirectory[str]
    transport_limit: int
    connection: _ConnectionBase
    tasks: int = 0

    @property
    def root(self) -> Path:
        return Path(self.directory.name)

    def stop(self) -> None:
        try:
            _stop_process(self.process)
        finally:
            self.connection.close()
            self.directory.cleanup()


def _await_signal(worker: _Worker, deadline: float, seconds: float, label: str) -> None:
    """A tiny notification is published only after all payload file handles close."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError(f"{label} exceeded {seconds:g} seconds")
    available = wait([worker.connection, worker.process.sentinel], timeout=remaining)
    if not available or time.monotonic() >= deadline:
        raise TimeoutError(f"{label} exceeded {seconds:g} seconds")
    if worker.connection not in available:
        raise RuntimeError(f"{label} worker exited without a result")
    try:
        signal = worker.connection.recv_bytes(1)
    except EOFError as error:
        raise RuntimeError(f"{label} worker exited without a result") from error
    if signal == _STARTUP_FAILED:
        detail = _load(worker.root / "startup_failure", worker.transport_limit)
        if isinstance(detail, _RemoteFailure):
            _raise_remote_failure(detail)
    if signal != _PUBLICATION_COMPLETED:
        raise RuntimeError(f"{label} worker returned an invalid notification")


class _SandboxPool:
    """No submitted-task queue: callers wait for exclusive, fixed-capacity leases."""

    def __init__(self, policy: SandboxPolicy) -> None:
        self.policy = policy
        self.condition = threading.Condition()
        self.idle: list[_Worker] = []
        self.leased = 0
        self.closed = False

    def acquire(
        self,
        deadline: float,
        seconds: float,
        label: str,
        function: Callable[..., object],
    ) -> _Worker:
        with self.condition:
            while (
                not self.closed and not self.idle and self.leased >= self.policy.workers
            ):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"{label} exceeded {seconds:g} seconds")
                self.condition.wait(remaining)
            if self.closed:
                raise RuntimeError("Sandbox pool is closed")
            self.leased += 1
            if self.idle:
                return self.idle.pop()
        directory = tempfile.TemporaryDirectory(prefix="dmw-sandbox-")
        process: BaseProcess | None = None
        connections: tuple[_ConnectionBase, _ConnectionBase] | None = None
        try:
            connections = multiprocessing.Pipe(duplex=True)
            # Test callables are trusted test code, imported before task data.
            # Production tools use only the explicit offline closure above.
            module = function.__module__
            extra = module if module.startswith(("test_", "tests.")) else None
            process = multiprocessing.get_context("spawn").Process(
                target=_worker,
                args=(
                    directory.name,
                    self.policy.max_transport_bytes,
                    extra,
                    connections[1],
                ),
                daemon=True,
            )
            with _process_lifecycle:
                process.start()
            connections[1].close()
            worker = _Worker(
                process, directory, self.policy.max_transport_bytes, connections[0]
            )
            _await_signal(worker, deadline, seconds, label)
            return worker
        except BaseException:
            try:
                _stop_process(process)
            finally:
                if connections is not None:
                    for connection in connections:
                        connection.close()
                directory.cleanup()
                with self.condition:
                    self.leased -= 1
                    self.condition.notify_all()
            raise

    def release(self, worker: _Worker, healthy: bool) -> None:
        with self.condition:
            reuse = (
                healthy
                and not self.closed
                and worker.tasks < self.policy.max_tasks_per_worker
            )
        try:
            if not reuse:
                worker.stop()
        finally:
            with self.condition:
                self.leased -= 1
                if reuse and not self.closed:
                    self.idle.append(worker)
                elif reuse:
                    # close() changed state while this lease was returning;
                    # keep ownership until its process is reaped.
                    worker.stop()
                self.condition.notify_all()

    def close(self) -> None:
        with self.condition:
            self.closed = True
            self.condition.notify_all()
            while self.leased:
                self.condition.wait()
            idle, self.idle = self.idle, []
        for worker in idle:
            worker.stop()


_pool_lock = threading.Lock()
_pool: _SandboxPool | None = None


def configure_sandbox(policy: SandboxPolicy) -> None:
    """Configure before accepting work; identical policy is an idempotent no-op."""
    global _pool
    with _pool_lock:
        if _pool is not None and not _pool.closed and _pool.policy == policy:
            return
        if _pool is not None:
            with _pool.condition:
                if _pool.leased:
                    raise RuntimeError("Cannot reconfigure an active sandbox pool")
            _pool.close()
        _pool = _SandboxPool(policy)


def close_sandbox() -> None:
    """Reject waiting calls, wait for active deadlines, and reap every worker."""
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None


def _get_pool(deadline: float, seconds: float, label: str) -> _SandboxPool:
    global _pool
    if not _pool_lock.acquire(timeout=max(0, deadline - time.monotonic())):
        raise TimeoutError(f"{label} exceeded {seconds:g} seconds")
    try:
        if _pool is None:
            _pool = _SandboxPool(SandboxPolicy())
        return _pool
    finally:
        _pool_lock.release()


def run_bounded[T](
    function: Callable[..., T],
    args: tuple[object, ...],
    *,
    seconds: float,
    label: str,
    kwargs: Mapping[str, object] | None = None,
) -> T:
    """Run trusted offline code with a wall deadline and killable hostile-data work.

    A bounded local mailbox avoids potentially blocking large pipe writes/reads.
    Parent serialization and local filesystem syscalls operate on trusted objects;
    Python cannot interrupt a stalled kernel filesystem syscall. Worker imports,
    unpickling, execution and serialization are all within the killable deadline.
    """
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Sandbox deadline must be finite and positive")
    deadline = time.monotonic() + seconds
    pool = _get_pool(deadline, seconds, label)
    worker = pool.acquire(deadline, seconds, label, function)
    healthy = False
    try:
        response = worker.root / f"response-{worker.tasks}"
        _publish(
            worker.root / f"request-{worker.tasks}",
            (function, args, kwargs or {}),
            pool.policy.max_transport_bytes,
        )
        # One outstanding lease sends one atomic byte, never a payload through
        # the pipe. The child cannot read the file before publication returns.
        worker.connection.send_bytes(_PUBLICATION_COMPLETED)
        _await_signal(worker, deadline, seconds, label)
        result = _load(response, pool.policy.max_transport_bytes)
        response.unlink()
        if time.monotonic() >= deadline:
            raise TimeoutError(f"{label} exceeded {seconds:g} seconds")
        if not isinstance(result, tuple) or len(result) != 2:
            raise RuntimeError(f"{label} worker returned an invalid result")
        if result[0] is True:
            healthy = True
            return cast(T, result[1])
        if result[0] is False and isinstance(result[1], _RemoteFailure):
            healthy = True
            _raise_remote_failure(result[1])
        raise RuntimeError(f"{label} worker returned an invalid result")
    finally:
        worker.tasks += 1
        pool.release(worker, healthy)


atexit.register(close_sandbox)
