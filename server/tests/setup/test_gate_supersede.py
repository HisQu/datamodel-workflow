"""A newer gate of a worktree supersedes only that worktree's older gates, and one gate of a
worktree submits at a time (the orchestrator's gate-reattach brief (b), 7 Nov 2026; Sol r1 and
r2). The fleet's stale mark selects; the job's own spec decides. Fictional jobs and repositories
only."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

import pytest

from tests.setup.fleet_support import (
    OLDER_COMMIT,
    OWNER,
    FakeFleet,
    gate_job,
    gate_ref,
    mine,
)
from tests.setup.gate_support import FICTIONAL_COMMIT
from tests.setup.worktree_support import git

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

SETS = importlib.import_module("gate_runner.fleet_set")
# The commit this gate's lanes check out, a carrier of FICTIONAL_COMMIT (gta_input.carrier).
SHIPPED = "c" * 40


# Spec: brief (b): gating a newer commit from a worktree makes that worktree's older pending gates
# stale, and they are cancelled, except the commits a builder recorded as proofs (owner.toml
# [[proofs]]). Only the fleet's stale mark selects; the job's own spec says whose it is (its
# checkout) and which commit it gates (its unit; its checkout may be a carrier of that commit,
# F150); nothing of another worktree, an untracked job, this gate's own set or a job whose unit
# can't be read is touched.
def test_a_newer_gate_cancels_only_its_worktrees_older_stale_gates(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fleet = owned
    supersede = importlib.import_module("gate_runner.supersede")
    checkout = tmp_path / "wt" / "pkg"
    checkout.mkdir(parents=True)
    proof, proof_child = "2" * 40, "3" * 40
    (tmp_path / "wt" / "pkg.owner.toml").write_text(
        f'owner = "x"\n[[proofs]]\ncommit = "{proof}"\nreason = "a red check"\n', encoding="utf-8"
    )
    ref, here = fleet.GATE_REF, checkout.as_posix()
    jobs = {
        "older": gate_job(OLDER_COMMIT, here, ref),
        "older-carried": gate_job("4" * 40, here, ref, gated=OLDER_COMMIT),
        "older-backslashes": gate_job(OLDER_COMMIT, here.replace("/", "\\"), ref),
        "proof": gate_job(proof, here, ref),
        "proof-carried": gate_job("5" * 40, here, ref, gated=proof),
        "merged-proof": gate_job(proof_child, here, ref),
        "merged-proof-carried": gate_job("6" * 40, here, ref, gated=proof_child),
        "this-gate": gate_job(SHIPPED, here, ref, gated=FICTIONAL_COMMIT),
        "other-worktree": gate_job(OLDER_COMMIT, "C:/wt/other", ref),
        "proof-ref": gate_job(OLDER_COMMIT, here, "refs/proofs/pkg/1111"),
        "untracked": gate_job(OLDER_COMMIT, here),
        "unit-unread": gate_job(OLDER_COMMIT, here, ref, unit=False),
        "not-stale": gate_job(OLDER_COMMIT, here, ref),
    }
    fake = FakeFleet([mine(name, stale=name != "not-stale") for name in jobs])
    fake.specs = jobs
    monkeypatch.setattr(fleet, "capture", fake)
    monkeypatch.setattr(supersede, "gate_ref_now", lambda _checkout: SHIPPED)
    parents = {proof_child: proof}
    monkeypatch.setattr(supersede, "first_parent", lambda _checkout, commit: parents.get(commit))

    cancelled = supersede.cancel_superseded("fleet", checkout, FICTIONAL_COMMIT, SHIPPED)

    superseded = ["older", "older-backslashes", "older-carried"]
    assert sorted(cancelled) == superseded
    assert sorted(call[2] for call in fake.verbs("cancel")) == superseded
    assert all(call[-2:] == ["--owner", OWNER] for call in fake.calls)


# Spec: I4, Sol r1 S2 (7 Nov 2026): the newest gate of a worktree is the one its gate ref names.
# A gate that submitted after a newer one moved the ref (its own jobs then make the newer ones look
# stale to the fleet: they "ask the same") cancels nothing; nor once the ref moves during its pass.
@pytest.mark.parametrize("moved", ["before", "during"])
def test_a_gate_the_ref_has_moved_past_cancels_nothing(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, moved: str
) -> None:
    fleet = owned
    supersede = importlib.import_module("gate_runner.supersede")
    checkout = tmp_path / "wt" / "pkg"
    checkout.mkdir(parents=True)
    newer = "4" * 40
    fake = FakeFleet([mine("newer-a"), mine("newer-b")])
    here = checkout.as_posix()
    fake.specs = {name: gate_job(newer, here, fleet.GATE_REF) for name in ("newer-a", "newer-b")}
    monkeypatch.setattr(fleet, "capture", fake)
    monkeypatch.setattr(supersede, "first_parent", lambda _checkout, _commit: None)
    reads = iter([OLDER_COMMIT] if moved == "before" else [OLDER_COMMIT, newer, newer])
    monkeypatch.setattr(supersede, "gate_ref_now", lambda _checkout: next(reads, newer))

    assert supersede.cancel_superseded("fleet", checkout, OLDER_COMMIT, OLDER_COMMIT) == []
    assert fake.verbs("cancel") == []


# Spec: Sol r2 on r1-S2 (7 Nov 2026): a gate moves its worktree's ref, submits and cancels what it
# supersedes while it alone submits in that worktree, so no other gate moves the ref between its
# reading and its cancel. Another gate waits; one that can't get its turn in time submits nothing
# and moves nothing.
def test_a_worktree_submits_one_gate_at_a_time(
    shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fleet = importlib.import_module("gate_runner.fleet")
    snapshot = importlib.import_module("gate_runner.snapshot")
    monkeypatch.setenv("FLEET_OWNER", OWNER)
    monkeypatch.setattr(SETS.gta_input, "carrier", lambda _checkout, revision: revision)
    fake = FakeFleet()
    monkeypatch.setattr(fleet, "capture", fake)
    monkeypatch.setattr(SETS, "SUBMIT_LOCK_SECONDS", 0.5)
    tip = git(shared, "rev-parse", "HEAD").strip()
    plan = importlib.import_module("gate_runner.plan")
    unit = plan.GateUnit(tip, "static", plan.LANES["static"].stages)
    bounds_ = fleet.Deadlines(run_minutes=40, start_minutes=600)

    held = snapshot.try_lock(SETS.submit_lock(shared))
    assert held is not None
    with held, pytest.raises(fleet.FleetError, match="another gate of this worktree"):
        SETS.run_set("fleet", [unit], shared, bounds_)

    assert fake.calls == []
    assert gate_ref(shared) == ""


# Spec: rule.remote-calls-have-deadlines' fail-closed reading: when the owner file's proofs can't be
# read, the gate cancels nothing rather than risk a recorded proof.
def test_unreadable_proofs_cancel_nothing(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fleet = owned
    supersede = importlib.import_module("gate_runner.supersede")
    checkout = tmp_path / "wt" / "pkg"
    checkout.mkdir(parents=True)
    (tmp_path / "wt" / "pkg.owner.toml").write_text("[[proofs]]\ncommit = 1\n", encoding="utf-8")
    fake = FakeFleet([mine("older")])
    fake.specs = {"older": gate_job(OLDER_COMMIT, checkout.as_posix(), fleet.GATE_REF)}
    monkeypatch.setattr(fleet, "capture", fake)

    assert supersede.cancel_superseded("fleet", checkout, FICTIONAL_COMMIT, FICTIONAL_COMMIT) == []
    assert fake.verbs("cancel") == []
