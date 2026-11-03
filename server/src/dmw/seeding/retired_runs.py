"""Recordings a seed retired (`seed.json` `retired_runs`; decision 4A): earlier versions of the
seed shipped them as saved runs, and a project may hold the Runs imported from them. A load asks
the project, through its API, to remove those Runs unless people built on them, and reports what
the project did (`POST /projects/{id}/threads/imports/retirements`)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.seeding.api_client import DmwApiClient


class RetiredRun(BaseModel):
    """A recording an earlier version of the seed shipped as a saved run, by the provenance its
    file gave it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    recorded_at: datetime
    model: str = Field(min_length=1)
    connector_version: str = Field(min_length=1)


@dataclass(frozen=True, slots=True)
class RunsRetiredReport:
    """The project's answer to the seed's retired recordings."""

    retired: int
    """Runs imported from them that were removed."""
    kept: int
    """Runs people or agents built on: kept, with all they hold."""
    built_on: dict[str, int]
    """What was added on top of the kept Runs, by kind."""


def retire_runs(
    api: DmwApiClient, project_id: str, retired: Sequence[RetiredRun]
) -> RunsRetiredReport | None:
    """Ask the project to remove the Runs imported from `retired`, unless people built on
    them; `None` when the seed retired none."""
    if not retired:
        return None
    answer = api.json(
        "POST",
        f"/projects/{project_id}/threads/imports/retirements",
        json_body={"recordings": [run.model_dump(mode="json") for run in retired]},
    )
    if not isinstance(answer, dict):
        answer = {}
    removed, kept, built_on = answer.get("retired"), answer.get("kept"), answer.get("built_on")
    if not isinstance(removed, int) or not isinstance(kept, int) or not isinstance(built_on, dict):
        message = "The server returned no counts for the retired Runs."
        raise SeedingFailedError(message)
    return RunsRetiredReport(
        retired=removed,
        kept=kept,
        built_on={kind: count for kind, count in built_on.items() if isinstance(count, int)},
    )
