"""Every DMW fleet job names its owner as the gate's does: FLEET_OWNER, else the T3 thread that
submits it (`t3:<T3CODE_THREAD_ID>`). The fleet refuses a job that names none, so a sandbox walk
started from a T3 thread without FLEET_OWNER was refused (tooling follow-ups, 2 Nov 2026). The
gate's own case: test_gate_fleet.py."""

from __future__ import annotations

import argparse
import importlib
import os
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from tests.setup.gate_support import FICTIONAL_COMMIT

if TYPE_CHECKING:
    from types import ModuleType

# The gate's table (test_gate_fleet.py): FLEET_OWNER first, then the T3 thread; without either,
# the job keeps the fleet's own owner behaviour.
OWNERS = pytest.mark.parametrize(
    ("owner", "thread_id", "expected"),
    [
        ("manual-owner", "sample-thread", "manual-owner"),
        (None, "sample-thread", "t3:sample-thread"),
        ("", "sample-thread", "t3:sample-thread"),
        (None, None, None),
    ],
)


def _environment(monkeypatch: pytest.MonkeyPatch, owner: str | None, thread_id: str | None) -> None:
    for name, value in (("FLEET_OWNER", owner), ("T3CODE_THREAD_ID", thread_id)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)


@pytest.fixture
def sandbox_job() -> ModuleType:
    return importlib.import_module("sandbox_runner.job")


# Spec: the orchestrator, 2 Nov 2026 (tooling follow-ups, item 4): `just sandbox walk` falls back
# to T3CODE_THREAD_ID for the fleet owner as the gate does, through the gate's one resolver.
@OWNERS
def test_a_sandbox_job_names_its_owner_as_a_gate_job_does(
    sandbox_job: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    owner: str | None,
    thread_id: str | None,
    expected: str | None,
) -> None:
    _environment(monkeypatch, owner, thread_id)
    walks_module = importlib.import_module("sandbox_runner.walks")
    sources = sandbox_job.Sources(Path("/checkout"), FICTIONAL_COMMIT, FICTIONAL_COMMIT, None)
    walk = walks_module.Walk(name="sample-walk", seed="empty", text="{}")

    specs = [
        sandbox_job.spec([walk], sources, None),
        sandbox_job.held_spec("empty", sources, 18080, 18081, key="fictional", minutes=30),
    ]

    for spec in specs:
        assert spec.get("owner") == expected


# Spec: plan P6 (5 Nov 2026): application and control forwards inherit the job's resolved
# fleet owner, preserving explicit overrides and absent identities without parent mutation.
@OWNERS
@pytest.mark.parametrize("log", ["forward.log", "control-forward.log"])
def test_held_forwards_resolve_the_child_owner_without_changing_the_parent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    owner: str | None,
    thread_id: str | None,
    expected: str | None,
    *,
    log: str,
) -> None:
    _environment(monkeypatch, owner, thread_id)
    parent = dict(os.environ)
    session = importlib.import_module("sandbox_runner.session")
    sources = session.job.Sources(tmp_path, FICTIONAL_COMMIT, FICTIONAL_COMMIT, None)
    folder = importlib.import_module("sandbox_runner.run_folder")
    request = folder.Session(folder.Run(tmp_path), "empty", sources, 15, "fixture", tmp_path)
    service = Mock()
    monkeypatch.setattr(session, "Service", service)

    session.forwarded("fleet", "dmw-sandbox-fixture", 20000, request, log)

    child = service.call_args.args[2]
    assert child.get("FLEET_OWNER") == expected
    assert service.call_args.args[3] == request.run.logs / log
    assert child is not os.environ
    unchanged = dict(os.environ) == parent
    assert unchanged


