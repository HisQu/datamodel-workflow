"""Shared by the gate's fleet-set tests (test_gate_reattach.py, test_gate_supersede.py,
test_gate_gta_input.py): a fake fleet CLI, fictional jobs as `fleet list --mine` and `fleet show`
give them, the gate ref of a fictional checkout, and a fictional GTA it pins. The `owned` fixture
is in this folder's conftest.py."""

from __future__ import annotations

import importlib
import json
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.setup.worktree_support import commit, git

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from types import ModuleType

    import pytest

OWNER: Final = "t3:fictional-builder"
CHECKOUT: Final = Path("C:/wt/pkg")
OLDER_COMMIT: Final = "1" * 40


def completed(code: int, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout, stderr)


def no_set(argv: list[str]) -> subprocess.CompletedProcess[str]:
    """`fleet status set:ID --json` for a set the fleet doesn't hold: exit 1, as the real CLI."""
    error = f"no job {argv[2]}"
    return completed(1, compact_json_text({"error": error}), error)


def bounds(fleet: ModuleType, run: int = 40, start: int = 2880) -> object:
    return fleet.Deadlines(run_minutes=run, start_minutes=start)


def member_ids(payload: dict[str, object]) -> list[str]:
    jobs = payload["job"]
    assert isinstance(jobs, list)
    return [str(job["id"]) for job in jobs]


def ended(job_id: str, state: str = "done") -> dict[str, str]:
    return {"id": job_id, "state": state, "note": "", "results": ""}


FICTIONAL_HOSTS: Final = ({"host": "host-fictional", "verdict": "now"},)


def check_answer(
    argv: list[str], hosts: Sequence[Mapping[str, str]] = FICTIONAL_HOSTS
) -> subprocess.CompletedProcess[str]:
    """`fleet check --json` of the job or set file `argv[2]`: `hosts` can take each of its jobs,
    by default a fictional host DMW doesn't avoid (test_fleet_avoided_hosts.py checks the
    avoiding)."""
    payload = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
    jobs = payload.get("job", [payload])
    return completed(
        0, compact_json_text({"jobs": [{"id": j["id"], "hosts": list(hosts)} for j in jobs]})
    )


class FakeFleet:
    """The fleet CLI as `capture` runs it, a set file answered as the fleet answers it
    (fleet-scheduler sets_cli.rs and sets.rs): the same file again is a replay; another file under
    a set id it holds is refused, nothing queued. `status set:ID` gives a set it holds or "no
    job"; `list --mine` and `show` give what a test gives; every call is recorded."""

    def __init__(self, mine: list[dict[str, object]] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.held: dict[str, str] = {}
        self.mine = mine or []
        self.specs: dict[str, dict[str, object]] = {}
        self.payloads: list[dict[str, object]] = []
        self.hosts: Sequence[Mapping[str, str]] = FICTIONAL_HOSTS

    def __call__(self, argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(argv))
        verb = argv[1]
        if verb == "submit":
            return self.submit(Path(argv[2]).read_text(encoding="utf-8"))
        if verb == "status" and argv[2].startswith("set:"):
            return self.status(argv)
        if verb == "check":
            return check_answer(argv, self.hosts)
        if verb == "list":
            return completed(0, compact_json_text(self.mine))
        if verb == "show":
            return completed(0, compact_json_text({"spec": self.specs[argv[2]]}))
        return completed(0, "")

    def submit(self, text: str) -> subprocess.CompletedProcess[str]:
        payload = json.loads(text)
        set_id = str(payload["set"]["id"])
        if set_id in self.held and self.held[set_id] != text:
            return completed(1, "", f"set:{set_id}: a job with this id exists")
        self.payloads.append(payload)
        replayed = set_id in self.held
        self.held[set_id] = text
        answer = {"set": set_id, "members": member_ids(payload), "replayed": replayed}
        return completed(0, compact_json_text(answer))

    def status(self, argv: list[str]) -> subprocess.CompletedProcess[str]:
        if (text := self.held.get(argv[2].removeprefix("set:"))) is None:
            return no_set(argv)
        members = [{"id": member, "state": "running"} for member in member_ids(json.loads(text))]
        return completed(0, compact_json_text({"id": argv[2], "members": members}))

    def verbs(self, verb: str) -> list[list[str]]:
        return [call for call in self.calls if call[1] == verb]


def mine(job_id: str, *, stale: bool = True, state: str = "pending") -> dict[str, object]:
    """A job as `fleet list --mine --json` gives it."""
    return {"id": job_id, "state": state, "stale": ["moved on"] if stale else []}


def gate_job(
    rev: str,
    git_path: str = "C:/wt/pkg",
    tracks: str | None = None,
    *,
    gated: str | None = None,
    unit: bool = True,
) -> dict[str, object]:
    """A job's spec as `fleet show --json` gives it: its checkout input at `rev`, and in its
    environment, unless `unit` is False, the unit of the commit it gates: `gated`, else `rev`."""
    source: dict[str, object] = {"git": git_path, "rev": rev}
    if tracks is not None:
        source["tracks"] = tracks
    spec: dict[str, object] = {"inputs": [{"name": "checkout", "source": source}]}
    if unit:
        plan = importlib.import_module("gate_runner.plan")
        gates = plan.GateUnit(gated or rev, "static", plan.LANES["static"].stages)
        spec["env"] = {plan.UNIT_VARIABLE: gates.to_json()}
    return spec


def fictional_gta(folder: Path, count: int = 1) -> list[str]:
    """A fictional GTA repository at `folder` with `count` commits, oldest first."""
    folder.mkdir(parents=True)
    git(folder, "init", "--quiet")
    git(folder, "config", "user.email", "ada@example.org")
    git(folder, "config", "user.name", "Ada Fictional")
    made: list[str] = []
    for number in range(count):
        commit(folder, "gta.txt", f"fictional GTA {number}\n")
        made.append(git(folder, "rev-parse", "HEAD").strip())
    return made


def pin_gta(checkout: Path, gta_commit: str, repository: str = "HisQu/GTA") -> None:
    """A commit in `checkout` whose connector schema pins `gta_commit` of `repository`."""
    gta_input = importlib.import_module("gate_runner.gta_input")
    requirement = f"gta @ git+ssh://git@example.invalid/{repository}.git@{gta_commit}"
    default = {"requirement": {"default": requirement}}
    schema = {"$defs": {"GtaConfiguration": {"properties": default}}}
    (checkout / gta_input.SCHEMA_PATH).parent.mkdir(parents=True, exist_ok=True)
    commit(checkout, gta_input.SCHEMA_PATH, compact_json_text(schema))


def pinned_fictional_gta(checkout: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """`checkout`'s HEAD made to pin a fictional GTA commit, which this PC's GTA mirror (in
    `tmp_path`) holds under no ref, as the gate's own fetch by commit leaves it; that commit."""
    source, mirror = tmp_path / "gta-source", tmp_path / "gta.git"
    (gta,) = fictional_gta(source)
    git(tmp_path, "init", "--quiet", "--bare", str(mirror))
    git(mirror, "fetch", "--quiet", str(source), gta)
    monkeypatch.setattr(importlib.import_module("gate_runner.gta_input"), "MIRROR", mirror)
    pin_gta(checkout, gta)
    return gta


def gate_ref(checkout: Path) -> str:
    """Where the checkout's gate ref points, or "" while it names nothing."""
    found = subprocess.run(  # noqa: S603 - fixed git argv on a fictional repository
        ["git", "-C", str(checkout), "rev-parse", "--verify", "--quiet", "refs/worktree/dmw-gate"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    return found.stdout.strip()
