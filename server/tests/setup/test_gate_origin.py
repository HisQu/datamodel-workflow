"""The gate fetches origin/v2 before it decides anything against it, and its plan says how long
each lane may take (gate-tool-1219 items 2 and 3, 19 Dec 2026). Fictional repositories only: the
remote is a folder of the test's own."""

from __future__ import annotations

import importlib
import subprocess
import sys
import time
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.gate_support import FICTIONAL_COMMIT

if TYPE_CHECKING:
    from pathlib import Path

origin = importlib.import_module("gate_runner.origin")
cli = importlib.import_module("gate_runner.cli")
levels = importlib.import_module("gate_runner.levels")
common = importlib.import_module("gate_runner.common")
# Taken before the setup folder's fixture replaces it for every test (conftest.py).
REAL_FETCH: Final = origin.fetch


def git(repository: Path, *arguments: str) -> str:
    done = subprocess.run(  # noqa: S603 - argv built here
        [common.tool("git"), "-C", str(repository), *arguments],
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def committed(repository: Path, text: str) -> str:
    (repository / "notes.txt").write_text(text, encoding="utf-8")
    git(repository, "add", "notes.txt")
    author = ("-c", "user.name=Ada Fictional", "-c", "user.email=ada@example.org")
    git(repository, *author, "commit", "-qm", text)
    return git(repository, "rev-parse", "HEAD")


# Spec: item 3: a local origin/v2 behind origin's v2 is moved to it before the gate reads it; two
# gate rounds were lost gating against a stale ref, which only printed "Gating HEAD …".
def test_the_gate_fetches_origin_v2_before_it_reads_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    local, newer = cloned_behind(tmp_path)
    monkeypatch.setattr(origin, "fetch", REAL_FETCH)

    assert levels.resolved(local, levels.INTEGRATION_REF) != newer
    assert origin.fetched(local) == newer


# Spec: Lords rule.remote-calls-have-deadlines: a fetch that fails, or outlasts its deadline (its
# tree stopped), refuses the gate; it never goes on against the ref it had.
def test_a_fetch_that_fails_or_hangs_refuses_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    git(tmp_path, "init", "-q")
    git(tmp_path, "remote", "add", "origin", str(tmp_path / "no-such-remote"))
    monkeypatch.setattr(origin, "fetch", REAL_FETCH)
    with pytest.raises(common.GateError, match="could not fetch"):
        origin.fetch(tmp_path)

    real_tree = origin.ProcessTree
    hanging = [sys.executable, "-c", "import time; time.sleep(60)"]
    monkeypatch.setattr(origin, "ProcessTree", lambda _argv: real_tree(hanging))
    monkeypatch.setattr(origin, "FETCH_SECONDS", 0.5)
    started = time.monotonic()
    with pytest.raises(common.GateError, match="was stopped"):
        origin.fetch(tmp_path)
    assert time.monotonic() - started < 30


def cloned_behind(tmp_path: Path) -> tuple[Path, str]:
    """A clone whose origin/v2 is one commit behind its fictional remote, and that commit."""
    remote, local = tmp_path / "remote", tmp_path / "local"
    remote.mkdir()
    git(remote, "init", "-q", "--initial-branch", "v2")
    committed(remote, "first\n")
    git(tmp_path, "clone", "-q", str(remote), str(local))
    return local, committed(remote, "second\n")


# Spec: item 3 and its review: a gate `--at origin/v2` gates origin's v2 as fetched now, never the
# ref as it stood before the fetch; a proof's `--at` is read after the fetch too.
def test_a_named_commit_is_read_after_the_fetch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    local, newer = cloned_behind(tmp_path)
    monkeypatch.setattr(origin, "fetch", REAL_FETCH)
    monkeypatch.setattr(cli, "ROOT", local)
    gated: list[str] = []

    def here(units: tuple[object, ...], *, dry_run: bool = False) -> int:
        gated.extend(unit.revision for unit in units)  # type: ignore[attr-defined]
        assert dry_run
        return 0

    monkeypatch.setattr(cli, "here", here)
    assert cli.main(["--local", "--dry-run", "--at", "origin/v2"]) == 0
    assert set(gated) == {newer}

    fetched: list[bool] = []
    monkeypatch.setattr(origin, "fetch", lambda _root: fetched.append(True))

    def named_commit(name: str) -> str:
        assert fetched, f"--at {name} was read before the fetch"
        message = "fictional stop after reading --at"
        raise common.GateError(message)

    monkeypatch.setattr(cli, "commit_at", named_commit)
    monkeypatch.setattr(cli, "head", lambda **_: FICTIONAL_COMMIT)
    assert cli.main(["--proof", "server/tests/test_fix.py", "--at", "origin/v2"]) == 1


# Spec: item 3: neither `just gate` nor its plan decides anything when origin/v2 can't be fetched;
# the gate asks the fleet nothing.
@pytest.mark.parametrize(
    ("argv", "said"),
    [(["--plan"], "PLAN FAILED"), (["--tests", "tests/setup/test_gate.py"], "GATE FAILED")],
)
def test_no_gate_or_plan_decides_without_a_fresh_origin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], argv: list[str], said: str
) -> None:
    def unreachable(_root: Path) -> None:
        message = "could not fetch: fictional network down"
        raise common.GateError(message)

    monkeypatch.setattr(origin, "fetch", unreachable)
    monkeypatch.setattr(cli, "head", lambda **_: FICTIONAL_COMMIT)
    monkeypatch.setattr(cli, "tracked_at", lambda *_args: True)
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: pytest.fail("the fleet was asked"))

    assert cli.main(argv) == 1
    assert f"{said}: could not fetch: fictional network down" in capsys.readouterr().err


# Spec: item 2: the plan prints the deadlines its gates run under, from the options that set them,
# so no rule or brief has to carry a number.
def test_the_plan_says_each_lanes_deadlines_and_the_waiters(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    files = (levels.ChangedFile("docs/notes.md", 1),)
    found = levels.classify(
        levels.Change("base", FICTIONAL_COMMIT, files), levels.PathRules({}, {})
    )
    monkeypatch.setattr(cli.levels, "classified", lambda *_args: found)
    monkeypatch.setattr(origin, "fetched", lambda _root: FICTIONAL_COMMIT)

    assert cli.main(["--plan", "--deadline", "77", "--start-deadline", "11"]) == 0
    said = capsys.readouterr().out
    assert (
        "In each: each lane may wait 11 min to start (--start-deadline) and run 77 min "
        f"(--deadline); the waiter gives up after {11 + 77 + cli.fleet.WAIT_MARGIN_MINUTES} min "
        "and cancels nothing."
    ) in said.splitlines()
