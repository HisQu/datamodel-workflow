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

import mongo_search

from .common import EXCHANGE_TESTS, GateError
from .phases import Scope
from .selection import held_modules, nested, reaches, shard_holding
from .shards import OWN_CONTAINER_TESTS, SHARDS, WEB_PACKAGE_TESTS

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .levels import Classification

UNIT_VARIABLE: Final = "GATE_UNIT_JSON"
UNIT_FORMAT: Final = "dmw-gate-unit/3"  # 3: the merge base its checks compare with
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
    PROOF = "proof"  # a package's named tests on the unchanged code, expected red (proof.py)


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
    ships_gta: bool = False  # the pinned GTA carried in its checkout, for hosts that can't read it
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
    # 31 Oct averaged 5.4 min. Since its leaves run side by side (gate-speed-runner, 7 Dec 2026),
    # they peak at 5.2 GB anonymous, 6.1-6.7 GB in all (dmw-gate-static-fbc41861-9a12c093 and
    # -bbd2bfa1-2723ebcd; one after another 3.0 GB): ram_gb 8, about 1.5 times the anonymous peak.
    "static": Lane(
        needs=frozenset(),
        ask=Ask(cores=4, ram_gb=8, est_min=8),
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
    # One shard of the server suite (SHARDS) against its own databases, no exchange stack, on the
    # focused profile. A shard in SHARD_ASKS asks what it says there; this ask is the others'.
    "server": Lane(
        needs=frozenset({Need.DOCKER}),
        ask=Ask(cores=4, ram_gb=4, est_min=7),
        stages=frozenset({Stage.SERVER_TESTS}),
        profile="focused",
        ships_gta=True,
    ),
    # The exchange test against its stack (QLever and NRESE) and a MongoDB. Measured at ccd657d89
    # (31 Oct 2026, the image built already): 0.8 min, 1.3 GB host rise. A host without the
    # pinned NRESE image builds it first, beyond est_min: 350 s and a 2.4 GB rise on GamerGrill
    # (dmw-gate-server-d5fc4f34-7e7c), which ram_gb covers.
    "exchange": Lane(
        needs=frozenset({Need.DOCKER}),
        ask=Ask(cores=2, ram_gb=3, est_min=2),
        stages=frozenset({Stage.SERVER_TESTS, Stage.EXCHANGE}),
        profile="focused",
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
    # The main pages headless on a fictional world, their own disposable MongoDB (the recipe's
    # `mongo_search.py run`, its default profile, which the lane declares) and the pinned browser.
    # ram_gb: the step's own cgroup peak, 1.6 to 2.0 GB in four runs (dmw-gate-visible-ids-
    # fae790cb-9457, -e653a91c-a24c, -fe91d922-9cfd, -faedd3be-fe09, 2-4 Nov 2026), times 1.5; the
    # declared containers come on top (fleet.holding). est_min: 50.5 s inside dmw-gate-5d6aadc9.
    "visible-ids": Lane(
        needs=frozenset({Need.DOCKER, Need.CHROMIUM}),
        ask=Ask(cores=2, ram_gb=3, est_min=6),
        stages=frozenset({Stage.VISIBLE_IDS}),
        profile=mongo_search.DEFAULT_PROFILE,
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
    # A proof of the connector's or the web app's tests alone (proof.py): their Node packages and
    # vitest on the named files, no database. Measured in dmw-gate-proof-0287fbde-7326e082 (7 Nov
    # 2026, office-pc, two connector files): the step's cgroup peak 2.4 GB (npm ci of the
    # connector), host rise 1.3 GB, 122 s started to ended; ram_gb and est_min that times 1.5.
    "proof": Lane(
        needs=frozenset(),
        ask=Ask(cores=2, ram_gb=4, est_min=3),
        stages=frozenset({Stage.PROOF}),
        ships_gta=True,
    ),
    # A proof that names server tests: they run beside the focused MongoDB stack, as the focused
    # lane's do, which may need it. Measured in dmw-gate-proof-db-527edf6c-6a316fa7 (7 Nov 2026,
    # office-pc, a server and a connector test): the step's cgroup peak 2.3 GB (npm ci of the
    # connector), mongod 0.54 and mongot 0.23 GB of their declared caps (fleet.holding adds
    # those), 116 s started to ended; ram_gb and est_min that times 1.5.
    "proof-db": Lane(
        needs=frozenset({Need.DOCKER}),
        ask=Ask(cores=2, ram_gb=4, est_min=3),
        stages=frozenset({Stage.PROOF, Stage.SERVER_TESTS}),
        profile="focused",
        ships_gta=True,
    ),
}
# Publicly selectable stage lanes; named static runs only STATIC, while the default
# builder's static lane retains its database-free tests. Other lanes run every stage
# their lane can: a full gate runs those its change selects, a builder's gate those its paths
# select at the tip, and `just gate --stages` those it names (QL-R9b-3 (a), 1 Nov 2026).
STAGE_LANES: Final = ("static", "exchange", "visible-ids", "packaged", "tray")
# Each shard's ask from its step's own cgroup (`Job memory`) in the merge gates of 23-29 Nov 2026,
# 60-74 runs a shard. ram_gb: the anonymous peak times about 1.5, since the page cache fills what
# the limit (ram_gb + 1) leaves: rest's total read 4.5-5.0 GB of 5.0. Peaks: api 3.2 GB
# (dmw-gate-server-api-f13dbeb3-db12fa3a), seeding 2.8 (-seeding-e66274ff-872e800d), threads 1.8
# and rest 4.2 (-threads- and -rest-7dbf9c6e-472716bb). est_min: the mean run, started to ended,
# times 1.5 (8.7, 6.0, 5.0, 18.8 min). The containers shard keeps the lane's: its tests' own
# containers run outside its cgroup, undeclared. After gate-speed (1 Dec 2026), from the two
# gates of its shards (dmw-gate-server-<shard>-45821726-47547ea5 and -4f76bade-a987ec79): library
# 1.5 GB anonymous peak, 6.2 and 13.2 min (two workers: one runs the install's chain, the other
# its modules' other tests); content 2.2 GB, 4.8 and 3.7 min; rest 4.5 GB, 6.3 min, since each
# worker builds the seeded library; seeding 2.7 GB, 1.5 and 3.7 min without the install. With all
# four upgrade tests (10 Dec 2026: -library-437d5bf3-2240d94d, -dbd21dc3-1816f0d1), library hit
# 3.9 GB anon (4.0/4.0 GB limit) in 28.8 min: ram_gb 6; est_min stays 15 pending a split shard.
SHARD_ASKS: Final[Mapping[str, Ask]] = {
    "api": Ask(cores=4, ram_gb=5, est_min=13),
    "seeding": Ask(cores=4, ram_gb=4, est_min=4),
    "threads": Ask(cores=4, ram_gb=3, est_min=8),
    "library": Ask(cores=2, ram_gb=6, est_min=15),
    "content": Ask(cores=4, ram_gb=4, est_min=7),
    "rest": Ask(cores=4, ram_gb=7, est_min=10),
}
# The longest lane's estimate: a gate's longer lanes start first (fleet.PRIORITY_CEILING).
LONGEST_RUN: Final = max(
    ask.est_min for ask in (*SHARD_ASKS.values(), *(lane.ask for lane in LANES.values()))
)


# The most test modules a builder's focused lane runs as one job; a larger selection runs as the
# merge gate's shards do. Measured in the focused lanes of 15 to 18 Nov 2026 (2 workers, 3 GB
# ask): up to 246 modules a job's own peak stayed at 1.8 GB and its tests within 11 min, so the
# ask holds 1.5 times the peak; 287 rose to 2.4 GB, and 291 to 412 to 3.0 to 4.0 GB of the 4 GB
# limit in 23 to 39 min, two of them losing MongoDB for minutes (dmw-gate-focused-2912df2b-18fb4ecf
# and -2cf46e46-f1354d34).
FOCUSED_MODULES: Final = 250


def declared_containers(unit: GateUnit) -> list[dict[str, str | float]] | None:
    """The containers a unit's job declares to the fleet (its F61), only where all of them are
    known: the visible-ids check, whose recipe starts one MongoDB stack; or a lane that needs
    Docker alone and runs the server tests without the exchange stack, whose selection reaches no
    test that starts containers of its own. Then its MongoDB stack's two, capped as the lane's
    profile says (mongo_search), the same values its `docker run` passes. Elsewhere none, and the
    fleet's rule for launches it can read stands. Ported from the fleet's F61 coder
    (4aec883c8..4f90b017d).

    A unit's selection is its named tests, or, naming none, the whole suite less its ignores: the
    rest shard ignores every other shard's paths, the own-container tests' too."""
    lane = LANES[unit.lane]
    if unit.stages == {Stage.VISIBLE_IDS}:
        return mongo_search.PROFILES[lane.profile].declared()
    if lane.needs != {Need.DOCKER} or unit.stages - {Stage.PROOF} != {Stage.SERVER_TESTS}:
        return None
    if selection_reaches(unit, OWN_CONTAINER_TESTS):
        return None
    return mongo_search.PROFILES[lane.profile].declared()


def needs_web_packages(unit: GateUnit) -> bool:
    """Whether a server-test unit's selection reaches a test of WEB_PACKAGE_TESTS."""
    return Stage.SERVER_TESTS in unit.stages and selection_reaches(unit, WEB_PACKAGE_TESTS)


def selection_reaches(unit: GateUnit, areas: Sequence[str]) -> bool:
    """Whether the unit's server tests may include one of `areas`: its named tests, or, naming
    none, the whole suite less its ignores."""
    # A proof names its tests from the repository root; the server's, as the others, under server/.
    tests = (
        tuple(test.removeprefix("server/") for test in unit.tests if test.startswith("server/"))
        if Stage.PROOF in unit.stages
        else unit.tests
    )
    if tests:
        return any(reaches(test, area) for test in tests for area in areas)
    return any(not any(reaches(ignored, area) for ignored in unit.ignores) for area in areas)


@dataclass(frozen=True, slots=True)
class Request:
    """The gate options as typed values, read from the command line once. No purpose: a
    builder's gate; build or merge: every lane the change selects. Named `tests` or `stages`
    (lanes of STAGE_LANES): only those; named stages with a purpose run as that purpose's gate
    (the gate-reattach brief (e), 7 Nov 2026)."""

    purpose: Purpose | None = None
    decides: str | None = None
    tests: tuple[str, ...] = ()
    stages: tuple[str, ...] = ()
    workers: int | None = None
    clean: bool = False

    def __post_init__(self) -> None:
        """What no commit changes is refused here, before git or the fleet is asked anything."""
        if self.tests and self.purpose is not None:
            message = (
                "--tests runs only the server tests it names; --purpose applies to full gates "
                "and to named --stages."
            )
            raise GateError(message)
        if unknown := [name for name in self.stages if name not in STAGE_LANES]:
            message = f"--stages names {', '.join(unknown)}; it takes {', '.join(STAGE_LANES)}."
            raise GateError(message)


@dataclass(frozen=True, slots=True)
class GateUnit:
    """What one run of the gate does: the full commit it gates, its lane and stages, and its
    options. A fleet job runs exactly this; `workers` None means half this host's CPUs. A shard
    of the server suite names itself and carries its paths: `tests` to run, or for the `rest`
    shard the other shards' folders to `ignore`. `base` is its merge base with the integration
    branch, which its checks compare with (tracked_files); None when the gate has none."""

    revision: str
    lane: str
    stages: frozenset[Stage]
    tests: tuple[str, ...] = ()
    workers: int | None = None
    purpose: Purpose | None = None
    decides: str | None = None
    clean: bool = False
    shard: str = ""
    ignores: tuple[str, ...] = ()
    base: str | None = None

    @property
    def label(self) -> str:
        """The lane, and the shard when it is one: what job ids and verdicts name. A unit running
        only part of a shard (a builder's selection split by shard) is `focused-<shard>`, so
        `<lane>-<shard>` names one selection, the whole shard, in every purpose (#303, 20 Dec
        2026: a builder's "seeding passed" on 175 tests read as the merge gate's 463)."""
        if not self.shard:
            return self.lane
        return f"{self.lane if self.tests == SHARDS.get(self.shard) else 'focused'}-{self.shard}"

    def __post_init__(self) -> None:
        if not FULL_COMMIT.fullmatch(self.revision):
            message = f"a gate unit gates a full commit, not {self.revision!r}"
            raise GateError(message)
        if (lane := LANES.get(self.lane)) is None or not self.stages <= lane.stages:
            message = f"lane {self.lane!r} can't run {sorted(self.stages)}"
            raise GateError(message)

    @property
    def scope(self) -> Scope:
        if Stage.PROOF in self.stages:
            return Scope.PROOF
        if Stage.STATIC in self.stages:
            return Scope.STATIC_ONLY
        if self.shard:
            return Scope.SHARD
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
            "shard": self.shard,
            "ignores": list(self.ignores),
            "base": self.base,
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
                shard=str(unit["shard"]),
                ignores=tuple(str(path) for path in unit["ignores"]),
                base=None if unit["base"] is None else str(unit["base"]),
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
    integration ref: fail closed), every lane the change can need, the server suite as its
    shards; with named tests or stages, only those."""

    def unit(
        lane: str,
        stages: set[Stage],
        tests: tuple[str, ...] = (),
        *,
        shard: str = "",
        ignores: tuple[str, ...] = (),
    ) -> GateUnit:
        return GateUnit(
            revision=revision,
            lane=lane,
            stages=frozenset(stages),
            tests=tests,
            workers=request.workers,
            purpose=request.purpose,
            decides=request.decides,
            clean=request.clean,
            shard=shard,
            ignores=ignores,
        )

    def stage_lane(name: str) -> GateUnit:
        """A lane of STAGE_LANES: the exchange lane runs the tests its stack serves."""
        stages = {Stage.STATIC} if name == "static" else set(LANES[name].stages)
        return unit(name, stages, EXCHANGE_TESTS if name == "exchange" else ())

    if request.tests or request.stages:
        named = [unit("focused", {Stage.SERVER_TESTS}, request.tests)] if request.tests else []
        return (*named, *(stage_lane(name) for name in request.stages))
    if request.purpose is not None or found is None:
        # The shards run the database-free tests too: the static lane leaves them out.
        declared = tuple(folder for folders in SHARDS.values() for folder in folders)
        units = [
            unit("static", {Stage.STATIC}),
            *(
                unit(
                    "server",
                    {Stage.SERVER_TESTS},
                    folders,
                    shard=name,
                    ignores=nested(name, folders, SHARDS) if folders else declared,
                )
                for name, folders in SHARDS.items()
            ),
            stage_lane("exchange"),
            stage_lane("visible-ids"),
        ]
        if found is None or found.packaged_in_full_gate:
            units.append(stage_lane("packaged"))
        if found is None or found.tray_in_full_gate:
            units.append(stage_lane("tray"))
        return tuple(units)
    # The exchange tests run beside their stack, in the exchange lane: pytest collects a file
    # named on its line despite an --ignore, so a lane without the stack would skip it and fail.
    exchange_tests = [test for test in found.focused_tests if test.startswith(EXCHANGE_TESTS)]
    named_exchange = {"exchange"} if exchange_tests else set()
    at_tip = {str(tag) for tag in found.stages_at_tip} | named_exchange
    units = [unit("static", {Stage.STATIC, Stage.DB_FREE_TESTS})]
    focused = tuple(test for test in found.focused_tests if test not in exchange_tests)
    if held_modules(focused, found.server_tests) > FOCUSED_MODULES:
        # As the merge gate's shards run: each selected path in the job of the shard holding it,
        # and another shard's path inside a selected folder in that shard's job, not the folder's.
        # A builder's split keeps `fail: continue` (fleet_set.py), so one round names every
        # shard's failures under one verdict: the orchestrator's exception, 18 Nov 2026.
        parts: dict[str, list[str]] = {}
        for test in focused:
            parts.setdefault(shard_holding(test, SHARDS), []).append(test)
        for name, paths in list(parts.items()):
            for inner in nested(name, paths, SHARDS):
                if inner not in (moved := parts.setdefault(shard_holding(inner, SHARDS), [])):
                    moved.append(inner)
        units += [
            unit("server", {Stage.SERVER_TESTS}, tuple(p), shard=s, ignores=nested(s, p, SHARDS))
            for s, p in parts.items()
        ]
    elif focused:
        units.append(unit("focused", {Stage.SERVER_TESTS}, focused))
    for tag, name in (("exchange", "exchange"), ("packaged-narrow", "packaged"), ("tray", "tray")):
        if tag in at_tip:
            units.append(stage_lane(name))
    return tuple(units)
