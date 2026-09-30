"""One isolated call owns network denial, errors and process lifetime."""

import socket
import time
import multiprocessing
import importlib
import sys
import threading
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from datamodel_workflow import bounded_execution
from datamodel_workflow.bounded_execution import SandboxFailure, SandboxIntegrityViolation, run_bounded
from datamodel_workflow.errors import IntegrityViolation, InvalidRequest, ResourceNotFound
from datamodel_workflow.diagnostics import exception_diagnostic
from datamodel_workflow.extraction.release import UnsupportedProvenanceMapping
from datamodel_workflow.routes.error_contracts import server_failure


def _sum(left: int, right: int) -> int:
    return left + right


def _fail() -> None:
    raise ValueError("invalid input")


def _open_socket() -> None:
    socket.socket()


def _domain_failure(kind: str) -> None:
    if kind == "request":
        raise InvalidRequest("Select a matching source.", code="source.revision_mismatch",
                             issues=({"loc": ["source"], "type": "revision_mismatch"},))
    if kind == "mapping":
        raise UnsupportedProvenanceMapping("Prepare a current mapping.",
                                           code="extraction.provenance_mapping_unsupported")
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


def _released_value(entered, release, value):
    entered.set()
    assert release.wait(10)
    return value


def test_bounded_call_returns_value_and_remote_error():
    children = multiprocessing.active_children()
    assert run_bounded(_sum, (2, 3), seconds=5, label="arithmetic") == 5
    with pytest.raises(ValueError) as remote_failure:
        run_bounded(_fail, (), seconds=5, label="failure")
    assert str(remote_failure.value).partition(":")[0] == ValueError.__name__
    assert multiprocessing.active_children() == children


def test_bounded_call_denies_network_and_stops_on_timeout():
    socket_factory = socket.socket
    children = multiprocessing.active_children()
    with pytest.raises(SandboxFailure) as network_failure:
        run_bounded(_open_socket, (), seconds=5, label="socket")
    assert network_failure.value.diagnostic.exceptions[0]["type"] == "RuntimeError"
    assert run_bounded(_network_failure_type, (), seconds=5, label="network policy") == "RuntimeError"
    start = time.monotonic()
    with pytest.raises(TimeoutError):
        run_bounded(_wait, (), seconds=0.05, label="sleep")
    assert time.monotonic() - start < 5
    assert multiprocessing.active_children() == children
    assert socket.socket is socket_factory


@pytest.mark.parametrize("kind,error_type", [
    ("request", InvalidRequest), ("mapping", UnsupportedProvenanceMapping),
    ("integrity", SandboxIntegrityViolation), ("missing", ResourceNotFound), ("internal", SandboxFailure),
])
def test_bounded_failure_preserves_domain_contract_and_internal_faults(kind, error_type):
    children = multiprocessing.active_children()
    with pytest.raises(error_type) as failure:
        run_bounded(_domain_failure, (kind,), seconds=5, label="domain contract")
    assert type(failure.value) is error_type
    if kind == "request":
        assert failure.value.code == "source.revision_mismatch"
        assert failure.value.public_message == "Select a matching source."
        assert failure.value.issues == ({"loc": ["source"], "type": "revision_mismatch"},)
    elif kind == "mapping":
        assert failure.value.code == "extraction.provenance_mapping_unsupported"
    elif kind in {"internal", "integrity"}:
        diagnostic = json.loads(exception_diagnostic(failure.value))
        expected_type = "RuntimeError" if kind == "internal" else "IntegrityViolation"
        assert diagnostic["exceptions"][1]["type"] == expected_type
        assert diagnostic["exceptions"][1]["frames"][-1]["function"] == "_domain_failure"
        assert "unexpected checker fault" not in str(failure.value) + json.dumps(diagnostic)
        assert "frozen source identity changed" not in str(failure.value) + json.dumps(diagnostic)
    assert multiprocessing.active_children() == children


def test_worker_fault_http_log_retains_original_frames_without_private_values(caplog):
    with pytest.raises(SandboxFailure) as failure:
        run_bounded(_chained_worker_fault, (), seconds=5, label="checker")
    response = server_failure(failure.value)
    assert response.status_code == 500
    assert response.detail["code"] == "internal_error"
    assert response.detail["error_id"] in caplog.text
    diagnostic = json.loads(caplog.records[-1].args[-1])
    assert [(item["type"], item["relation"]) for item in diagnostic["exceptions"]] == [
        ("SandboxFailure", "error"), ("RuntimeError", "worker"), ("ValueError", "cause"),
    ]
    frame = diagnostic["exceptions"][1]["frames"][-1]
    assert frame == {"file": str(Path(__file__)), "line": _chained_worker_fault.__code__.co_firstlineno + 4,
                     "function": "_chained_worker_fault"}
    rendered = caplog.text + str(response.detail) + str(failure.value)
    assert "private source text" not in rendered and "private checker values" not in rendered


def test_start_failure_closes_pipe_and_process_handles(monkeypatch):
    real_context = multiprocessing.get_context("spawn")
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
        parent = None
        child = None

        def Pipe(self, *, duplex):
            self.parent, self.child = real_context.Pipe(duplex=duplex)
            return self.parent, self.child

        def Process(self, **_kwargs):
            return self.process

    context = FailedContext()
    monkeypatch.setattr(bounded_execution.multiprocessing, "get_context", lambda _method: context)
    with pytest.raises(OSError) as rejected:
        run_bounded(_sum, (2, 3), seconds=5, label="arithmetic")
    assert rejected.value is failure
    assert context.parent.closed and context.child.closed and context.process.closed


def test_concurrent_calls_start_work_before_either_finishes():
    context = multiprocessing.get_context("spawn")
    entered = [context.Event(), context.Event()]
    release = context.Event()
    children = multiprocessing.active_children()
    with ThreadPoolExecutor(max_workers=2) as executor:
        calls = [executor.submit(run_bounded, _released_value, (signal, release, value),
                                 seconds=5, label="concurrent work")
                 for value, signal in enumerate(entered)]
        try:
            assert all(signal.wait(5) for signal in entered)
            assert all(not call.done() for call in calls)
        finally:
            release.set()
        assert [call.result() for call in calls] == [0, 1]
    assert multiprocessing.active_children() == children


@pytest.mark.skipif(sys.platform != "win32", reason="Windows process handle lifecycle")
def test_start_poll_cannot_outlive_another_calls_process_handle(monkeypatch):
    windows_spawn = importlib.import_module("multiprocessing.popen_spawn_win32")
    context = multiprocessing.get_context("spawn")
    entered = context.Event()
    release_child = context.Event()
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
        if (threading.current_thread().name.endswith("_1") and not polling.is_set() and captured
                and handle == captured[0].sentinel and milliseconds == 0):
            # Popen.wait has already checked returncode.  Hold its real OS wait
            # while the first call receives its result and releases resources.
            polling.set()
            assert resume_poll.wait(5)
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
        first = executor.submit(run_bounded, _released_value, (entered, release_child, 5),
                                seconds=5, label="first work")
        try:
            assert entered.wait(5)
            second = executor.submit(run_bounded, _sum, (3, 4), seconds=5, label="second work")
            assert polling.wait(5)
            release_child.set()
            assert stopping.wait(5)
            # Without lifecycle exclusion, close finishes here and the resumed
            # real Windows wait raises WinError 6.  No exception is synthesized.
            stopped.wait(0.5)
        finally:
            release_child.set()
            resume_poll.set()
        assert first.result() == 5
        assert second.result() == 7
    assert multiprocessing.active_children() == children
