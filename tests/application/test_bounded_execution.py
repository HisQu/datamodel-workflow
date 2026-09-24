"""One isolated call owns network denial, errors and process lifetime."""

import socket
import time
import multiprocessing

import pytest

from src.datamodel_workflow import bounded_execution
from src.datamodel_workflow.bounded_execution import run_bounded


def _sum(left: int, right: int) -> int:
    return left + right


def _fail() -> None:
    raise ValueError("invalid input")


def _open_socket() -> None:
    socket.socket()


def _wait() -> None:
    time.sleep(10)


def test_bounded_call_returns_value_and_remote_error():
    assert run_bounded(_sum, (2, 3), seconds=5, label="arithmetic") == 5
    with pytest.raises(ValueError, match="ValueError: invalid input"):
        run_bounded(_fail, (), seconds=5, label="failure")


def test_bounded_call_denies_network_and_stops_on_timeout():
    with pytest.raises(ValueError, match="network access is disabled"):
        run_bounded(_open_socket, (), seconds=5, label="socket")
    start = time.monotonic()
    with pytest.raises(TimeoutError, match="sleep exceeded"):
        run_bounded(_wait, (), seconds=0.05, label="sleep")
    assert time.monotonic() - start < 5


def test_start_failure_closes_pipe_and_process_handles(monkeypatch):
    real_context = multiprocessing.get_context("spawn")

    class FailedProcess:
        pid = None
        closed = False

        def start(self):
            raise OSError("spawn failed")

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
    with pytest.raises(OSError, match="spawn failed"):
        run_bounded(_sum, (2, 3), seconds=5, label="arithmetic")
    assert context.parent.closed and context.child.closed and context.process.closed
