"""What one gate runs and where it may run, decided once, in the checkout that holds the change's
history (S8 slice 1, signed off 31 Oct 2026). The submitting side resolves the commit and the
stages; a fleet job receives them as one `GateUnit` in its environment and never decides again,
so a snapshot without the integration ref can't select another stage (GR-1). A lane names what
its host needs; fleet.py turns that into a job kind. This module holds the unit's only codec."""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from .common import GateError
from .phases import Scope

if TYPE_CHECKING:
    from .levels import Classification

UNIT_VARIABLE: Final = "GATE_UNIT_JSON"
UNIT_FORMAT: Final = "dmw-gate-unit/1"
FULL_COMMIT: Final = re.compile(r"[0-9a-f]{40}")


class Purpose(StrEnum):
    BUILD = "build"
    MERGE = "merge"


class Stage(StrEnum):
    """A part of the gate. A lane runs those its unit names, in local_run's order."""

    PACKAGED = "packaged-install"
    TRAY = "check-tray"
    VISIBLE_IDS = "check-visible-ids"
    STATIC = "static-checks"
    SERVER_TESTS = "server-tests"
    EXCHANGE = "exchange"


class Need(StrEnum):
    """What a lane asks of its host; fleet.KINDS turns a set of them into a job kind."""

    DOCKER = "docker"
    DOCKER_PRIVILEGED = "docker-privileged"
    CHROMIUM = "chromium"
    LOCAL_STACK = "local-stack"  # this PC's checkouts, Docker stack and Windows toolchain


WHOLE_GATE: Final = frozenset(Stage)


@dataclass(frozen=True, slots=True)
class Ask:
    cores: int
    ram_gb: int
    est_min: int


@dataclass(frozen=True, slots=True)
class Lane:
    """Where a gate may run, by what its host needs, and what it asks of that host."""

    where: str
    needs: frozenset[Need]
    ask: Ask
    stages: frozenset[Stage]  # what this lane can run
    stall_after_min: int | None = None  # minutes without progress before the fleet says stalled
    profile: str = "full-suite"  # its MongoDB stack, scripts/mongo_search.py PROFILES
    linux: bool = True
    ships_gta: bool = False  # the pinned GTA as a second git input, for hosts that can't read it
    focused: bool = False  # runs only the server tests the caller names

    @property
    def whole(self) -> bool:
        """It runs the whole gate, so a fleet job of it says its purpose."""
        return {Stage.STATIC, Stage.SERVER_TESTS} <= self.stages

    def needs_for(self, stages: frozenset[Stage]) -> frozenset[Need]:
        """The packaged stage builds and installs a release in a privileged container on Linux;
        a lane on this PC's local stack is placed by that stack, whatever its Docker allows (a
        job-level `has` would replace the kind's host pin)."""
        privileged = self.linux and Stage.PACKAGED in stages and Need.LOCAL_STACK not in self.needs
        return self.needs | ({Need.DOCKER_PRIVILEGED} if privileged else set())

    def ask_for(self, stages: frozenset[Stage]) -> Ask:
        """With the packaged stage, at least 5 GB and six minutes more. PK-0 proof on this PC
        (29 Oct 2026): 216 s, release build 3 GiB cgroup peak, then install-stack peaks totaling
        1.39 GiB; 5 GB covers the larger peak plus over a third, and six minutes leave two beyond
        the measured run for cold Docker layers and network variation."""
        if Stage.PACKAGED not in stages:
            return self.ask
        return Ask(self.ask.cores, max(self.ask.ram_gb, 5), self.ask.est_min + 6)


