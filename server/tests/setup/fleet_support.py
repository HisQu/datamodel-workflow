"""Shared by the gate's fleet-set tests (test_gate_reattach.py, test_gate_supersede.py): a fake
fleet CLI, fictional jobs as `fleet list --mine` and `fleet show` give them, and the gate ref of a
fictional checkout. The `owned` fixture is in this folder's conftest.py."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from types import ModuleType

OWNER: Final = "t3:fictional-builder"
CHECKOUT: Final = Path("C:/wt/pkg")
OLDER_COMMIT: Final = "1" * 40
GTA: Final = {"name": "gta", "source": {"git": "C:/mirror", "rev": "a" * 40}}


def completed(code: int, stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout, "")


def bounds(fleet: ModuleType, run: int = 40, start: int = 2880) -> object:
    return fleet.Deadlines(run_minutes=run, start_minutes=start)


def member_ids(payload: dict[str, object]) -> list[str]:
    jobs = payload["job"]
    assert isinstance(jobs, list)
    return [str(job["id"]) for job in jobs]


def ended(job_id: str, state: str = "done") -> dict[str, str]:
    return {"id": job_id, "state": state, "note": "", "results": ""}


class FakeFleet:
    """The fleet CLI as `capture` runs it: a set file answered as the fleet answers it (a replay
    when it saw that file before), `list --mine` and `show` from what a test gives, every call
    recorded."""

    def __init__(self, mine: list[dict[str, object]] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.seen: set[str] = set()
        self.mine = mine or []
        self.specs: dict[str, dict[str, object]] = {}
        self.payloads: list[dict[str, object]] = []

    def __call__(self, argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(argv))
        verb = argv[1]
        if verb == "submit":
            text = Path(argv[2]).read_text(encoding="utf-8")
            payload = json.loads(text)
            self.payloads.append(payload)
            replayed = text in self.seen
            self.seen.add(text)
            answer = {
                "set": payload["set"]["id"],
                "members": member_ids(payload),
                "replayed": replayed,
                "warnings": [],
            }
            return completed(0, compact_json_text(answer))
        if verb == "list":
            return completed(0, compact_json_text(self.mine))
        if verb == "show":
            return completed(0, compact_json_text({"spec": self.specs[argv[2]]}))
        return completed(0, "")

    def verbs(self, verb: str) -> list[list[str]]:
        return [call for call in self.calls if call[1] == verb]


def mine(job_id: str, *, stale: bool = True, state: str = "pending") -> dict[str, object]:
    """A job as `fleet list --mine --json` gives it."""
    return {"id": job_id, "state": state, "stale": ["moved on"] if stale else []}


def gate_job(rev: str, git_path: str = "C:/wt/pkg", tracks: str | None = None) -> dict[str, object]:
    """A job's spec as `fleet show --json` gives it: its checkout input."""
    source: dict[str, object] = {"git": git_path, "rev": rev}
    if tracks is not None:
        source["tracks"] = tracks
    return {"inputs": [{"name": "checkout", "source": source}]}


def gate_ref(checkout: Path) -> str:
    """Where the checkout's gate ref points, or "" while it names nothing."""
    found = subprocess.run(  # noqa: S603 - fixed git argv on a fictional repository
        ["git", "-C", str(checkout), "rev-parse", "--verify", "--quiet", "refs/worktree/dmw-gate"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    return found.stdout.strip()
