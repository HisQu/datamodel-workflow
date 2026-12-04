"""One gate run's identity, and the Docker resources that carry it."""

from __future__ import annotations

import os
import secrets
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from docker_command import COMMAND_SECONDS, run_docker
from mongo_search import SearchStack

from .common import OWNER_LABEL, RUN_LABEL, STARTED_LABEL, GateError

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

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


@dataclass(slots=True)
class LeftoverRun:
    """Resources Docker still holds for one run ID, as `docker <kind> ls` lists them."""

    run_id: str
    started: int | None = None
    resources: list[tuple[str, str]] = field(default_factory=list)

    def is_older_than(self, seconds: float, now: float) -> bool:
        return self.started is not None and now - self.started > seconds


def docker_lines(
    docker: str,
    *argv: str,
    seconds: float = COMMAND_SECONDS,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> list[str]:
    """The command's output lines; a failure is a GateError, a Docker that didn't answer
    within `seconds` DockerUnanswered, which no caller here waits out."""
    result = run_docker([docker, *argv], seconds=seconds, cwd=cwd, env=env)
    if result.returncode != 0:
        message = f"`docker {' '.join(argv)}` failed: {result.stderr.strip()}"
        raise GateError(message)
    return [line for line in result.stdout.splitlines() if line.strip()]


def list_command(kind: str, label_filters: Sequence[str], *columns: str) -> list[str]:
    """`docker <kind> ls` of what carries every one of the labels (`key` or `key=value`),
    printing the resource's ID and the given labels."""
    listing = ["ps", "--all"] if kind == "container" else [kind, "ls"]
    identifier = "{{.Name}}" if kind == "volume" else "{{.ID}}"
    output = "\t".join([identifier, *(f'{{{{.Label "{column}"}}}}' for column in columns)])
    filters = [argument for label in label_filters for argument in ("--filter", f"label={label}")]
    return [*listing, *filters, "--format", output]


def _filters(labels: Mapping[str, str]) -> list[str]:
    return [f"{key}={value}" for key, value in labels.items()]


def remove_labelled(docker: str, labels: Mapping[str, str]) -> list[str]:
    """Remove exactly the containers, volumes and networks that carry every one of the labels,
    kind by kind; the errors, if any.

    Each kind is listed right before its removal: removing a container also removes its
    anonymous volumes."""
    errors: list[str] = []
    for kind in RESOURCE_KINDS:
        removal = ["rm", "--force", "--volumes"] if kind == "container" else [kind, "rm"]
        try:
            if identifiers := docker_lines(docker, *list_command(kind, _filters(labels))):
                docker_lines(docker, *removal, *identifiers)
        except GateError as error:
            errors.append(str(error))
    return errors


def labelled(docker: str, labels: Mapping[str, str]) -> tuple[tuple[str, str], ...]:
    """The containers, volumes and networks that still carry every one of the labels: each one's
    kind and ID."""
    return tuple(
        (kind, identifier)
        for kind in RESOURCE_KINDS
        for identifier in docker_lines(docker, *list_command(kind, _filters(labels)))
    )


def remove_run(docker: str, run_id: str) -> list[str]:
    """Remove exactly what carries this run ID, kind by kind; the errors, if any."""
    return remove_labelled(docker, {RUN_LABEL: run_id})


def leftover_runs(docker: str) -> list[LeftoverRun]:
    """Every run ID that still labels a resource, with when it started."""
    runs: dict[str, LeftoverRun] = {}
    for kind in RESOURCE_KINDS:
        listed = list_command(kind, (RUN_LABEL,), RUN_LABEL, STARTED_LABEL)
        for line in docker_lines(docker, *listed):
            identifier, run_id, started = line.split("\t")
            if not run_id.startswith(RUN_PREFIX):
                continue
            run = runs.setdefault(run_id, LeftoverRun(run_id))
            run.resources.append((kind, identifier))
            if started.isdigit():
                run.started = int(started)
    return sorted(runs.values(), key=lambda run: (run.started or 0, run.run_id))