# How each ask was set: ram_gb is the measured peak rise of the host's used memory during a gate
# (WSL and Docker included; every fleet run prints it, `Host memory during the gate`), plus the
# host's eviction floor and a sampling margin; est_min is the measured run time plus a margin.
# Until a lane has a measurement, its ask stays the unmeasured first guess and says so.
LANES: Final = {
    # Only this PC has the capability dmw.gate-local requires; it is the host `just gate` runs on.
    # est_min: 20.8-24.7 min without the packaged stage on 29 Oct 2026 (dmw-gate-this-pc-
    # fe42893d-88d8, 061b3315-089d, 814c5062-0642): 25 min. ram_gb, provisional: 8.1 GB peak rise
    # in the full gate at 6209f1491 (dmw-gate-4b385287, 29 Oct 2026) and 8.0 GB at 067f607e5, as
    # 8.4 and 8.0 GB on 27 Oct (dmw-gate-this-pc-36698b18-acad, dmw-gate-this-pc-44f404b7-f0c2);
    # plus this PC's 4 GB eviction floor, plus about a fifth of the peak for spikes: 14.
    "this-pc": Lane(
        where="this PC",
        needs=frozenset({Need.LOCAL_STACK}),
        ask=Ask(cores=8, ram_gb=14, est_min=25),
        stages=WHOLE_GATE,
        linux=sys.platform != "win32",
    ),
    # BV-7/F45. ram_gb: 8.7 GB peak rise in the proof (dmw-gate-khaleesi-proof-cf27844b-09f7,
    # without the exchange stack) and 7.8 GB with the one-time NRESE build (dmw-gate-linux-full-
    # e4e189f4-b82d); plus its host's eviction floor, 0, plus a fifth: 11 (the fleet owner, 30 Oct).
    # est_min: 16.0 min measured with the packaged stage and the NRESE build. The browser check
    # needs Chromium's system libraries. The tray builds only on Windows.
    "linux-full": Lane(
        where="a Linux test host with Docker",
        needs=frozenset({Need.DOCKER, Need.CHROMIUM}),
        ask=Ask(cores=8, ram_gb=11, est_min=15),
        stages=WHOLE_GATE - {Stage.TRAY},
        stall_after_min=30,
        ships_gta=True,
    ),
    # The checks that need no database. Measured in dmw-gate-linux-7b8dc735-0d5d (27 Oct 2026, a
    # warm host-cache snapshot): 2.1 GB peak rise, 4.4 min; ram_gb about doubled,
    # since a cold first run (`npm ci`) went unsampled and a Linux step's slice cap is hard, then
    # 4 to 5 on 29 Oct (the fleet owner's sizing of the same checks); est_min 4.4 plus a third.
    "linux": Lane(
        where="a Linux test host, database-free checks only",
        needs=frozenset(),
        ask=Ask(cores=4, ram_gb=5, est_min=6),
        stages=frozenset({Stage.STATIC}),
        ships_gta=True,
    ),
    # The server tests a builder names, on the focused MongoDB profile (1 GiB per container) and
    # no exchange stack; Docker alone, so any host with swept Docker takes it (dmw.gate-full's
    # chromium-deps held these jobs to one host). ram_gb: 1.2 GB host peak in the proof dmw-gate-
    # docker-pytest-8d147236-39c5 (30 Oct 2026, two workers, the full-suite profile) and 1.6 GB on
    # the focused profile in dmw-gate-docker-pytest-fbc8a0ce-b745 (31 Oct 2026, 294 tests: mongod
    # 0.96 GB of its 1 GiB, mongot 0.55 GB); the containers' caps, 2 GiB together, are what they
    # may grow to, which the ask covers: 3. est_min: unmeasured for larger selections; that proof
    # ran 1.3 min.
    "docker-pytest": Lane(
        where="a Linux host with Docker, only the server tests named by --tests",
        needs=frozenset({Need.DOCKER}),
        ask=Ask(cores=2, ram_gb=3, est_min=15),
        stages=frozenset({Stage.SERVER_TESTS}),
        profile="focused",
        ships_gta=True,
        focused=True,
    ),
}


@dataclass(frozen=True, slots=True)
class Request:
    """The gate options as typed values, read from the command line once."""

    lane: str
    purpose: Purpose | None = None
    decides: str | None = None
    tests: tuple[str, ...] = ()
    only_mongo: bool = False
    workers: int | None = None
    clean: bool = False

    def __post_init__(self) -> None:
        """What no commit changes is refused here, before git or the fleet is asked anything."""
        lane = LANES[self.lane]
        if lane.focused and not self.tests:
            message = f"--on {self.lane} runs the server tests you name: add --tests PATH ..."
            raise GateError(message)
        if lane.stages == {Stage.STATIC} and self.tests:
            runners = " or ".join(f"--on {name}" for name, each in LANES.items() if each.focused)
            message = (
                "--tests names server tests, and this gate runs only the database-free checks "
                f"(--on {self.lane}). Run them with {runners} --tests PATH ..."
            )
            raise GateError(message)


