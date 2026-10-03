"""One isolated call owns network denial, errors and process lifetime."""

import socket
import time
import multiprocessing
import importlib
import sys
import threading
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from datamodel_workflow.runtime import bounded_execution
from datamodel_workflow.runtime.bounded_execution import (
    SandboxFailure,
    SandboxIntegrityViolation,
    run_bounded,
    close_sandbox,
    configure_sandbox,
)
from datamodel_workflow.runtime.settings.sandbox import SandboxPolicy
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.core.diagnostics import exception_diagnostic
from datamodel_workflow.extraction.release import UnsupportedProvenanceMapping


def _sum(left: int, right: int) -> int:
    return left + right


def _fail() -> None:
    raise ValueError("invalid input")


def _open_socket() -> None:
    socket.socket()


def _domain_failure(kind: str) -> None:
    if kind == "request":
        raise InvalidRequest(
            "Select a matching source.",
            code="source.revision_mismatch",
            issues=({"loc": ["source"], "type": "revision_mismatch"},),
        )
    if kind == "mapping":
        raise UnsupportedProvenanceMapping(
            "Prepare a current mapping.",
            code="extraction.provenance_mapping_unsupported",
        )
    if kind == "integrity":
        raise IntegrityViolation("frozen source identity changed")
    if kind == "missing":
        raise ResourceNotFound("source absent")
    raise RuntimeError("unexpected checker fault")


def _network_failure_type() -> str:
    try:
        socket.socket()
    except RuntimeError as error:
        return type(error).__name__
    return "socket_allowed"


def _chained_worker_fault() -> None:
    try:
        raise ValueError("private source text")
    except ValueError as error:
        raise RuntimeError("private checker values") from error


def _wait() -> None:
    time.sleep(10)


def _released_value(entered: str, release: str, value: int) -> int:
    Path(entered).touch()
    deadline = time.monotonic() + 10
    while not Path(release).exists():
        if time.monotonic() > deadline:
            raise RuntimeError("test release did not arrive")
        time.sleep(0.001)
    return value


def _pid() -> int:
    return os.getpid()


def _cpu_forever() -> None:
    while True:
        pass


def _exit_abruptly() -> None:
    os._exit(3)


def _large_reply() -> bytes:
    return b"z" * 8_000_000


def _network_before_function() -> tuple[bool, ...]:
    import ssl

    denied = []
    for factory in (socket.socket, socket.SocketType, ssl.SSLSocket):
        try:
            factory()
        except RuntimeError:
            denied.append(True)
        else:
            denied.append(False)
    return tuple(denied)


class _NetworkOnUnpickle:
    def __reduce__(self):
        return (_network_failure_type, ())


def _identity(value):
    return value


def _lazy_import() -> None:
    import antigravity  # noqa: F401 - intentionally forbidden import with browser side effects


def _wait_for_file(path: Path, seconds: float = 5) -> None:
    deadline = time.monotonic() + seconds
    while not path.exists():
        assert time.monotonic() < deadline
        time.sleep(0.001)


def _assert_children_reaped(children):
    close_sandbox()
    assert multiprocessing.active_children() == children


@pytest.fixture(autouse=True)
def isolated_pool():
    close_sandbox()
    yield
    close_sandbox()


@pytest.fixture
def ready_contract_pool(isolated_pool):
    """Prepare imports separately from the bounded error-contract assertion."""
    children = multiprocessing.active_children()
    run_bounded(_pid, (), seconds=10, label="contract fixture startup")
    return children


def test_bounded_call_returns_value_and_remote_error(ready_contract_pool):
    children = ready_contract_pool
    assert run_bounded(_sum, (2, 3), seconds=5, label="arithmetic") == 5
    with pytest.raises(ValueError) as remote_failure:
        run_bounded(_fail, (), seconds=5, label="failure")
    assert str(remote_failure.value).partition(":")[0] == ValueError.__name__
    _assert_children_reaped(children)


def test_bounded_call_denies_network_and_stops_on_timeout(ready_contract_pool):
    socket_factory = socket.socket
    children = ready_contract_pool
    with pytest.raises(SandboxFailure) as network_failure:
        run_bounded(_open_socket, (), seconds=5, label="socket")
    assert network_failure.value.diagnostic.exceptions[0]["type"] == "RuntimeError"
    assert (
        run_bounded(_network_failure_type, (), seconds=5, label="network policy")
        == "RuntimeError"
    )
    start = time.monotonic()
    with pytest.raises(TimeoutError):
        run_bounded(_wait, (), seconds=0.05, label="sleep")
    assert time.monotonic() - start < 5
    _assert_children_reaped(children)
    assert socket.socket is socket_factory


