"""The sandbox's fleet job: its kind, its asks and its git input; where it runs only for a held
stack (HELD_HOST) and a walk with a real agent (`--on`).

Its step starts its own containers, so the kind sends it only where the fleet sweeps Docker
(the fleet owner's config); a walk job declares them, MongoDB and mongot with their caps (F61). The
job runs this tool from the tool's commit and tests the app at the walk's commit. Its one git
input (the fleet's F150) is the tool's commit, carrying the app's commit when it differs and
RG_data's when the seed needs it (gate_runner.checkout_commit). The walk travels in the step's
own arguments."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from gate_runner import checkout_commit, fleet

from . import SandboxError
from .stack import STACK_PROFILE
from .walks import WALK_MIN

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from .walks import Walk

KIND: Final = "dmw.sandbox"
PRIORITY_REASON: Final = (
    "a DMW walk on a disposable stack (`just sandbox walk`); DMW stays at or below 550"
)
# A walk that decides a deploy ranks with merge gates under the fleet's grant (its deploy-check
# class), in a kind of the same needs that runs one per host; the fleet folds the kind back into
# KIND once a slot can name a class (the fleet owner, 31 Oct 2026).
DEPLOY_KIND: Final = "dmw.sandbox-deploy"
# The purpose of a job in DEPLOY_KIND that decides no deploy: the one KIND's jobs have, so it
# keeps the host to itself without ranking as a deploy check.
BUILDER_PURPOSE: Final = "builder"
# ram_gb, measured 31 Oct 2026 (`Host memory during the gate`): 2.1 GB peak rise with the rg-texts
# seed built (dmw-sandbox-smoke-b1de1c21-caca, khaleesi-wsl) and 2.2 GB on gamergrill
# (dmw-sandbox-vf1-dmw-core-b1de1c21-9a6b); 1.7 GB restored with a 44-action walk. The peak and a
# fifth, rounded up: 3. A batch adds no memory: its walks run one after another on one stack and
# one browser. The step's own processes, containers apart, peaked at
# 2.2 GB (gate.log's job memory, dmw-sandbox-step-kinds-26e9935a-1f54, khaleesi-wsl, 31 Oct): 3
# holds for them, and the ask adds the declared containers on top (common). cores: the fleet's
# expected 1.41 cores, containers included (`fleet show dmw-sandbox-review-decisions-34129689-77fc`,
# 1 Dec 2026), times 1.5, rounded up; it holds the declared containers' 2 CPUs and one for the step.
CORES: Final = 3
RAM_GB: Final = 3
# Measured: 279 s for a seed built and a 4-shot walk; 7 s to restore the seed. EST_MIN covers a
# seed built and one walk of WALK_MIN; each walk adds its own minutes (walks.py; unmeasured).
EST_MIN: Final = 15
# A walk job's own deadline on its host for a first walk of WALK_MIN, and a held job's up step's;
# each further walk adds its minutes; past it, the job tears down.
JOB_DEADLINE_MINUTES: Final = 60
# A walk with `connectors` runs its agent on the fleet account's own Codex sign-in, which lives on
# one host the asker names (`--on`); the fleet keeps no record of what is signed in where
# (Johannes, 2 Nov 2026: "the setup jobs themselves should take care of that"). Its first step
# checks the sign-in there and fails the job at once without it.
SIGN_IN_PROBE: Final = ["sh", "scripts/sandbox_runner/codex_sign_in.sh"]
PIN_REASON: Final = (
    "a walk with a real agent: the fleet account's Codex sign-in lives on this host, and the "
    "job's first step checks it (scripts/sandbox_runner/codex_sign_in.sh)"
)
# A held stack's longest hold: the fleet's checkpoint policy allows two hours between pauses.
MOST_HELD_MINUTES: Final = 120
# The fleet refuses a job with undeclared containers that a shared host could take (the fleet
# owner, 27 Dec 2026), so a held stack names the one host that takes it. Both go once the held
# stack is one step that declares its containers.
HELD_HOST: Final = "khaleesi-wsl"
HELD_PIN_REASON: Final = (
    "a held stack declares no containers yet, and shared hosts refuse undeclared ones; the pin "
    "goes when a held stack is one step with declared containers"
)


@dataclass(frozen=True, slots=True)
class Sources:
    """Where a job's code and data come from: the tool's and the app's commits, both in the
    checkout's repository, and a repository holding the RG_data commit the seed needs."""

    checkout: Path
    tool_commit: str
    app_commit: str
    rg_data: tuple[Path, str] | None


