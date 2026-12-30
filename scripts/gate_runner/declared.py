"""The containers a unit's job declares to the fleet (its F61), each with the limits it starts with.

A host the fleet keeps under an envelope takes a Docker job only with every container declared, and
stops a step in which it sees another: its lane then ends failed, never passed. It looks every two
seconds, so a container that lives for less can escape it. Whoever starts a container owns its
limits, and this module only gathers them: the MongoDB stack's from its profile
(mongo_search), a test's own beside its path (shards.OWN_CONTAINER_TESTS), the exchange stack's from
the constants its Compose override writes (common). Ported from the fleet's F61 coder
(4aec883c8..4f90b017d)."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

import mongo_search

from .common import CPU_LIMIT, EXCHANGE_SERVICES, MEMORY_LIMIT, NRESE_COPY
from .plan import LANES, Need, Stage, selection_reaches
from .shards import OWN_CONTAINER_TESTS

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .common import Container
    from .plan import GateUnit

EXCHANGE_CONTAINERS: Final[tuple[Container, ...]] = (
    *(
        {"name": name, "memory_gb": float(MEMORY_LIMIT.removesuffix("g")), "cpus": float(CPU_LIMIT)}
        for name in EXCHANGE_SERVICES
    ),
    NRESE_COPY,
)
# How the fleet ends a step whose declared containers it couldn't check, its host's Docker giving no
# answer in time (TR-339, 30 Dec 2026: fourteen jobs in one morning), and how often such a job runs
# again. `docker run` gives 125 for its own errors too, which are then tried again as well.
DOCKER_SILENT: Final = "exit:125"
TRIES_AGAIN: Final = 2


def declared_containers(unit: GateUnit) -> list[Container] | None:
    """What the unit's job declares, only where all its containers are known: the visible-ids
    check, whose recipe starts one MongoDB stack; or a lane that runs server tests against its
    MongoDB stack, with the containers of each test file its selection reaches, and the exchange
    stack when it runs that. None for the packaged lane, whose privileged container no declaration
    covers, and for a lane without Docker.

    A unit's selection is its named tests, or, naming none, the whole suite less its ignores: the
    rest shard ignores every other shard's paths, the own-container tests' too."""
    lane = LANES[unit.lane]
    stack = mongo_search.PROFILES[lane.profile].declared()
    if unit.stages == {Stage.VISIBLE_IDS}:
        return stack
    tested = unit.stages - {Stage.PROOF, Stage.EXCHANGE}
    if Need.DOCKER not in lane.needs or tested != {Stage.SERVER_TESTS}:
        return None
    for test, containers in OWN_CONTAINER_TESTS.items():
        if selection_reaches(unit, (test,)):
            stack += containers
    return [*stack, *(EXCHANGE_CONTAINERS if Stage.EXCHANGE in unit.stages else ())]


def tried_again(spec: Mapping[str, object], takers: Sequence[str]) -> dict[str, object]:
    """`spec`, and, when it declares containers, what the fleet does once DOCKER_SILENT ends it: the
    job runs on another host when several `takers` can take it, else on its only one again, since
    the fleet fails a job that has no host left. It waits as pending meanwhile, never failed, so
    its set goes on. The one place that says so, for every job DMW submits (avoided_hosts.py)."""
    if not spec.get("containers"):
        return dict(spec)
    action = "other-host" if len(takers) > 1 else "retry"
    return {**spec, "on_failure": [{"when": DOCKER_SILENT, "action": action, "max": TRIES_AGAIN}]}


def holding(ram_gb: int, containers: Sequence[Container]) -> int:
    """A job's ram_gb with its declared containers' memory in it. The fleet takes declared
    containers off the step's limit (ask plus a tenth, at least 1 GB), so the ask holds them too
    and the step keeps the limit its own peak was sized for. The gate and the sandbox ask so."""
    return ram_gb + math.ceil(sum(float(each["memory_gb"]) for each in containers))


def cores_with(cores: int, containers: Sequence[Container] | None) -> int:
    """A lane's cores, at least its containers' limits together: the fleet asks for that."""
    return max(cores, math.ceil(sum(float(each["cpus"]) for each in containers or ())))