@pytest.mark.parametrize(
    "kind,error_type",
    [
        ("request", InvalidRequest),
        ("mapping", UnsupportedProvenanceMapping),
        ("integrity", SandboxIntegrityViolation),
        ("missing", ResourceNotFound),
        ("internal", SandboxFailure),
    ],
)
def test_bounded_failure_preserves_domain_contract_and_internal_faults(
    kind, error_type, ready_contract_pool
):
    children = ready_contract_pool
    with pytest.raises(error_type) as failure:
        run_bounded(_domain_failure, (kind,), seconds=5, label="domain contract")
    assert type(failure.value) is error_type
    if kind == "request":
        assert failure.value.code == "source.revision_mismatch"
        assert failure.value.public_message == "Select a matching source."
        assert failure.value.issues == (
            {"loc": ["source"], "type": "revision_mismatch"},
        )
    elif kind == "mapping":
        assert failure.value.code == "extraction.provenance_mapping_unsupported"
    elif kind in {"internal", "integrity"}:
        diagnostic = json.loads(exception_diagnostic(failure.value))
        expected_type = "RuntimeError" if kind == "internal" else "IntegrityViolation"
        assert diagnostic["exceptions"][1]["type"] == expected_type
        assert (
            diagnostic["exceptions"][1]["frames"][-1]["function"] == "_domain_failure"
        )
        assert "unexpected checker fault" not in str(failure.value) + json.dumps(
            diagnostic
        )
        assert "frozen source identity changed" not in str(failure.value) + json.dumps(
            diagnostic
        )
    _assert_children_reaped(children)


def test_worker_fault_http_log_retains_original_frames_without_private_values(
    caplog, ready_contract_pool
):
    from datamodel_workflow.http_transport.errors import server_failure

    with pytest.raises(SandboxFailure) as failure:
        run_bounded(_chained_worker_fault, (), seconds=5, label="checker")
    response = server_failure(failure.value)
    assert response.status_code == 500
    assert response.detail["code"] == "internal_error"
    assert response.detail["error_id"] in caplog.text
    diagnostic = json.loads(caplog.records[-1].args[-1])
    assert [(item["type"], item["relation"]) for item in diagnostic["exceptions"]] == [
        ("SandboxFailure", "error"),
        ("RuntimeError", "worker"),
        ("ValueError", "cause"),
    ]
    frame = diagnostic["exceptions"][1]["frames"][-1]
    assert frame == {
        "file": str(Path(__file__)),
        "line": _chained_worker_fault.__code__.co_firstlineno + 4,
        "function": "_chained_worker_fault",
    }
    rendered = caplog.text + str(response.detail) + str(failure.value)
    assert (
        "private source text" not in rendered
        and "private checker values" not in rendered
    )


def test_start_failure_closes_process_handle_and_removes_mailbox(monkeypatch):
    directories = []
    original_directory = bounded_execution.tempfile.TemporaryDirectory

    def directory(**kwargs):
        created = original_directory(**kwargs)
        directories.append(Path(created.name))
        return created

    monkeypatch.setattr(bounded_execution.tempfile, "TemporaryDirectory", directory)
    failure = OSError("spawn failed")

    class FailedProcess:
        pid = None
        closed = False

        def start(self):
            raise failure

        def close(self):
            self.closed = True

    class FailedContext:
        process = FailedProcess()

        def Process(self, **_kwargs):
            return self.process

    context = FailedContext()
    monkeypatch.setattr(
        bounded_execution.multiprocessing, "get_context", lambda _method: context
    )
    with pytest.raises(OSError) as rejected:
        run_bounded(_sum, (2, 3), seconds=5, label="arithmetic")
    assert rejected.value is failure
    assert context.process.closed
    assert directories and all(not path.exists() for path in directories)


def test_concurrent_calls_start_work_before_either_finishes(tmp_path):
    entered = [tmp_path / "entered0", tmp_path / "entered1"]
    release = tmp_path / "release"
    children = multiprocessing.active_children()
    with ThreadPoolExecutor(max_workers=2) as executor:
        calls = [
            executor.submit(
                run_bounded,
                _released_value,
                (str(signal), str(release), value),
                seconds=10,
                label="concurrent work",
            )
            for value, signal in enumerate(entered)
        ]
        try:
            for signal in entered:
                _wait_for_file(signal, 10)
            assert all(not call.done() for call in calls)
        finally:
            release.touch()
        assert [call.result() for call in calls] == [0, 1]
    _assert_children_reaped(children)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows process handle lifecycle")
