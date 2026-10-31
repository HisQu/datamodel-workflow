"""The sandbox's fleet job: its kind, its asks and its git inputs; nothing about where it runs.

Its step starts its own containers, so the kind sends it only where the fleet sweeps Docker
(the fleet owner's config). The job runs this tool from the tool's commit, its first input and
checkout, and tests the app at the walk's commit, staged beside it as a second input when it
differs; RG_data's commit comes along when the seed needs it. The walk travels in the step's own
arguments."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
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
# A walk job's own deadline on its host, and a held job's up step's; past it, it tears down.
JOB_DEADLINE_MINUTES: Final = 60
# A held stack's longest hold: the fleet's checkpoint policy allows two hours between pauses.
MOST_HELD_MINUTES: Final = 120
APP_INPUT: Final = "app"
RG_DATA_INPUT: Final = "rg_data"


@dataclass(frozen=True, slots=True)
class Sources:
    """Where a job's code and data come from: the tool's and the app's commits, both in the
    checkout's repository, and a repository holding the RG_data commit the seed needs."""

    checkout: Path
    tool_commit: str
    app_commit: str
    rg_data: tuple[Path, str] | None


def spec(walk: Walk, sources: Sources) -> dict[str, object]:
    """One walk's job."""
    argv = [
        "scripts/sandbox.py", "job",
        "--walk-name", walk.name,
        "--walk", walk.text,
        "--seed", walk.seed,
        "--app-commit", sources.app_commit,
        "--deadline", str(JOB_DEADLINE_MINUTES),
    ]  # fmt: skip
    return {
        "id": f"dmw-sandbox-{walk.name}-{sources.app_commit[:8]}-{secrets.token_hex(2)}",
        **common(sources),
        "est_min": EST_MIN,
        "steps": [step(argv)],
    }


def held_spec(seed: str, sources: Sources, port: int, minutes: int) -> dict[str, object]:
    """A held stack's job (held.py): `up`, then `hold` for `minutes` on the forwarded `port`.
    The job keeps its host between the two, so nothing takes the slot its databases hold."""
    shared = ["--seed", seed, "--app-commit", sources.app_commit, "--port", str(port)]
    up = ["scripts/sandbox.py", "job-up", *shared, "--deadline", str(JOB_DEADLINE_MINUTES)]
    hold = ["scripts/sandbox.py", "job-hold", *shared, "--deadline", str(minutes)]
    return {
        "id": f"dmw-sandbox-held-{sources.app_commit[:8]}-{secrets.token_hex(2)}",
        **common(sources),
        "est_min": EST_MIN + minutes,
        "hold_between_steps": True,
        "steps": [step(up), step(hold)],
    }


def step(argv: list[str]) -> list[str]:
    return ["sh", "-c", fleet.LINUX_STEP, "sandbox", *argv]


def common(sources: Sources) -> dict[str, object]:
    """What every sandbox job declares: its kind, priority, asks and git inputs."""
    inputs: list[dict[str, object]] = [
        {
            "name": "checkout",
            "source": {"git": sources.checkout.as_posix(), "rev": sources.tool_commit},
        }
    ]
    if sources.app_commit != sources.tool_commit:
        source = {"git": sources.checkout.as_posix(), "rev": sources.app_commit}
        inputs.append({"name": APP_INPUT, "source": source})
    if sources.rg_data is not None:
        repository, rg_commit = sources.rg_data
        source = {"git": repository.as_posix(), "rev": rg_commit}
        inputs.append({"name": RG_DATA_INPUT, "source": source})
    return {
        "group": fleet.GROUP,
        "kind": KIND,
        "priority": fleet.PRIORITY,
        "priority_reason": PRIORITY_REASON,
        "requires": {"os": "linux", "cores": CORES, "ram_gb": RAM_GB},
        "inputs": inputs,
    }