# Spec: the fleet owner, 3 Nov 2026 00:45: a job that decides a deploy ranks in the deploy-check
# class, the one class kind dmw.sandbox's ceiling of 550 doesn't bind. A held stack that decides
# one (the review loops' `just sandbox up --decides`) ranks as a walk that decides one does, and
# without it stays an ordinary sandbox job.
def test_a_held_stack_that_decides_a_deploy_ranks_as_a_deciding_walk_does(
    sandbox_job: ModuleType,
) -> None:
    walks_module = importlib.import_module("sandbox_runner.walks")
    sources = sandbox_job.Sources(Path("/checkout"), FICTIONAL_COMMIT, FICTIONAL_COMMIT, None)
    walk = walks_module.Walk(name="sample-walk", seed="empty", text="{}")
    decides = "deploy batch 72 (a review loop)"
    rank = ("kind", "priority_class", "priority_reason")

    held = sandbox_job.held_spec(
        "empty", sources, 18080, 18081, key="fictional", minutes=30, decides=decides
    )
    walked = sandbox_job.spec([walk], sources, decides)
    ordinary = sandbox_job.held_spec("empty", sources, 18080, 18081, key="fictional", minutes=30)

    assert [held.get(key) for key in rank] == [walked.get(key) for key in rank]
    assert held["priority_class"] == "deploy-check"
    assert held["priority_reason"] == decides
    assert (ordinary["kind"], ordinary.get("priority_class")) == ("dmw.sandbox", None)


# Spec: the fleet owner, 27 Dec 2026: a shared host takes a job only with its containers declared,
# and removes them when a step ends. So a held stack is one step that declares its databases, as a
# walk job does, and names no host. Its step's two limits are the 120 minutes the fleet lets one
# run without a pause.
@pytest.mark.parametrize("decides", [None, "deploy batch 72 (a review loop)"])
def test_a_held_stack_is_one_step_that_declares_its_containers_and_names_no_host(
    sandbox_job: ModuleType, decides: str | None
) -> None:
    walks_module = importlib.import_module("sandbox_runner.walks")
    sources = sandbox_job.Sources(Path("/checkout"), FICTIONAL_COMMIT, FICTIONAL_COMMIT, None)
    walk = walks_module.Walk(name="sample-walk", seed="empty", text="{}")

    held = sandbox_job.held_spec(
        "empty", sources, 18080, 18081, key="fictional-key", minutes=90, decides=decides
    )
    walked = sandbox_job.spec([walk], sources, decides)

    assert "hosts" not in held["requires"]
    assert "pin_reason" not in held
    assert held["containers"] == [
        {"name": "mongod", "memory_gb": 1.0, "cpus": 1.0},
        {"name": "mongot", "memory_gb": 1.0, "cpus": 1.0},
    ]
    shape = ("spec", "containers", "requires")
    assert [held[each] for each in shape] == [walked[each] for each in shape]
    (step,) = held["steps"]
    limits = [int(step[step.index(name) + 1]) for name in ("--deadline", "--minutes")]
    assert limits == [30, 90]
    # Another account of the host can read a job's id and arguments, never its environment.
    assert "fictional-key" not in f"{held['id']} {step}"
    assert "fictional-key" in held["env"].values()


# Spec: the same item: the deploy rehearsal shares that resolver too; its hold is its owner's to
# end, so it refuses to submit without one.
@OWNERS
def test_a_rehearsal_names_its_owner_as_a_gate_job_does_and_needs_one(
    monkeypatch: pytest.MonkeyPatch, owner: str | None, thread_id: str | None, expected: str | None
) -> None:
    _environment(monkeypatch, owner, thread_id)
    rehearse = importlib.import_module("deploy_rehearse")
    submitted: list[dict[str, object]] = []
    monkeypatch.setattr(rehearse.fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(rehearse, "_resolved", lambda _revision: FICTIONAL_COMMIT)

    def submit(_cli: str, spec: dict[str, object]) -> str:
        submitted.append(spec)
        return "dmw-rehearse-sample"

    monkeypatch.setattr(rehearse.fleet, "submit", submit)
    arguments = argparse.Namespace(
        commit="HEAD",
        from_commit=None,
        stage=None,
        name=None,
        hours=0.0,
        http_port=18080,
        https_port=18443,
        decides=None,
        clean_clone=False,
    )

    code = rehearse.submit(arguments)

    if expected is None:
        assert (code, submitted) == (1, [])
    else:
        assert code == 0
        assert [spec["owner"] for spec in submitted] == [expected]
