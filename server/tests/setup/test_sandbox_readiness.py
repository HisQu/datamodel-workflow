"""Held readiness allows the first library install, but never extends the hold."""

from __future__ import annotations

import importlib
import os
from contextlib import nullcontext
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path

session = importlib.import_module("sandbox_runner.session")
held = importlib.import_module("sandbox_runner.held")
stack = importlib.import_module("sandbox_runner.stack")
run_folder = importlib.import_module("sandbox_runner.run_folder")


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    clock = SimpleNamespace(seconds=0.0)
    fake_time = SimpleNamespace(
        monotonic=lambda: clock.seconds,
        sleep=lambda seconds: setattr(clock, "seconds", clock.seconds + seconds),
    )
    monkeypatch.setattr(session, "time", fake_time)
    monkeypatch.setattr(stack, "time", fake_time)
    return clock


# Spec: sandbox readiness brief (4 Nov 2026): a first install ready at ten minutes succeeds;
# a dead app fails at fifteen minutes, and a shorter forward or `down` still ends the wait.
@pytest.mark.parametrize("outcome", ["ready", "timeout", "forward", "down"])
def test_the_held_session_wait_is_long_enough_but_bounded(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    clock: SimpleNamespace,
    outcome: str,
) -> None:
    run = run_folder.Run(tmp_path)
    if outcome == "down":
        run.stop_file.touch()
    monkeypatch.setattr(
        session, "ready", lambda _origin: outcome == "ready" and clock.seconds >= 600
    )
    forward = SimpleNamespace(running=lambda: outcome != "forward" or clock.seconds < 60)
    if outcome == "ready":
        session.answered("http://sandbox.invalid", forward, run)
        assert clock.seconds == 600
    else:
        error = session.Stopped if outcome == "down" else session.SandboxError
        with pytest.raises(error):
            session.answered("http://sandbox.invalid", forward, run)
        if outcome == "timeout":
            assert 900 <= clock.seconds <= 902
        else:
            assert clock.seconds == (60 if outcome == "forward" else 0)


# Spec: the same readiness allowance must reach the held job's real app-start loop;
# ordinary app starts keep their four-minute bound. No subprocesses or sockets are started.
@pytest.mark.parametrize("holding", [True, False])
def test_the_remote_held_app_can_finish_its_first_install(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    clock: SimpleNamespace,
    *,
    holding: bool,
) -> None:
    folder = tmp_path / "held"
    folder.mkdir()
    monkeypatch.setenv("FLEET_OUT", str(tmp_path / "results"))
    monkeypatch.setenv("FLEET_JOB", "fictional-held")
    monkeypatch.setenv(held.CONTROL_KEY_VARIABLE, "fictional-key")
    monkeypatch.setattr(held, "ROOT", tmp_path / "checkout")
    monkeypatch.setattr(held, "seed_stack", lambda *_args, **_kwargs: {})
    limits: list[int] = []
    monkeypatch.setattr(held, "stop_at", limits.append)
    monkeypatch.setattr(held, "new_summary", lambda _commit: {})
    monkeypatch.setattr(held, "prepared_app", lambda *_args, **_kwargs: nullcontext(tmp_path))
    monkeypatch.setattr(held, "run_step", lambda _path, _summary, _minutes, body: body())
    monkeypatch.setattr(held, "control_requests", lambda *_args: nullcontext(None))
    monkeypatch.setattr(held, "held_until", lambda _ended: "down")
    monkeypatch.setattr(stack, "tool", lambda name: name)
    monkeypatch.setattr(stack, "free_port", lambda: 12345)
    monkeypatch.setattr(stack, "Service", lambda *_args: SimpleNamespace(running=lambda: True))
    monkeypatch.setattr(stack, "ready", lambda _origin: clock.seconds >= 600)
    monkeypatch.setattr(stack.Stack, "server_environment", lambda _self: {})
    monkeypatch.setattr(stack.Stack, "__enter__", lambda self: self)
    monkeypatch.setattr(stack.Stack, "__exit__", lambda *_args: None)
    if holding:
        job = held.HeldJob(
            recipe=held.seeds.recipe("staged:tests.e2e.acceptance_world"),
            app_commit="fictional",
            tool_commit="fictional",
            port=12345,
            control_port=12346,
            minutes=90,
        )
        assert held.run_held(job, 30) == "held"
        assert clock.seconds == 600
        # The hold's own minutes count from here, and what the step starts never sees the key.
        assert limits == [90]
        assert held.CONTROL_KEY_VARIABLE not in os.environ
    else:
        ordinary = stack.Stack(tmp_path, folder, tmp_path, "fictional", {})
        with pytest.raises(stack.SandboxError, match="within 240 s"):
            ordinary.start_app()
        assert 240 <= clock.seconds <= 242
