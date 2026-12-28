"""A held session on the asking PC: its run folder with the state a later command reads, and what
`up` was asked for (session.py)."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from gate_runner.common import ROOT
from worktree_guards import worktree_root

from . import connectors

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from . import job
    from .accounts import Account
    from .connectors import Role

RUNS_FOLDER: Final = "sandbox.runs"
# Windows refuses to replace or remove a file another process has open, and to open one that goes:
# each lasts an instant, so the run's files are asked again, for a second at most.
BUSY_TRIES: Final = 20
BUSY_SECONDS: Final = 0.05


def when_free[T](use: Callable[[], T]) -> T:
    """`use` of a file of the run, once no other command has it."""
    for _ in range(BUSY_TRIES):
        try:
            return use()
        except PermissionError:
            time.sleep(BUSY_SECONDS)
    return use()


@dataclass(frozen=True, slots=True)
class Run:
    folder: Path

    @classmethod
    def named(cls, name: str) -> Run:
        return cls(worktree_root(ROOT).parent / RUNS_FOLDER / name)

    @property
    def logs(self) -> Path:
        return self.folder / "logs"

    @property
    def stop_file(self) -> Path:
        return self.folder / "stop"

    def ask_to_stop(self) -> None:
        when_free(self.stop_file.touch)

    def clear_stop(self) -> None:
        when_free(lambda: self.stop_file.unlink(missing_ok=True))

    def state(self) -> dict[str, object]:
        file = self.folder / "state.json"
        if not file.is_file():
            return {}
        return dict(json.loads(when_free(lambda: file.read_text(encoding="utf-8"))))

    def update(self, **values: object) -> None:
        text = json.dumps(self.state() | values, indent=2)  # noqa: TID251 - read by the helpers
        temporary = self.folder / "state.json.tmp"
        temporary.write_text(text, encoding="utf-8")
        when_free(lambda: temporary.replace(self.folder / "state.json"))

    def connector(self, role: Role, account: Account) -> connectors.Connector:
        return connectors.Connector(
            connectors.label_of(account),
            self.connector_folder(role),
            self.logs / f"connector-{role}.log",
        )

    def connector_folder(self, role: Role) -> Path:
        return self.folder / "connectors" / role


@dataclass(frozen=True, slots=True)
class Session:
    """What `up` was asked for."""

    run: Run
    seed: str
    sources: job.Sources
    minutes: int
    connector_version: str
    browser_checkout: Path
    decides: str | None = None
    connector_build: Path | None = None
    """A checkout whose connector is built and run with Node, as a walk job's is (job_body.paired),
    instead of the published release: a candidate's own LLMs and agent programs."""
