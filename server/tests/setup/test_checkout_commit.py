"""The one commit a fleet job checks out (scripts/gate_runner/checkout_commit.py): a carrier of the
commit the job runs from, bringing the other commits it reads (the fleet's F150, 8 Nov 2026: a job
takes one git input), for the gate, the sandbox and the deploy rehearsal alike. Fictional
repositories only; no fleet job."""

from __future__ import annotations

import argparse
import importlib
from typing import TYPE_CHECKING

import pytest

from tests.setup.fleet_support import fictional_gta
from tests.setup.worktree_support import commit, git

if TYPE_CHECKING:
    from pathlib import Path

CARRY = importlib.import_module("gate_runner.checkout_commit")


def made(repository: Path, name: str) -> str:
    """A new commit in `repository` changing `name`."""
    commit(repository, name, f"fictional {name}\n")
    return git(repository, "rev-parse", "HEAD").strip()


def parents(repository: Path, commit_id: str) -> list[str]:
    return git(repository, "rev-list", "--parents", "-n", "1", commit_id).split()[1:]


# Spec: F150: a job that reads more commits than the one it runs from checks out one commit with
# that commit's tree and the others as its later parents, each once, in the order given, and the
# same on every run (a rerun asks the same); with nothing else to carry it checks out the commit
# itself and nothing is made.
def test_a_carrier_has_the_base_tree_and_each_other_commit_once(shared: Path) -> None:
    app = made(shared, "app.txt")
    old = made(shared, "old.txt")
    tool = made(shared, "tool.txt")
    objects = git(shared, "count-objects", "-v")

    assert CARRY.carrier(shared, tool, [tool]) == tool
    assert CARRY.carrier(shared, tool, []) == tool
    assert git(shared, "count-objects", "-v") == objects

    carried = CARRY.carrier(shared, tool, [app, tool, old, app])

    assert parents(shared, carried) == [tool, app, old]
    tree = git(shared, "rev-parse", f"{tool}^{{tree}}")
    assert git(shared, "rev-parse", f"{carried}^{{tree}}") == tree
    assert CARRY.carrier(shared, tool, [app, old]) == carried


# Spec: the orchestrator's brief (9 Nov 2026): a commit of another repository (RG_data) enters
# the carrier through a fetch into the shared repository that adds objects only: no ref, no
# FETCH_HEAD; the job's tree is still its own.
def test_another_repositorys_commit_comes_in_as_objects_only(shared: Path, tmp_path: Path) -> None:
    (rg_commit,) = fictional_gta(tmp_path / "rg-data")
    tool = git(shared, "rev-parse", "HEAD").strip()
    refs = git(shared, "for-each-ref")

    CARRY.borrowed(shared, tmp_path / "rg-data", rg_commit)
    carried = CARRY.carrier(shared, tool, [rg_commit])

    assert parents(shared, carried) == [tool, rg_commit]
    assert git(shared, "show", f"{carried}^2:gta.txt") == "fictional GTA 0\n"
    assert git(shared, "for-each-ref") == refs
    assert not (shared / git(shared, "rev-parse", "--git-path", "FETCH_HEAD").strip()).exists()


# Spec: F150's identity, for every user: inside the job, the log names its checkout, the commit it
# runs from and the commits it carries; a checkout whose tree isn't that commit's, or that lacks a
# commit the job reads, is refused before the job starts.
def test_a_job_names_its_checkout_and_refuses_a_wrong_one(shared: Path) -> None:
    app = made(shared, "app.txt")
    tool = made(shared, "tool.txt")
    carried = CARRY.carrier(shared, tool, [app])
    git(shared, "checkout", "--quiet", "--detach", carried)

    line = CARRY.identity(shared, tool, [app])

    assert line == f"Checkout {carried[:9]}: the tree of {tool[:9]}, carrying {app[:9]}."
    with pytest.raises(CARRY.GateError, match=f"does not hold the tree of {app[:9]}"):
        CARRY.identity(shared, app)
    with pytest.raises(CARRY.GateError, match=f"carries no {'f' * 9}, which it reads"):
        CARRY.identity(shared, tool, ["f" * 40])
    git(shared, "checkout", "--quiet", "--detach", tool)
    assert CARRY.identity(shared, tool, [tool]) == f"Checkout {tool[:9]}: the commit it runs from."


# Spec: F150 for `just sandbox` (job.py, the orchestrator's brief of 9 Nov 2026): a walk at another
# commit than the tool's, on a seed with RG_data, is one job with one git input, the tool's commit
# carrying the app's and RG_data's; its step is told the tool's commit, which its checkout holds.
def test_a_sandbox_job_checks_out_the_tool_carrying_the_app_and_rg_data(
    shared: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    job = importlib.import_module("sandbox_runner.job")
    walks = importlib.import_module("sandbox_runner.walks")
    monkeypatch.setenv("FLEET_OWNER", "t3:fictional-builder")
    (rg_commit,) = fictional_gta(tmp_path / "rg-data")
    app = made(shared, "app.txt")
    tool = made(shared, "tool.txt")
    sources = job.Sources(shared, tool, app, (tmp_path / "rg-data", rg_commit))
    walk = walks.Walk(name="sample-walk", seed="rg-texts", text="{}")

    for spec in (
        job.spec([walk], sources, None),
        job.held_spec("rg-texts", sources, 18080, 18081, key="fictional", minutes=30),
    ):
        (checkout,) = spec["inputs"]
        assert checkout["source"]["git"] == shared.as_posix()
        assert parents(shared, checkout["source"]["rev"]) == [tool, app, rg_commit]
        for step in spec["steps"]:
            assert step[step.index("--tool-commit") + 1] == tool

    plain = job.Sources(shared, tool, tool, None)
    assert job.spec([walk], plain, None)["inputs"][0]["source"]["rev"] == tool


# Spec: F150 for `just deploy-rehearse` (the orchestrator's brief of 9 Nov 2026): a rehearsal of
# another commit than the tool's, from an old one, is one job with one git input, the tool's
# commit carrying both; its step is told the tool's commit.
def test_a_rehearsal_checks_out_the_tool_carrying_the_new_and_the_old_commit(
    shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rehearse = importlib.import_module("deploy_rehearse")
    old = made(shared, "old.txt")
    new = made(shared, "new.txt")
    tool = made(shared, "tool.txt")
    submitted: list[dict[str, object]] = []
    monkeypatch.setenv("FLEET_OWNER", "t3:fictional-builder")
    monkeypatch.setattr(rehearse, "REPOSITORY_ROOT", shared)
    monkeypatch.setattr(rehearse.fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(rehearse.fleet, "submit", lambda _cli, spec: submitted.append(spec))
    arguments = argparse.Namespace(
        commit=new, from_commit=old, stage=None, name=None, hours=0.0, decides=None,
        http_port=18080, https_port=18443, clean_clone=False,
    )  # fmt: skip

    rehearse.submit(arguments)

    (spec,) = submitted
    inputs, steps = spec["inputs"], spec["steps"]
    assert isinstance(inputs, list)
    assert isinstance(steps, list)
    (checkout,) = inputs
    assert parents(shared, checkout["source"]["rev"]) == [tool, new, old]
    (step,) = steps
    assert step[step.index("--tool-commit") + 1] == tool
