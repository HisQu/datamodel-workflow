"""The sandbox's fleet job: its kind, its asks and its git inputs; nothing about where it runs.

Its step starts its own containers, so the kind sends it only where the fleet sweeps Docker
(the fleet owner's config). The job runs this tool from the tool's commit, its first input and
checkout, and tests the app at the walk's commit, staged beside it as a second input when it
differs; RG_data's commit comes along when the seed needs it. The walk travels in the step's own
arguments."""

from __future__ import annotations

import secrets
from typing import TYPE_CHECKING, Final

from gate_runner import fleet

if TYPE_CHECKING:
    from pathlib import Path

    from .walks import Walk

KIND: Final = "dmw.sandbox"
PRIORITY_REASON: Final = (
    "a DMW walk on a disposable stack (`just sandbox walk`); DMW stays at or below 550"
)
# First asks, unmeasured (31 Oct 2026): mongod and mongot capped at 1 GiB each (mongo_search's
# focused profile), the server about 1 GB, the web dev server about 0.7, headless Chromium about
# 1, the RG seed's preparer about 1 while it runs, and a margin. The job prints the host's peak
# memory rise (`Host memory during the gate`, gate_runner.fleet); the first proof replaces these.
CORES: Final = 4
RAM_GB: Final = 6
# A restored seed: about 5 min of setup and a short walk; a seed built first adds about 7.
EST_MIN: Final = 25
# The job's own deadline on its host; past it, it tears down and fails.
JOB_DEADLINE_MINUTES: Final = 60
APP_INPUT: Final = "app"
RG_DATA_INPUT: Final = "rg_data"


def spec(
    walk: Walk, commits: tuple[str, str], checkout: Path, rg_data: tuple[Path, str] | None
) -> dict[str, object]:
    """One walk's job: `commits` are the tool's and the app's, both in `checkout`'s repository;
    `rg_data`, a repository holding the commit the seed needs."""
    tool_commit, app_commit = commits
    argv = [
        "scripts/sandbox.py", "job",
        "--walk-name", walk.name,
        "--walk", walk.text,
        "--seed", walk.seed,
        "--app-commit", app_commit,
        "--deadline", str(JOB_DEADLINE_MINUTES),
    ]  # fmt: skip
    inputs: list[dict[str, object]] = [
        {"name": "checkout", "source": {"git": checkout.as_posix(), "rev": tool_commit}}
    ]
    if app_commit != tool_commit:
        source = {"git": checkout.as_posix(), "rev": app_commit}
        inputs.append({"name": APP_INPUT, "source": source})
    if rg_data is not None:
        repository, rg_commit = rg_data
        source = {"git": repository.as_posix(), "rev": rg_commit}
        inputs.append({"name": RG_DATA_INPUT, "source": source})
    return {
        "id": f"dmw-sandbox-{walk.name}-{app_commit[:8]}-{secrets.token_hex(2)}",
        "group": fleet.GROUP,
        "kind": KIND,
        "priority": fleet.PRIORITY,
        "priority_reason": PRIORITY_REASON,
        "est_min": EST_MIN,
        "steps": [["sh", "-c", fleet.LINUX_STEP, "sandbox", *argv]],
        "requires": {"os": "linux", "cores": CORES, "ram_gb": RAM_GB},
        "inputs": inputs,
    }
