"""One gate run's identity, and the Docker resources that carry it."""

from __future__ import annotations

import os
import secrets
import time
from dataclasses import dataclass, field
from typing import Final

from mongo_search import SearchStack

from .common import OWNER_LABEL, RUN_LABEL, STARTED_LABEL, GateError, capture

RUN_PREFIX: Final = "dmw-gate-"
# Removal order: containers hold volumes and networks.
RESOURCE_KINDS: Final = ("container", "volume", "network")


@dataclass(frozen=True, slots=True)
class GateRun:
    """A run ID that names the run's containers and compose project, and labels all it creates."""

    run_id: str
    started: int
    fleet_job: str = ""

    @classmethod
    def new(cls) -> GateRun:
        return cls(
            run_id=f"{RUN_PREFIX}{secrets.token_hex(4)}",
            started=int(time.time()),
            fleet_job=os.environ.get("FLEET_JOB", ""),
        )

    @property
    def search_stack(self) -> SearchStack:
        """The run's MongoDB, its mongot and their network."""
        return SearchStack.named(self.run_id)

    @property
    def exchange_project(self) -> str:
        return f"{self.run_id}-exchange"

    @property
    def labels(self) -> dict[str, str]:
        owner_key, owner_value = OWNER_LABEL.split("=")
        labels = {owner_key: owner_value, RUN_LABEL: self.run_id, STARTED_LABEL: str(self.started)}
        if self.fleet_job:
            labels["fleet.job"] = self.fleet_job
        return labels

    @property
    def stack_labels(self) -> str:
        """The run's resource labels in the form the just recipes accept."""
        return " ".join(f"{key}={value}" for key, value in self.labels.items())


@dataclass(slots=True)
class LeftoverRun:
    """Resources Docker still holds for one run ID, as `docker <kind> ls` lists them."""

    run_id: str
    started: int | None = None
    resources: list[tuple[str, str]] = field(default_factory=list)

    def is_older_than(self, seconds: float, now: float) -> bool:
        return self.started is not None and now - self.started > seconds


def docker_lines(docker: str, *argv: str) -> list[str]:
    result = capture([docker, *argv])
    if result.returncode != 0:
        message = f"`docker {' '.join(argv)}` failed: {result.stderr.strip()}"
        raise GateError(message)
    return [line for line in result.stdout.splitlines() if line.strip()]


def list_command(kind: str, label_filter: str, *columns: str) -> list[str]:
    """`docker <kind> ls` for one label, printing the resource's ID and the given labels."""
    listing = ["ps", "--all"] if kind == "container" else [kind, "ls"]
    identifier = "{{.Name}}" if kind == "volume" else "{{.ID}}"
    output = "\t".join([identifier, *(f'{{{{.Label "{column}"}}}}' for column in columns)])
    return [*listing, "--filter", f"label={label_filter}", "--format", output]


def remove_run(docker: str, run_id: str) -> list[str]:
    """Remove exactly what carries this run ID, kind by kind; the errors, if any.

    Each kind is listed right before its removal: removing a container also removes its
    anonymous volumes."""
    errors: list[str] = []
    for kind in RESOURCE_KINDS:
        removal = ["rm", "--force", "--volumes"] if kind == "container" else [kind, "rm"]
        try:
            if identifiers := docker_lines(docker, *list_command(kind, f"{RUN_LABEL}={run_id}")):
                docker_lines(docker, *removal, *identifiers)
        except GateError as error:
            errors.append(str(error))
    return errors


def leftover_runs(docker: str) -> list[LeftoverRun]:
    """Every run ID that still labels a resource, with when it started."""
    runs: dict[str, LeftoverRun] = {}
    for kind in RESOURCE_KINDS:
        for line in docker_lines(docker, *list_command(kind, RUN_LABEL, RUN_LABEL, STARTED_LABEL)):
            identifier, run_id, started = line.split("\t")
            if not run_id.startswith(RUN_PREFIX):
                continue
            run = runs.setdefault(run_id, LeftoverRun(run_id))
            run.resources.append((kind, identifier))
            if started.isdigit():
                run.started = int(started)
    return sorted(runs.values(), key=lambda run: (run.started or 0, run.run_id))
