"""What a gate runs and where each part may run, decided once, in the checkout that holds the
change's history (S8, signed off 31 Oct 2026). The submitting side resolves the commit and plans
one `GateUnit` per lane the change needs; each lane is its own fleet job, which receives its unit
in its environment and never decides again (GR-1). A lane names what its host needs; fleet.py
turns that into a job kind. This module holds the unit's only codec."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from .common import EXCHANGE_TEST, GateError
from .phases import Scope

if TYPE_CHECKING:
    from .levels import Classification

UNIT_VARIABLE: Final = "GATE_UNIT_JSON"
UNIT_FORMAT: Final = "dmw-gate-unit/1"
# A job's runner is the gated commit's gate, merged onto origin/v2; one that can't read what it
# was given was planned by another (QL-3's and QL-12's jobs, 31 Oct 2026), and says the fix.
OLDER_SUBMITTER: Final = (
    "the `just gate` that planned this job is not the gated commit's. Merge origin/v2 into the "
    "branch and run `just gate` again."
)
FULL_COMMIT: Final = re.compile(r"[0-9a-f]{40}")


class Purpose(StrEnum):
    BUILD = "build"
    MERGE = "merge"


class Stage(StrEnum):
    """A part of the gate. A unit names those of its lane it runs."""

    STATIC = "static-checks"
    DB_FREE_TESTS = "db-free-tests"  # the static leaf check-server-tests, without a database
    SERVER_TESTS = "server-tests"  # against the databases
    EXCHANGE = "exchange"
    PACKAGED = "packaged-install"
    VISIBLE_IDS = "check-visible-ids"
    TRAY = "check-tray"


class Need(StrEnum):
    """What a lane asks of its host; fleet.KINDS turns a set of them into a job kind."""

    DOCKER = "docker"
    DOCKER_PRIVILEGED = "docker-privileged"
    CHROMIUM = "chromium"
    WINDOWS_RUST = "windows-rust"  # Windows with Rust's stable toolchain and node, for the tray


@dataclass(frozen=True, slots=True)
class Ask:
    cores: int
    ram_gb: int
    est_min: int


@dataclass(frozen=True, slots=True)
class Lane:
    """One fleet job of a gate: what its host needs, what it asks of that host, what it can run."""

    needs: frozenset[Need]
    ask: Ask
    stages: frozenset[Stage]
    stall_after_min: int | None = None  # minutes without progress before the fleet says stalled
    profile: str = "full-suite"  # its MongoDB stack, scripts/mongo_search.py PROFILES
    linux: bool = True
    ships_gta: bool = False  # the pinned GTA as a second git input, for hosts that can't read it
    node: bool = False  # its checks need the connector's and the web app's Node packages


# How each ask was set: ram_gb is the measured peak rise of the host's used memory during a gate
# (WSL and Docker included; every fleet run prints it, `Host memory during the gate`), plus the
# host's eviction floor and a sampling margin; est_min is the measured average run, started to
# ended, times 1.5 (the fleet owner's journal, 31 Oct 2026: overseer and reservations read it).
# Until a lane has a measurement, its ask stays the unmeasured first guess and says so.
LANES: Final = {
    # The checks that need no database. Measured in dmw-gate-linux-8175497d-0afe (31 Oct 2026,
    # every static leaf and 2,765 database-free server tests): 4.4 GB peak rise, 5.6 min; ram_gb 5
    # since 29 Oct (the fleet owner's sizing of the same checks). est_min: 70 runs of the night of
    # 31 Oct averaged 5.4 min.
    "static": Lane(
        needs=frozenset(),
        ask=Ask(cores=4, ram_gb=5, est_min=8),
        stages=frozenset({Stage.STATIC, Stage.DB_FREE_TESTS}),
        ships_gta=True,
        node=True,
    ),
    # The server tests a change mirrors or a builder names, on the focused MongoDB profile (1 GiB
    # per container), no exchange stack. ram_gb: 1.6 GB on the focused profile in
    # dmw-gate-docker-pytest-fbc8a0ce-b745 and 1.5 GB in dmw-gate-docker-pytest-2c3a7723-a6b3
    # (31 Oct 2026, 294 tests); the containers' caps, 2 GiB together, are what they may grow to,
    # which the ask covers: 3. est_min: 12 runs of the night of 31 Oct averaged 2.9 min.
    "focused": Lane(
        needs=frozenset({Need.DOCKER}),
        ask=Ask(cores=2, ram_gb=3, est_min=5),
        stages=frozenset({Stage.SERVER_TESTS}),
        profile="focused",
        ships_gta=True,
    ),
    # The whole server suite against the databases and the exchange stack. Unmeasured as a lane
    # of its own: ram_gb and est_min are the whole Linux gate's (8.7 GB peak rise in
    # dmw-gate-khaleesi-proof-cf27844b-09f7, plus a fifth: 11; 16.0 min with the packaged stage),
    # which held these tests and more; its containers' caps, 8 GiB, fit within it.
    "server": Lane(
        needs=frozenset({Need.DOCKER}),
        ask=Ask(cores=8, ram_gb=11, est_min=15),
        stages=frozenset({Stage.SERVER_TESTS, Stage.EXCHANGE}),
        stall_after_min=30,
        ships_gta=True,
    ),
    # Build, install, pair and run a library Python tool in a privileged container. PK-0 proof
    # (29 Oct 2026): 216 s, release build 3 GiB cgroup peak, then install-stack peaks totalling
    # 1.39 GiB; 5 GB covers the larger peak plus over a third; est_min the measured run plus two
    # minutes for cold Docker layers and network variation, as an addition to a gate before.
    "packaged": Lane(
        needs=frozenset({Need.DOCKER, Need.DOCKER_PRIVILEGED}),
        ask=Ask(cores=4, ram_gb=5, est_min=6),
        stages=frozenset({Stage.PACKAGED}),
        ships_gta=True,
    ),
    # The main pages headless on a fictional world, their own disposable MongoDB and the pinned
    # browser. Unmeasured as a lane: 50.5 s inside dmw-gate-5d6aadc9 (30 Oct 2026); first guess.
    "visible-ids": Lane(
        needs=frozenset({Need.DOCKER, Need.CHROMIUM}),
        ask=Ask(cores=2, ram_gb=4, est_min=6),
        stages=frozenset({Stage.VISIBLE_IDS}),
        ships_gta=True,
        node=True,
    ),
    # The connector's tray (Rust, ADR-0036): tests and lints on Windows. ram_gb: unmeasured, a
    # first guess within the 8 cores and 16 GB the fleet caps a Windows host's fleet work at
    # while its owner is at it. est_min: the fleet owner measured 1-2 min (31 Oct 2026), with
    # the shared Cargo target warm.
    "tray": Lane(
        needs=frozenset({Need.WINDOWS_RUST}),
        ask=Ask(cores=4, ram_gb=6, est_min=3),
        stages=frozenset({Stage.TRAY}),
        linux=False,
    ),
}


@dataclass(frozen=True, slots=True)
class Request:
    """The gate options as typed values, read from the command line once. No purpose: a
    builder's gate; build or merge: every lane the change selects."""

    purpose: Purpose | None = None
    decides: str | None = None
    tests: tuple[str, ...] = ()
    workers: int | None = None
    clean: bool = False

    def __post_init__(self) -> None:
        """What no commit changes is refused here, before git or the fleet is asked anything."""
        if self.tests and self.purpose is not None:
            message = (
                "--tests runs only the server tests it names; --purpose applies to full gates."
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
        if Stage.STATIC in self.stages:
            return Scope.STATIC_ONLY
        if self.tests:
            return Scope.SELECTED_SERVER
        for stage, scope in (
            (Stage.PACKAGED, Scope.PACKAGED),
            (Stage.VISIBLE_IDS, Scope.VISIBLE_IDS),
            (Stage.TRAY, Scope.TRAY),
        ):
            if stage in self.stages:
                return scope
        return Scope.FULL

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
            if (found := unit.pop("format")) != UNIT_FORMAT:
                # Another gate planned it: the submitting checkout's and the gated commit's differ.
                raise ValueError(f"{found!r}, not {UNIT_FORMAT}: {OLDER_SUBMITTER}")  # noqa: EM102, TRY301 - caught below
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
            message = f"this fleet job has no gate unit in {UNIT_VARIABLE}: {OLDER_SUBMITTER}"
            raise GateError(message)
        return cls.from_json(text)


def units_for(
    request: Request, revision: str, found: Classification | None
) -> tuple[GateUnit, ...]:
    """The units `request` runs at `revision`, one for each lane, from the change's
    classification in the submitting checkout. A builder: the static check, the tests the change
    mirrors, and the stages its paths select; with a purpose, or without a classification (no
    integration ref: fail closed), every lane the change can need."""

    def unit(lane: str, stages: set[Stage], tests: tuple[str, ...] = ()) -> GateUnit:
        return GateUnit(
            revision=revision,
            lane=lane,
            stages=frozenset(stages),
            tests=tests,
            workers=request.workers,
            purpose=request.purpose,
            decides=request.decides,
            clean=request.clean,
        )

    if request.tests:
        return (unit("focused", {Stage.SERVER_TESTS}, request.tests),)
    if request.purpose is not None or found is None:
        # The server lane runs the database-free tests too: the static lane leaves them out.
        units = [
            unit("static", {Stage.STATIC}),
            unit("server", {Stage.SERVER_TESTS, Stage.EXCHANGE}),
            unit("visible-ids", {Stage.VISIBLE_IDS}),
        ]
        if found is None or found.packaged_in_full_gate:
            units.append(unit("packaged", {Stage.PACKAGED}))
        if found is None or found.tray_in_full_gate:
            units.append(unit("tray", {Stage.TRAY}))
        return tuple(units)
    at_tip = {str(tag) for tag in found.stages_at_tip}
    units = [unit("static", {Stage.STATIC, Stage.DB_FREE_TESTS})]
    if found.focused_tests:
        units.append(unit("focused", {Stage.SERVER_TESTS}, found.focused_tests))
    if "exchange" in at_tip:
        units.append(unit("server", {Stage.SERVER_TESTS, Stage.EXCHANGE}, (EXCHANGE_TEST,)))
    if "packaged-narrow" in at_tip:
        units.append(unit("packaged", {Stage.PACKAGED}))
    if "tray" in at_tip:
        units.append(unit("tray", {Stage.TRAY}))
    return tuple(units)
