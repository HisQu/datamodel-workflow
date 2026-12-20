"""Spec (issue #311; design-migration-runner.md section 7, step 0): a deploy rehearsal with
`--from OLD` proves the way back. After the upgrade passed, the commit's stack writes once more,
stops with its volumes kept, and OLD's stack starts on them and reads what both wrote: each
staged Run's list line, every staged person's sign-in, and the library projects' pages. Then the
commit's stack starts again. The verdict goes into summary.json and logs/check.log. It reports
and fails nothing, because a break nobody declared must not stop every deploy; only a commit's
stack that does not come back fails the job. Bare Python on `scripts/`; the stacks and their
answers are fictional."""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

way_back: ModuleType = importlib.import_module("deploy_rehearsal_way_back")
world: ModuleType = importlib.import_module("deploy_rehearsal_world")
library: ModuleType = importlib.import_module("deploy_rehearsal_library")
sandbox: ModuleType = importlib.import_module("sandbox_runner")
docker_command: ModuleType = importlib.import_module("docker_command")

ORIGIN: Final = "https://rehearsal.invalid"
OLD_COMMIT: Final = "c59d78684f6f58bac223b6d0abb25da1d68c3606"
OLD: Final = Path("old")
NEW: Final = Path("new")


@dataclass
class _Installation:
    def origin(self) -> str:
        return ORIGIN


@dataclass
class _Stack:
    """The rehearsal's stack: which tree is up, what it did, and which tree fails to start."""

    refuses: frozenset[Path] = frozenset()
    unanswered: bool = False
    """A refused start that Docker never answers (its deadline), else one that exits 1."""
    up_now: Path | None = NEW
    did: list[str] = field(default_factory=list)
    installation: _Installation = field(default_factory=_Installation)

    def up(self, tree: Path) -> dict[str, object]:
        self.did.append(f"up {tree}")
        if tree in self.refuses and self.unanswered:
            raise docker_command.DockerUnanswered(1200, ["docker", "compose", "up", str(tree)])
        if tree in self.refuses:
            message = f"{tree}'s stack didn't start (exit 1)"
            raise sandbox.SandboxError(message)
        self.up_now = tree
        return {"up_seconds": 1}

    def down(self, _log: str, *, volumes: bool) -> int:
        self.did.append(f"down, volumes {'gone' if volumes else 'kept'}")
        self.up_now = None
        return 0

    def trust_caddy(self, results: Path) -> Path:
        return results / "caddy-root.crt"

    def keep_server_log(self, name: str) -> None:
        self.did.append(f"log {name}")


@pytest.fixture
def results(tmp_path: Path) -> Path:
    """The job's results with the default world staged on OLD: people, Runs and the library."""
    (tmp_path / "logs").mkdir()
    (tmp_path / "seed").mkdir()
    (tmp_path / "seed" / world.RUNS_FILE).write_text("{}", encoding="utf-8")
    (tmp_path / "seed" / library.LIBRARY_FILE).write_text("{}", encoding="utf-8")
    return tmp_path


def _reads(
    monkeypatch: pytest.MonkeyPatch, stack: _Stack, failing: dict[str, str] | None = None
) -> list[str]:
    """Each read answered from the stack that is up, OLD's failing where `failing` says; the
    reads in the order they ran, each with the tree it read."""
    done: list[str] = []
    refused = failing or {}

    def read(name: str, lines: list[str]) -> list[str]:
        done.append(f"{name} on {stack.up_now}")
        if stack.up_now == OLD and name in refused:
            raise sandbox.SandboxError(refused[name])
        return lines

    def journey(_origin: str, seed_files: Path) -> list[str]:
        (seed_files / world.JOURNEY_FILE).write_text("{}", encoding="utf-8")
        return read("journey", ["saved"])

    def read_back(_origin: str, _seed_files: Path, runs_file: str = world.RUNS_FILE) -> list[str]:
        return read(runs_file, ["saved"])

    monkeypatch.setattr(world, "journey", journey)
    monkeypatch.setattr(world, "read_back", read_back)
    monkeypatch.setattr(way_back, "signed_in", lambda *_args: read("sign-in", ["administrator"]))
    monkeypatch.setattr(library, "pages_answer", lambda *_args: read("pages", ["first pin"]))
    return done


