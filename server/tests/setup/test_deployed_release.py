"""Spec (issue #311, the orchestrator's decision of 20 Dec 2026): the upgrade tests' previous
release comes from the deploy record, not from a constant moved by hand. Each deploy adds an
append-only tag `deployed/<UTC time>` at the commit it deployed; a commit's previous release is
the newest such tag it reaches. The gate resolves it where the tags are and hands it to its lanes
as DMW_TEST_PREVIOUS_RELEASE, since a lane's snapshot holds no tags (scripts/deployed_release.py).
Fictional repositories only."""

from __future__ import annotations

import importlib
import os
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from tests.setup.fleet_support import bounds
from tests.setup.worktree_support import commit, git
from tests.support import clear_dmw_environment

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

RECORD = importlib.import_module("deployed_release")
SETS = importlib.import_module("gate_runner.fleet_set")
PLAN = importlib.import_module("gate_runner.plan")
READ_FROM_THE_RECORD = RECORD.environment


@pytest.fixture
def recorded(owned: ModuleType, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """`owned`, its gate reading the real deploy record of the test's repository."""
    monkeypatch.setattr(RECORD, "environment", READ_FROM_THE_RECORD)
    return owned


def _unit(lane: str, revision: str) -> object:
    """A gate unit of `lane` at a real commit of the test's repository."""
    return PLAN.GateUnit(revision, lane, PLAN.LANES[lane].stages)


def _head(repository: Path) -> str:
    return git(repository, "rev-parse", "HEAD").strip()


def test_the_previous_release_is_the_newest_deploy_the_commit_reaches(shared: Path) -> None:
    first = _head(shared)
    RECORD.record(shared, first, datetime(2026, 12, 1, 9, 0, tzinfo=UTC))
    commit(shared, "a.txt", "deployed second\n")
    second = _head(shared)
    RECORD.record(shared, second, datetime(2026, 12, 10, 9, 0, tzinfo=UTC))
    # A later deploy of a commit the tested one doesn't hold is no earlier state of it.
    git(shared, "switch", "--quiet", "--create", "elsewhere")
    commit(shared, "b.txt", "deployed elsewhere\n")
    RECORD.record(shared, _head(shared), datetime(2026, 12, 20, 9, 0, tzinfo=UTC))
    git(shared, "switch", "--quiet", "v2")
    commit(shared, "c.txt", "the candidate\n")
    # A tag outside the record's format is no deploy.
    git(shared, "tag", "deployed/latest")

    found = RECORD.previous_release(shared, _head(shared))

    assert found == RECORD.Deployed("deployed/20261210T090000Z", second)


def test_a_deploy_is_recorded_as_an_annotated_tag_named_by_its_utc_time(shared: Path) -> None:
    berlin_noon = datetime.fromisoformat("2026-12-20T12:06:00+01:00")

    name = RECORD.record(shared, "HEAD", berlin_noon)

    assert name == "deployed/20261220T110600Z"
    assert git(shared, "cat-file", "-t", name).strip() == "tag"
    assert git(shared, "rev-parse", f"{name}^{{commit}}").strip() == _head(shared)


def test_a_commit_that_reaches_no_deploy_names_no_previous_release(shared: Path) -> None:
    assert RECORD.previous_release(shared, "HEAD") is None
    assert RECORD.environment(shared, "HEAD") == {}


def test_each_lane_of_a_gate_carries_the_previous_release_of_the_commit_it_gates(
    recorded: ModuleType, shared: Path
) -> None:
    deployed = _head(shared)
    RECORD.record(shared, deployed, datetime(2026, 12, 20, 11, 6, tzinfo=UTC))
    commit(shared, "a.txt", "the candidate\n")
    units = [_unit(lane, _head(shared)) for lane in ("static", "server")]

    payload = SETS.gate_set(units, shared, bounds(recorded))

    jobs = payload["job"]
    assert isinstance(jobs, list)
    assert [job["env"][RECORD.VARIABLE] for job in jobs] == [deployed, deployed]


def test_a_gate_whose_commit_reaches_no_deploy_names_none_so_the_upgrade_tests_fail_closed(
    recorded: ModuleType, shared: Path
) -> None:
    unit = _unit("server", _head(shared))

    payload = SETS.gate_set([unit], shared, bounds(recorded))

    jobs = payload["job"]
    assert isinstance(jobs, list)
    assert RECORD.VARIABLE not in jobs[0]["env"]


def test_a_new_deploy_makes_the_same_plan_another_set(recorded: ModuleType, shared: Path) -> None:
    """The fleet answers a set id it knows with that set's old verdict: a gate asked against a
    newer previous release is another question."""
    RECORD.record(shared, "HEAD", datetime(2026, 12, 19, 9, 0, tzinfo=UTC))
    commit(shared, "a.txt", "deployed next\n")
    unit = _unit("server", _head(shared))
    before = SETS.gate_set([unit], shared, bounds(recorded))

    RECORD.record(shared, "HEAD", datetime(2026, 12, 20, 9, 0, tzinfo=UTC))
    after = SETS.gate_set([unit], shared, bounds(recorded))

    assert before["set"]["id"] != after["set"]["id"]


def test_the_upgrade_tests_start_the_release_the_gate_names_and_fail_closed_without_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    upgrade_tests = importlib.import_module("tests.api.previous_release")
    loader = importlib.import_module("dmw.kernel.config.loader")
    assert upgrade_tests.PREVIOUS_RELEASE_VARIABLE == RECORD.VARIABLE
    # As a lane's job passes it: set before each test's own environment is made (every test
    # first drops DMW_ variables but test inputs), and no setting the server's loader refuses.
    monkeypatch.setenv(RECORD.VARIABLE, "c59d78684f6f58bac223b6d0abb25da1d68c3606")
    clear_dmw_environment(monkeypatch)
    loader._reject_unknown_environment_variables(dict(os.environ))  # noqa: SLF001 - its rule
    assert upgrade_tests.previous_release() == "c59d78684f6f58bac223b6d0abb25da1d68c3606"

    monkeypatch.delenv(RECORD.VARIABLE)
    with pytest.raises(AssertionError, match=r"deployed_release\.py newest") as failed:
        upgrade_tests.previous_release()
    assert "deployed_release.py tag" in str(failed.value)
