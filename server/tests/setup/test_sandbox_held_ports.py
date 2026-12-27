"""Held forwards avoid OS dynamic ports reserved by Windows on WSL hosts."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Self

import pytest

if TYPE_CHECKING:
    from pathlib import Path

session = importlib.import_module("sandbox_runner.session")
stack = importlib.import_module("sandbox_runner.stack")
run_folder = importlib.import_module("sandbox_runner.run_folder")


# Spec: fleet-owner guidance (5 Nov 2026): both held ports are distinct free picks in
# 20000-29999; occupied candidates are skipped and exhaustion fails before a job is submitted.
@pytest.mark.parametrize("availability", ["free", "occupied", "exhausted"])
def test_held_ports_are_free_and_below_the_dynamic_range(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    availability: str,
) -> None:
    dynamic = iter((64750, 54574))  # Observed excluded dynamic ports from the defect.
    attempts = 0

    class Probe:
        port: int = 0

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_args: object) -> None:
            pass

        def bind(self, address: tuple[str, int]) -> None:
            nonlocal attempts
            attempts += 1
            if availability == "exhausted" or (availability == "occupied" and attempts == 1):
                message = "port occupied"
                raise OSError(message)
            self.port = address[1] or next(dynamic)

        def getsockname(self) -> tuple[str, int]:
            return "127.0.0.1", self.port

    submitted = False

    def submit(_cli: str, spec: dict[str, object]) -> str:
        nonlocal submitted
        submitted = True
        steps = spec["steps"]
        assert isinstance(steps, list)
        command = steps[0]
        port = int(command[command.index("--port") + 1])
        control = int(command[command.index("--control-port") + 1])
        assert 20000 <= port <= 29999
        assert 20000 <= control <= 29999
        assert port != control
        raise session.Stopped

    monkeypatch.setattr(stack.socket, "socket", Probe)
    monkeypatch.setattr(session.fleet, "submit", submit)
    monkeypatch.setattr(session, "ended", lambda *_args: None)
    sources = session.job.Sources(tmp_path, "a" * 40, "a" * 40, None)
    request = run_folder.Session(
        run_folder.Run(tmp_path), "empty", sources, 15, "fixture", tmp_path
    )
    if availability == "exhausted":
        with pytest.raises(session.SandboxError):
            session.held("fleet", request, 0)
        assert not submitted
        assert attempts == 10000
    else:
        assert session.held("fleet", request, 0) == 0
        assert submitted