@dataclass(frozen=True, slots=True)
class GateUnit:
    """What one run of the gate does: the full commit it gates, its lane and stages, and its
    options. A fleet job runs exactly this; `workers` None means half this host's CPUs."""

    revision: str
    lane: str
    stages: frozenset[Stage]
    tests: tuple[str, ...] = ()
    workers: int | None = None
    purpose: Purpose | None = None
    decides: str | None = None
    clean: bool = False

    def __post_init__(self) -> None:
        if not FULL_COMMIT.fullmatch(self.revision):
            message = f"a gate unit gates a full commit, not {self.revision!r}"
            raise GateError(message)
        if (lane := LANES.get(self.lane)) is None or not self.stages <= lane.stages:
            message = f"lane {self.lane!r} can't run {sorted(self.stages)}"
            raise GateError(message)

    @property
    def scope(self) -> Scope:
        if self.stages == {Stage.STATIC}:
            return Scope.STATIC_ONLY
        if self.tests:
            return Scope.SELECTED_SERVER
        return Scope.FULL if Stage.EXCHANGE in self.stages else Scope.WITHOUT_EXCHANGE

    def to_json(self) -> str:
        unit = {
            "format": UNIT_FORMAT,
            "revision": self.revision,
            "lane": self.lane,
            "stages": sorted(self.stages),
            "tests": list(self.tests),
            "workers": self.workers,
            "purpose": self.purpose,
            "decides": self.decides,
            "clean": self.clean,
        }
        # The gate runs on bare Python, without the server's dmw.kernel.json_forms (Q-133).
        return json.dumps(unit, separators=(",", ":"))  # noqa: TID251

    @classmethod
    def from_json(cls, text: str) -> GateUnit:
        """The unit a fleet job was given; anything else fails closed, never re-planned."""
        try:
            unit = json.loads(text)
            if unit.pop("format") != UNIT_FORMAT:
                raise ValueError(f"not {UNIT_FORMAT}")  # noqa: EM102, TRY301 - caught below
            workers = unit["workers"]
            if workers is not None and (not isinstance(workers, int) or workers < 1):
                raise ValueError(f"workers {workers!r}")  # noqa: EM102, TRY301 - caught below
            return cls(
                revision=str(unit["revision"]),
                lane=str(unit["lane"]),
                stages=frozenset(Stage(stage) for stage in unit["stages"]),
                tests=tuple(str(test) for test in unit["tests"]),
                workers=workers,
                purpose=None if unit["purpose"] is None else Purpose(unit["purpose"]),
                decides=None if unit["decides"] is None else str(unit["decides"]),
                clean=unit["clean"] is True,
            )
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            message = f"the fleet job's gate unit doesn't read ({error}): {text[:200]!r}"
            raise GateError(message) from error

    @classmethod
    def from_environment(cls) -> GateUnit:
        """Inside a fleet job: its unit, taken out of the environment so no child inherits it."""
        text = os.environ.pop(UNIT_VARIABLE, None)
        if text is None:
            message = f"a fleet job's gate needs its unit in {UNIT_VARIABLE}, which fleet.job sets."
            raise GateError(message)
        return cls.from_json(text)


def unit_for(request: Request, revision: str, found: Classification | None) -> GateUnit:
    """The stages `request` runs at `revision`, from the change's classification in the
    submitting checkout; without one (no integration ref), the scoped stages run (fail closed)."""
    lane = LANES[request.lane]
    if lane.stages == {Stage.STATIC}:
        stages = lane.stages
    elif request.tests:
        stages = frozenset({Stage.SERVER_TESTS, Stage.EXCHANGE}) & lane.stages
    else:
        stages = WHOLE_GATE - {Stage.PACKAGED, Stage.TRAY}
        if found is None or found.packaged_in_full_gate:
            stages |= {Stage.PACKAGED}
        if found is None or found.tray_in_full_gate:
            if lane.linux:
                message = (
                    "the tray stage builds the Windows tray: run this gate on Windows "
                    "(--on this-pc)."
                )
                raise GateError(message)
            stages |= {Stage.TRAY}
    if request.only_mongo or lane.focused:
        stages -= {Stage.EXCHANGE}
    return GateUnit(
        revision=revision,
        lane=request.lane,
        stages=stages,
        tests=request.tests,
        workers=request.workers,
        purpose=request.purpose,
        decides=request.decides,
        clean=request.clean,
    )