def test_start_poll_cannot_outlive_another_calls_process_handle(monkeypatch, tmp_path):
    configure_sandbox(SandboxPolicy(max_tasks_per_worker=1))
    windows_spawn = importlib.import_module("multiprocessing.popen_spawn_win32")
    entered = tmp_path / "entered"
    release_child = tmp_path / "release"
    polling = threading.Event()
    resume_poll = threading.Event()
    stopping = threading.Event()
    stopped = threading.Event()
    children = multiprocessing.active_children()
    captured = []
    original_start = multiprocessing.process.BaseProcess.start
    original_wait = windows_spawn._winapi.WaitForSingleObject
    original_stop = bounded_execution._stop_process

    def start(process):
        if not captured:
            captured.append(process)
        original_start(process)

    def os_wait(handle, milliseconds):
        if (
            threading.current_thread().name.endswith("_1")
            and not polling.is_set()
            and captured
            and handle == captured[0].sentinel
            and milliseconds == 0
        ):
            polling.set()
            assert resume_poll.wait(10)
        return original_wait(handle, milliseconds)

    def stop(process):
        if captured and process is captured[0]:
            stopping.set()
            try:
                original_stop(process)
            finally:
                stopped.set()
        else:
            original_stop(process)

    monkeypatch.setattr(multiprocessing.process.BaseProcess, "start", start)
    monkeypatch.setattr(windows_spawn._winapi, "WaitForSingleObject", os_wait)
    monkeypatch.setattr(bounded_execution, "_stop_process", stop)
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(
            run_bounded,
            _released_value,
            (str(entered), str(release_child), 5),
            seconds=15,
            label="first work",
        )
        try:
            _wait_for_file(entered, 10)
            second = executor.submit(
                run_bounded, _sum, (3, 4), seconds=15, label="second work"
            )
            assert polling.wait(10)
            release_child.touch()
            assert stopping.wait(5)
            assert not stopped.wait(0.1)
        finally:
            release_child.touch()
            resume_poll.set()
        assert first.result() == 5
        assert second.result() == 7
    _assert_children_reaped(children)


def test_workers_are_reused_and_recycled():
    configure_sandbox(SandboxPolicy(workers=1, max_tasks_per_worker=2))
    first = run_bounded(_pid, (), seconds=10, label="first")
    assert run_bounded(_pid, (), seconds=5, label="second") == first
    assert run_bounded(_pid, (), seconds=10, label="recycled") != first


def test_warm_timeout_kills_worker_and_next_call_replaces_it():
    first = run_bounded(_pid, (), seconds=10, label="warm")
    with pytest.raises(TimeoutError):
        run_bounded(_wait, (), seconds=0.05, label="timeout")
    assert all(process.pid != first for process in multiprocessing.active_children())
    assert run_bounded(_pid, (), seconds=10, label="replacement") != first


def test_waiting_call_has_bounded_deadline(tmp_path):
    configure_sandbox(SandboxPolicy(workers=1))
    entered, release = tmp_path / "entered", tmp_path / "release"
    with ThreadPoolExecutor(max_workers=1) as executor:
        active = executor.submit(
            run_bounded,
            _released_value,
            (str(entered), str(release), 7),
            seconds=10,
            label="active",
        )
        try:
            _wait_for_file(entered, 10)
            started = time.monotonic()
            with pytest.raises(TimeoutError):
                run_bounded(_sum, (1, 2), seconds=0.05, label="saturated")
            assert time.monotonic() - started < 1
        finally:
            release.touch()
        assert active.result() == 7


def test_lazy_import_fails_clearly_without_running_imported_code():
    with pytest.raises(SandboxFailure) as rejected:
        run_bounded(_lazy_import, (), seconds=10, label="lazy import")
    assert rejected.value.diagnostic.exceptions[0]["type"] == "SandboxImportError"


def test_transport_size_is_bounded_and_bad_lease_is_replaced():
    configure_sandbox(SandboxPolicy(workers=1, max_transport_bytes=1024))
    with pytest.raises(ValueError, match="transport size"):
        run_bounded(_sum, ("x" * 2000, "y"), seconds=10, label="oversized")
    assert run_bounded(_sum, (1, 2), seconds=10, label="replacement") == 3