def spec(
    walks: Sequence[Walk], sources: Sources, decides: str | None, on: str | None = None
) -> dict[str, object]:
    """One job for walks that share a seed: one stack, one seed, the walks one after another;
    a deploy check when it `decides` something (common). A walk with `connectors` pins the job to
    the host `on`, where the Codex sign-in lives, and checks the sign-in there first."""
    further = len(walks) - 1
    minutes = sum(walk.minutes for walk in walks)
    deadline = min(JOB_DEADLINE_MINUTES - WALK_MIN + minutes, MOST_HELD_MINUTES)
    with_agent = any(walk.connectors for walk in walks)
    if with_agent and on is None:
        message = (
            "a walk with `connectors` runs on the host where the fleet account's Codex is signed "
            "in: name it with --on"
        )
        raise SandboxError(message)
    argv = [
        "scripts/sandbox.py", "job",
        "--seed", walks[0].seed,
        "--app-commit", sources.app_commit,
        "--tool-commit", sources.tool_commit,
        "--deadline", str(deadline),
    ]  # fmt: skip
    for walk in walks:
        argv += ["--walk", walk.name, walk.text]
    name = walks[0].name if not further else f"{walks[0].name}-and-{further}"
    job = {
        "id": f"dmw-sandbox-{name}-{sources.app_commit[:8]}-{secrets.token_hex(2)}",
        **common(sources, decides, declare=True, on=on if with_agent else None),
        "est_min": EST_MIN - WALK_MIN + minutes,
        "steps": [step(argv)],
    }
    if with_agent:
        # The walks follow the probe on that host at once, not after the host's whole queue
        # (dmw-sandbox-real-agent-run-a-and-1-2a21d489-95df waited 36th of 37 for its step 2).
        job |= {
            "pin_reason": PIN_REASON,
            "hold_between_steps": True,
            "steps": [SIGN_IN_PROBE, step(argv)],
        }
    return job


def held_spec(  # noqa: PLR0913 - each is one of the held job's own facts
    seed: str,
    sources: Sources,
    port: int,
    control_port: int,
    *,
    minutes: int,
    decides: str | None = None,
) -> dict[str, object]:
    """A held stack's job (held.py): `up`, then `hold` for `minutes` on the forwarded `port`,
    ended early by a request on the forwarded `control_port`; a deploy check when it `decides`
    something, as a walk is (common). The job keeps its host between the two, so nothing takes
    the slot its databases hold. It declares no containers: the fleet removes a declared job's
    own containers when a step ends, and this one keeps its databases from `up` to `hold` (asked
    of the fleet owner, 31 Oct). So it names HELD_HOST, the host that takes undeclared ones."""
    shared = [
        "--seed", seed, "--app-commit", sources.app_commit, "--tool-commit", sources.tool_commit,
        "--port", str(port), "--control-port", str(control_port),
    ]  # fmt: skip
    up = ["scripts/sandbox.py", "job-up", *shared, "--deadline", str(JOB_DEADLINE_MINUTES)]
    hold = ["scripts/sandbox.py", "job-hold", *shared, "--deadline", str(minutes)]
    return {
        "id": f"dmw-sandbox-held-{sources.app_commit[:8]}-{secrets.token_hex(2)}",
        **common(sources, decides, declare=False, on=HELD_HOST),
        "pin_reason": HELD_PIN_REASON,
        "est_min": EST_MIN + minutes,
        "hold_between_steps": True,
        "steps": [step(up), step(hold)],
    }


def step(argv: list[str]) -> list[str]:
    return ["sh", "-c", fleet.LINUX_STEP, "sandbox", *argv]


def ranked(decides: str | None, reason: str, *, one_per_host: bool = False) -> dict[str, object]:
    """A sandbox-host job's kind and rank: KIND with `reason`, or, when it `decides` a deploy, a
    deploy check (DEPLOY_KIND, fleet.DEPLOY_CHECK_CLASS) that says what it decides. A job whose
    stack can't share its host (`one_per_host`) is in DEPLOY_KIND either way, which the fleet runs
    one per host (its slot `dmw-deploy`), and ranks as a builder when it decides nothing."""
    if decides is not None:
        return {
            "kind": DEPLOY_KIND,
            "priority_class": fleet.DEPLOY_CHECK_CLASS,
            "priority_reason": decides,
        }
    if one_per_host:
        return {"kind": DEPLOY_KIND, "purpose": BUILDER_PURPOSE, "priority_reason": reason}
    return {"kind": KIND, "priority_reason": reason}


def common(
    sources: Sources, decides: str | None, *, declare: bool, on: str | None = None
) -> dict[str, object]:
    """What every sandbox job declares: its kind and rank (ranked), priority, asks, the host
    it is pinned `on` if any, and its git input (shipped). With `declare`, it declares its stack's
    containers too."""
    source = {"git": sources.checkout.as_posix(), "rev": shipped(sources)}
    # The containers the stack starts, declared to the fleet (its F61) with their caps.
    containers = STACK_PROFILE.declared() if declare else []
    declared = (
        {"spec": fleet.DECLARED_CONTAINERS_SPEC, "containers": containers} if containers else {}
    )
    owner = fleet.owner()
    return {
        **declared,
        **({"owner": owner} if owner is not None else {}),
        "group": fleet.GROUP,
        **ranked(decides, PRIORITY_REASON),
        "priority": fleet.PRIORITY,
        "requires": {
            "os": "linux",
            "cores": CORES,
            "ram_gb": fleet.holding(RAM_GB, containers),
            **({"hosts": [on]} if on is not None else {}),
        },
        "inputs": [{"name": "checkout", "source": source}],
    }


def shipped(sources: Sources) -> str:
    """The one commit the job checks out: the tool's, carrying the app's commit and RG_data's,
    whose objects come from its repository on this PC first (checkout_commit)."""
    carried = [sources.app_commit]
    if sources.rg_data is not None:
        repository, rg_commit = sources.rg_data
        checkout_commit.borrowed(sources.checkout, repository, rg_commit)
        carried.append(rg_commit)
    return checkout_commit.carrier(sources.checkout, sources.tool_commit, carried)