def _proven(stack: _Stack, results: Path, *, default_world: bool = True) -> dict[str, object]:
    verdict: dict[str, object] = way_back.proven(
        stack, OLD, NEW, OLD_COMMIT, results, default_world=default_world
    )
    return verdict


def _check_log(results: Path) -> str:
    return (results / "logs" / "check.log").read_text(encoding="utf-8")


def test_old_reads_what_both_releases_wrote_and_the_commits_stack_comes_back(
    monkeypatch: pytest.MonkeyPatch, results: Path
) -> None:
    stack = _Stack()
    done = _reads(monkeypatch, stack)

    verdict = _proven(stack, results)

    assert verdict["to"] == OLD_COMMIT
    assert verdict["reads"] is True
    assert done == [
        f"journey on {NEW}",
        f"{world.RUNS_FILE} on {OLD}",
        f"{world.JOURNEY_FILE} on {OLD}",
        f"sign-in on {OLD}",
        f"pages on {OLD}",
    ]
    assert stack.did == [
        "log way-back-new-server",
        "down, volumes kept",
        f"up {OLD}",
        "log way-back-old-server",
        "down, volumes kept",
        f"up {NEW}",
    ]
    assert stack.up_now == NEW
    assert f"way back to {OLD_COMMIT[:12]}: reads" in _check_log(results)


def test_a_read_old_fails_is_reported_and_fails_nothing(
    monkeypatch: pytest.MonkeyPatch, results: Path
) -> None:
    stack = _Stack()
    done = _reads(monkeypatch, stack, {world.JOURNEY_FILE: "GET /threads/x: 500 unknown field"})

    verdict = _proven(stack, results)

    assert verdict["reads"] == ["Runs the commit staged: GET /threads/x: 500 unknown field"]
    assert f"pages on {OLD}" in done  # the reads after it still ran
    assert stack.up_now == NEW
    log = _check_log(results)
    assert "FAILED Runs the commit staged: GET /threads/x: 500 unknown field" in log
    assert f"way back to {OLD_COMMIT[:12]}: 1 failing read(s)" in log


@pytest.mark.parametrize("unanswered", [False, True])
def test_old_that_does_not_start_on_the_commits_data_is_the_verdict(
    monkeypatch: pytest.MonkeyPatch, results: Path, *, unanswered: bool
) -> None:
    stack = _Stack(refuses=frozenset({OLD}), unanswered=unanswered)
    done = _reads(monkeypatch, stack)

    verdict = _proven(stack, results)

    reads = verdict["reads"]
    assert isinstance(reads, list)
    assert [read.split(":")[0] for read in reads] == [
        f"{OLD_COMMIT[:12]} didn't start on the commit's data"
    ]
    assert done == [f"journey on {NEW}"]
    assert "log way-back-old-server" in stack.did
    assert stack.up_now == NEW


def test_a_journey_the_commits_stack_fails_is_reported_and_old_still_reads_its_own(
    monkeypatch: pytest.MonkeyPatch, results: Path
) -> None:
    stack = _Stack()
    done = _reads(monkeypatch, stack)

    def refused(_origin: str, _seed_files: Path) -> list[str]:
        message = "POST /projects: 503 dependency_unavailable"
        raise sandbox.SandboxError(message)

    monkeypatch.setattr(world, "journey", refused)

    verdict = _proven(stack, results)

    assert verdict["reads"] == ["the commit's journey: POST /projects: 503 dependency_unavailable"]
    assert done == [f"{world.RUNS_FILE} on {OLD}", f"sign-in on {OLD}", f"pages on {OLD}"]


def test_with_olds_own_world_the_way_back_is_not_run_and_says_so(
    monkeypatch: pytest.MonkeyPatch, results: Path
) -> None:
    stack = _Stack()
    done = _reads(monkeypatch, stack)

    verdict = _proven(stack, results, default_world=False)

    assert verdict == {"to": OLD_COMMIT, "reads": way_back.NOT_RUN}
    assert done == []
    assert stack.did == []


def test_a_commits_stack_that_does_not_come_back_fails_the_job(
    monkeypatch: pytest.MonkeyPatch, results: Path
) -> None:
    stack = _Stack(refuses=frozenset({NEW}))
    _reads(monkeypatch, stack)

    with pytest.raises(sandbox.SandboxError, match="new's stack didn't start"):
        _proven(stack, results)