def test_close_waits_for_active_lease_and_reaps_it(tmp_path):
    entered, release = tmp_path / "entered", tmp_path / "release"
    with ThreadPoolExecutor(max_workers=2) as executor:
        active = executor.submit(
            run_bounded,
            _released_value,
            (str(entered), str(release), 7),
            seconds=10,
            label="active",
        )
        _wait_for_file(entered, 10)
        closing = executor.submit(close_sandbox)
        try:
            assert not closing.done()
            deadline = time.monotonic() + 2
            while not bounded_execution._pool.closed:
                assert time.monotonic() < deadline
                time.sleep(0.001)
            with pytest.raises(TimeoutError):
                run_bounded(_sum, (1, 2), seconds=0.05, label="closing pool")
        finally:
            release.touch()
        assert active.result() == 7
        closing.result(timeout=5)
    assert not multiprocessing.active_children()


def test_network_is_disabled_before_request_unpickling():
    assert (
        run_bounded(
            _identity, (_NetworkOnUnpickle(),), seconds=10, label="request unpickle"
        )
        == "RuntimeError"
    )


def test_large_reply_completes_without_blocking_pipe_transport():
    reply = run_bounded(_large_reply, (), seconds=10, label="large reply")
    assert len(reply) == 8_000_000 and reply[:1] == b"z" and reply[-1:] == b"z"


def test_cpu_timeout_kills_worker_and_abrupt_exit_is_replaced():
    configure_sandbox(SandboxPolicy(workers=1))
    first = run_bounded(_pid, (), seconds=10, label="warm")
    with pytest.raises(TimeoutError):
        run_bounded(_cpu_forever, (), seconds=0.05, label="CPU")
    assert all(process.pid != first for process in multiprocessing.active_children())
    with pytest.raises(RuntimeError, match="exited without a result"):
        run_bounded(_exit_abruptly, (), seconds=10, label="exit")
    assert run_bounded(_sum, (1, 2), seconds=10, label="replacement") == 3


def test_preloaded_ssl_and_socket_alias_are_denied():
    assert run_bounded(
        _network_before_function, (), seconds=10, label="TLS denial"
    ) == (True, True, True)


def test_startup_failure_uses_worker_transport_policy(monkeypatch):
    class ExitedProcess:
        sentinel = object()

    with bounded_execution.tempfile.TemporaryDirectory() as directory:

        class Directory:
            name = directory

        process = ExitedProcess()

        class FailureNotification:
            def recv_bytes(self, _limit):
                return bounded_execution._STARTUP_FAILED

        connection = FailureNotification()
        worker = bounded_execution._Worker(process, Directory(), 1024, connection)
        bounded_execution._publish(
            worker.root / "startup_failure",
            bounded_execution._remote_failure(RuntimeError("private startup")),
            1024,
        )
        monkeypatch.setattr(
            bounded_execution, "wait", lambda *_args, **_kwargs: [connection]
        )
        observed = []
        original_load = bounded_execution._load

        def load(path, limit):
            observed.append(limit)
            return original_load(path, limit)

        monkeypatch.setattr(bounded_execution, "_load", load)
        with pytest.raises(SandboxFailure) as failure:
            bounded_execution._await_signal(worker, time.monotonic() + 1, 1, "startup")
        assert observed == [1024]
        assert "private startup" not in str(failure.value) + exception_diagnostic(
            failure.value
        )


def test_retained_previous_reply_cannot_complete_or_block_next_lease(monkeypatch):
    configure_sandbox(SandboxPolicy(workers=1))
    retained = []
    original_unlink = Path.unlink

    def retain_reply(path, *args, **kwargs):
        if path.name.startswith("response"):
            retained.append(path)
        else:
            original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", retain_reply)
    first = run_bounded(_pid, (), seconds=10, label="first")
    assert run_bounded(_sum, (4, 9), seconds=5, label="next") == 13
    assert run_bounded(_pid, (), seconds=5, label="same worker") == first
    assert len(set(retained)) == 3 and all(path.exists() for path in retained)


def _retain_native_delete_pending(path):
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.SetFileInformationByHandle.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    ]
    kernel.SetFileInformationByHandle.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.CreateFileW(str(path), 0x80010000, 7, None, 3, 0, None)
    assert handle != wintypes.HANDLE(-1).value
    delete = wintypes.BOOL(True)
    if not kernel.SetFileInformationByHandle(
        handle, 4, ctypes.byref(delete), ctypes.sizeof(delete)
    ):
        kernel.CloseHandle(handle)
        pytest.fail("could not establish native delete-pending fixture")
    return lambda: kernel.CloseHandle(handle)


@pytest.mark.skipif(
    sys.platform != "win32", reason="Windows retained delete-pending name"
)
def test_delete_pending_old_reply_does_not_block_new_worker_progress(monkeypatch):
    configure_sandbox(SandboxPolicy(workers=1))
    original_unlink = Path.unlink
    retained = []

    def delete_pending_reply(path, *args, **kwargs):
        if path.name.startswith("response") and not retained:
            retained.append((path, _retain_native_delete_pending(path)))
        else:
            original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", delete_pending_reply)
    try:
        first = run_bounded(_pid, (), seconds=10, label="first")
        previous, _close_handle = retained[0]
        assert previous.exists()
        with pytest.raises(PermissionError):
            previous.open("rb")
        assert run_bounded(_sum, (4, 9), seconds=5, label="next") == 13
        assert run_bounded(_pid, (), seconds=5, label="same worker") == first
    finally:
        if retained:
            assert retained[0][1]()
    assert not previous.exists()


def _observe_request_reads(path: str) -> None:
    original_load = bounded_execution._load

    def observed_load(payload, limit):
        if payload.name.startswith("request"):
            Path(path).touch()
        return original_load(payload, limit)

    bounded_execution._load = observed_load


def test_child_waits_for_publisher_return_before_reading_visible_request(
    monkeypatch, tmp_path
):
    configure_sandbox(SandboxPolicy(workers=1))
    observed = tmp_path / "request-read"
    run_bounded(_observe_request_reads, (str(observed),), seconds=10, label="observe")
    original_publish = bounded_execution._publish

    def delayed_publish(path, value, limit):
        if path.name.startswith("request"):
            path.write_bytes(b"visible but not published")
            release = (
                _retain_native_delete_pending(path) if sys.platform == "win32" else None
            )
            try:
                if release is not None:
                    with pytest.raises(PermissionError):
                        path.read_bytes()
                time.sleep(0.05)
                assert not observed.exists()
            finally:
                if release is not None:
                    assert release()
        original_publish(path, value, limit)

    monkeypatch.setattr(bounded_execution, "_publish", delayed_publish)
    assert run_bounded(_sum, (4, 9), seconds=5, label="publication") == 13
    assert observed.exists()


def _leased_reply(entered: str, release: str, value: int) -> tuple[int, int]:
    return os.getpid(), _released_value(entered, release, value)


def test_notifications_match_concurrent_leases_and_recycled_workers(tmp_path):
    """Correlate overlapping replies across worker reuse and recycling.

    Finite pairs keep cold worker startup out of a continually replenished
    queue; saturated lease deadlines are checked separately.
    """
    children = multiprocessing.active_children()
    configure_sandbox(SandboxPolicy(workers=2, max_tasks_per_worker=3))
    replies, generations = [], []
    with ThreadPoolExecutor(max_workers=2) as callers:
        for first in range(0, 12, 2):
            entered = [tmp_path / f"entered-{value}" for value in (first, first + 1)]
            release = tmp_path / f"release-{first}"
            calls = [
                callers.submit(
                    run_bounded,
                    _leased_reply,
                    (str(signal), str(release), value),
                    seconds=20,
                    label="concurrent",
                )
                for value, signal in zip((first, first + 1), entered, strict=True)
            ]
            try:
                for signal in entered:
                    _wait_for_file(signal, 20)
                assert all(not call.done() for call in calls)
            finally:
                release.touch()
            results = [call.result() for call in calls]
            generations.append({pid for pid, _value in results})
            replies.extend(value for _pid, value in results)
    assert replies == list(range(12))
    assert len(generations[0]) == len(generations[3]) == 2
    assert generations[0] == generations[1] == generations[2]
    assert generations[3] == generations[4] == generations[5]
    assert generations[0].isdisjoint(generations[3])
    _assert_children_reaped(children)


def _delay_visible_reply() -> None:
    original_publish = bounded_execution._publish

    def delayed_publish(path, value, limit):
        if path.name.startswith("response"):
            path.write_bytes(b"visible but not published")
            time.sleep(0.05)
        original_publish(path, value, limit)

    bounded_execution._publish = delayed_publish


def test_parent_waits_for_publisher_return_before_reading_visible_reply():
    configure_sandbox(SandboxPolicy(workers=1))
    run_bounded(_delay_visible_reply, (), seconds=10, label="delayed reply")
    assert run_bounded(_sum, (4, 9), seconds=5, label="published reply") == 13


def test_rdf_parser_failure_keeps_named_type_and_existing_remote_message():
    from datamodel_workflow.rdf.graphs import RdfInput, RdfParseError, parse_rdf

    with pytest.raises(RdfParseError) as rejected:
        run_bounded(
            parse_rdf,
            (RdfInput("source.ttl", b"invalid RDF", "unused"), 100),
            seconds=10,
            label="RDF",
        )
    assert str(rejected.value).startswith("ValueError: invalid RDF in source.ttl:")
