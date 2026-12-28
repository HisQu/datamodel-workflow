"""What a gate runs and where (scripts/gate_runner/plan.py, fleet.py): the units a builder's
gate, a full gate and an unclassified one plan, one for each lane; each lane as the fleet job
that runs it, one kind for each set of needs, the unit in the job's environment and nothing as
option text, an ask that covers the lane's containers; and a unit that doesn't read failing the
job closed (S8 slices 1 and 2, 31 Oct 2026)."""

from __future__ import annotations

import importlib
import json
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.gate_support import FICTIONAL_COMMIT, REPOSITORY, found, gate_unit, lanes

if TYPE_CHECKING:
    from types import ModuleType, SimpleNamespace


# The fleet's owner set DMW's band: at or below 550, after OWL-RS's work (26 Oct 2026).
DMW_PRIORITY_CEILING: Final = 550
plan: ModuleType = importlib.import_module("gate_runner.plan")
levels: ModuleType = importlib.import_module("gate_runner.levels")
common: ModuleType = importlib.import_module("gate_runner.common")
mongo_search: ModuleType = importlib.import_module("mongo_search")
EXCHANGE_TEST: Final = common.EXCHANGE_TEST
EXCHANGE_TESTS: Final = common.EXCHANGE_TESTS
# The server tests that start containers of their own beside the MongoDB stack, as the rest
# shard's runs show them (dmw-gate-server-rest-fae790cb-b2c2, 4 Nov 2026): the F144 proof's
# mongod and the backup proof's one-shot containers.
OWN_CONTAINER_TESTS: Final = (
    "tests/setup/test_deploy_setup.py",
    "tests/setup/test_disposable_mongo.py",
)


# Spec: the signed-off shape (S8 sketch, 31 Oct 2026): a builder's gate runs the static check
# (the database-free server tests included), the server tests the change mirrors on the focused
# profile, and each stage the change's paths select at the tip, each a lane of its own.
@pytest.mark.parametrize(
    ("change", "added"),
    [
        (found(), []),
        (
            found(focused=("tests/a/test_b.py",)),
            [("focused", {"server-tests"}, ("tests/a/test_b.py",))],
        ),
        (found({"exchange"}), [("exchange", {"server-tests", "exchange"}, EXCHANGE_TESTS)]),
        # A mirrored exchange test runs in the exchange lane alone (gate-speed, Sol r1 P4).
        (
            found(focused=("tests/a/test_b.py", EXCHANGE_TEST)),
            [
                ("focused", {"server-tests"}, ("tests/a/test_b.py",)),
                ("exchange", {"server-tests", "exchange"}, EXCHANGE_TESTS),
            ],
        ),
        # So does a mirrored NRESE test: it needs the stack's NRESE (#303).
        (
            found(focused=("tests/a/test_b.py", "tests/data/nrese/test_nrese_contracts.py")),
            [
                ("focused", {"server-tests"}, ("tests/a/test_b.py",)),
                ("exchange", {"server-tests", "exchange"}, EXCHANGE_TESTS),
            ],
        ),
        (found({"packaged-narrow"}), [("packaged", {"packaged-install"}, ())]),
        (found({"tray"}), [("tray", {"check-tray"}, ())]),
    ],
)
def test_a_builders_gate_runs_the_static_lane_and_what_the_change_selects(
    change: SimpleNamespace, added: list[tuple[str, set[str], tuple[str, ...]]]
) -> None:
    units = plan.units_for(plan.Request(workers=3), FICTIONAL_COMMIT, change)

    static = ("static", {"static-checks", "db-free-tests"}, ())
    assert lanes(units) == [static, *added]
    assert {(unit.revision, unit.workers, unit.purpose) for unit in units} == {
        (FICTIONAL_COMMIT, 3, None)
    }


# Spec: the orchestrator, 4 Nov 2026, from the workflow-names coder: at 1ad3a5349 the focused lane
# named tests/mvp3/test_round_trip.py, which imports the changed test_change_set_routes.py; pytest
# collects a file it is named despite its --ignore, the test skipped without its stack, and the
# gate failed (dmw-gate-focused-1ad3a534-8ffb). A builder's gate names no opt-in exclusion, reached
# or changed; what else the change reaches it still runs; reaching only one runs no focused lane.
@pytest.mark.parametrize("excluded", sorted(common.OPT_IN_EXCLUSIONS))
def test_a_builders_gate_names_no_opt_in_exclusion(excluded: str) -> None:
    plumbing, other = "tests/content/plumbing.py", "tests/content/test_other.py"
    tests = frozenset({excluded, plumbing, other})
    source = "from tests.content import plumbing\n"
    imports = levels.test_imports({f"server/{test}": source for test in (excluded, other)}, tests)

    def focused(*changed: str) -> tuple[list[tuple[str, ...]], str]:
        files = tuple(levels.ChangedFile(f"server/{path}", 1) for path in changed)
        found = levels.classify(
            levels.Change("base", "head", files), levels.PathRules({}, {}), tests, imports
        )
        units = plan.units_for(plan.Request(), FICTIONAL_COMMIT, found)
        return [unit.tests for unit in units if unit.lane == "focused"], levels.plan_text(found)

    reached, text = focused(plumbing)
    assert reached == [(other,)]
    assert excluded not in text
    assert focused(excluded)[0] == []
    assert focused(excluded, other)[0] == [(other,)]


# Spec: the signed-off shape, BV-7 Purpose and slice 3: a full gate (build or merge) runs the
# static checks, the server suite as its declared shards, the exchange test with its stack and the
# visible-ids check, the packaged install and the tray when the change touches them; without
# origin/v2 there is no change to classify, so every lane runs (fail closed).
@pytest.mark.parametrize(
    ("purpose", "change", "extra"),
    [
        (plan.Purpose.MERGE, found(), []),
        (plan.Purpose.BUILD, found(packaged=True), ["packaged"]),
        (plan.Purpose.MERGE, found(tray=True), ["tray"]),
        (None, None, ["packaged", "tray"]),
    ],
)
def test_a_full_gate_runs_every_lane_the_change_selects(
    purpose: object, change: SimpleNamespace | None, extra: list[str]
) -> None:
    decides = "batch C at e8fc21ae7" if purpose is plan.Purpose.MERGE else None
    request = plan.Request(purpose=purpose, decides=decides)
    units = plan.units_for(request, FICTIONAL_COMMIT, change)

    library: tuple[str, ...] = plan.SHARDS["library"]
    whole = [
        ("static", {"static-checks"}, ()),
        ("server-api", {"server-tests"}, ("tests/api",)),
        ("server-seeding", {"server-tests"}, ("tests/seeding", "tests/seed")),
        ("server-threads", {"server-tests"}, ("tests/threads",)),
        ("server-library", {"server-tests"}, library),
        ("server-content", {"server-tests"}, ("tests/content",)),
        ("server-containers", {"server-tests"}, OWN_CONTAINER_TESTS),
        ("server-rest", {"server-tests"}, ()),
        ("exchange", {"server-tests", "exchange"}, EXCHANGE_TESTS),
        ("visible-ids", {"check-visible-ids"}, ()),
    ]
    stages = {"packaged": {"packaged-install"}, "tray": {"check-tray"}}
    assert lanes(units) == [*whole, *((lane, stages[lane], ()) for lane in extra)]
    assert {(unit.purpose, unit.decides) for unit in units} == {(purpose, decides)}

    # A shard leaves out the library's modules inside its folders; the rest shard runs every test
    # outside the other shards' paths.
    def inside(*folders: str) -> tuple[str, ...]:
        return tuple(test for test in library if test.startswith(tuple(f"{f}/" for f in folders)))

    assert {unit.label: unit.ignores for unit in units if unit.ignores} == {
        "server-api": inside("tests/api"),
        "server-seeding": inside("tests/seeding", "tests/seed"),
        "server-content": inside("tests/content"),
        "server-rest": (
            *("tests/api", "tests/seeding", "tests/seed", "tests/threads"),
            *library,
            "tests/content",
            *OWN_CONTAINER_TESTS,
        ),
    }


# Spec: the orchestrator, 1 Nov 2026 (QL-R9b-3 (a)): a builder's gate can run a named stage, the
# visible-ids check above all, as its own fleet lane, the same unit a full gate runs; with
# named tests too, only those; never a full gate's option, and only a stage lane's name.
@pytest.mark.parametrize(
    ("tests", "stages", "expected"),
    [
        ((), ("static",), [("static", {"static-checks"}, ())]),
        ((), ("visible-ids",), [("visible-ids", {"check-visible-ids"}, ())]),
        (
            ("tests/api/a.py",),
            ("exchange", "packaged"),
            [
                ("focused", {"server-tests"}, ("tests/api/a.py",)),
                ("exchange", {"server-tests", "exchange"}, EXCHANGE_TESTS),
                ("packaged", {"packaged-install"}, ()),
            ],
        ),
    ],
)
def test_named_stages_run_only_their_lanes(
    tests: tuple[str, ...],
    stages: tuple[str, ...],
    expected: list[tuple[str, set[str], tuple[str, ...]]],
) -> None:
    named = plan.units_for(plan.Request(tests=tests, stages=stages), FICTIONAL_COMMIT, found())
    full = plan.units_for(plan.Request(purpose=plan.Purpose.BUILD), FICTIONAL_COMMIT, None)
    in_full_gate = {unit.label: replace(unit, purpose=None) for unit in full}

    assert lanes(named) == expected
    # What a builder measures is what a merge gate runs.
    assert [unit for unit in named if unit.label in stages] == [
        in_full_gate[name] for name in stages
    ]
    with pytest.raises(plan.GateError, match="--stages names unknown"):
        plan.Request(stages=("unknown",))


# Spec: the gate-reattach brief (e), 7 Nov 2026, replacing the 6 Nov "do not combine": named stages
# take a purpose, so one lane can run as a merge gate (its class, what it decides) or a builder's
# L3 proof; named server tests still take none.
@pytest.mark.parametrize("named", ["build", "merge"])
def test_named_stages_carry_a_purpose_and_named_tests_take_none(named: str) -> None:
    purpose = plan.Purpose(named)
    decides = "batch C at e8fc21ae7" if purpose is plan.Purpose.MERGE else None
    request = plan.Request(stages=("tray", "static"), purpose=purpose, decides=decides)

    units = plan.units_for(request, FICTIONAL_COMMIT, found())

    assert [unit.label for unit in units] == ["tray", "static"]
    assert {(unit.purpose, unit.decides) for unit in units} == {(purpose, decides)}
    with pytest.raises(plan.GateError, match="--tests"):
        plan.Request(tests=("tests/api",), purpose=purpose, decides=decides)


# Spec: S8 slices 1 and 2 (31 Oct 2026): a lane's needs pick one kind each (the fleet owner: one
# kind per need set, merge purpose on the job, F64); until F64 folds them, merge gates of the full
# kind take its twin. The static lane asks for no Docker, so any host can take it; only the
# packaged lane asks for privileged Docker (BV-7 D6); the visible-ids check needs Chromium's
# libraries; the tray needs Windows with Rust (the fleet owner: capability `rust`). The job's
# requested priority stays in DMW's band (the fleet owns effective priority); the unit travels in
# the job's environment, its worker count filled from the ask.
@pytest.mark.parametrize(
    ("lane", "purpose", "kind", "has"),
    [
        ("static", None, "dmw.gate", None),
        ("focused", None, "dmw.gate-db", ["docker"]),
        ("server", "build", "dmw.gate-db", ["docker"]),
        ("server", "merge", "dmw.gate-db", ["docker"]),
        # It builds NRESE's image where a host lacks it, so it asks for a host that may.
        ("exchange", "merge", "dmw.gate-db", ["docker", "docker-build"]),
        ("packaged", "merge", "dmw.gate-full-merge", ["docker", "docker-privileged"]),
        # Its containers are its recipe's MongoDB stack, all declared: the declared kind, which
        # keeps Chromium's libraries among what it asks.
        ("visible-ids", "build", "dmw.gate-db", ["chromium-deps", "docker"]),
        ("tray", "merge", "dmw.gate-windows", ["rust"]),
    ],
)
def test_each_lane_is_a_dmw_job_that_runs_its_unit_at_the_gated_commit(
    fleet: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    lane: str,
    purpose: str | None,
    *,
    kind: str,
    has: list[str] | None,
) -> None:
    monkeypatch.setenv("FLEET_OWNER", "t3:sample-thread")
    decides = "batch C at e8fc21ae7" if purpose == "merge" else None
    tests = ("tests/api/a.py",) if lane == "focused" else ()
    unit = gate_unit(lane, tests=tests, purpose=purpose, decides=decides)
    spec = fleet.job(unit, Path("C:/checkout"))
    (step,) = spec["steps"]

    assert spec["kind"] == kind
    assert spec["requires"].get("has") == has
    linux = fleet.LANES[lane].linux
    assert spec["requires"].get("os") == ("linux" if linux else None)
    if linux:
        # The Linux lanes load the fleet's toolchain first.
        assert step[:2] == ["sh", "-c"]
        assert "install-toolchain.sh env" in step[2]
    assert (spec["group"], spec["owner"]) == ("dmw", "t3:sample-thread")
    assert fleet.PRIORITY <= spec["priority"] <= DMW_PRIORITY_CEILING
    assert spec["priority_reason"] == (decides if purpose == "merge" else fleet.PRIORITY_REASON)
    assert spec.get("priority_class") == ("merge-gate" if purpose == "merge" else None)
    # The job runs in its one git input (the fleet's F150), pinned to the gated commit, or to the
    # commit its set ships for it (a carrier of GTA, test_gate_gta_input.py), and tracking the
    # worktree's gate ref (the gate-reattach brief, 7 Nov 2026).
    source = {"git": "C:/checkout", "rev": FICTIONAL_COMMIT, "tracks": fleet.GATE_REF}
    assert spec["inputs"] == [{"name": "checkout", "source": source}]
    shipped = fleet.job(unit, Path("C:/checkout"), shipped="c" * 40)
    assert shipped["inputs"] == [{"name": "checkout", "source": {**source, "rev": "c" * 40}}]
    # Its lane and commit; the set it joins adds its own suffix (test_gate_reattach.py).
    assert spec["id"] == f"dmw-gate-{lane}-{FICTIONAL_COMMIT[:8]}"
    # No option travels as text: the step names the gate, the unit is in the environment.
    assert step[step.index("scripts/gate.py") :] == ["scripts/gate.py", "--fleet-job"]
    sent = plan.GateUnit.from_json(spec["env"][fleet.UNIT_VARIABLE])
    workers = plan.LANES[lane].ask.cores  # the step's own share, its containers' apart
    filled = gate_unit(lane, tests=tests, purpose=purpose, decides=decides, workers=workers)
    assert sent == filled
    # The kind owns roles and hosts; a job only adds to them and names no host, but the lane that
    # may build NRESE's image: its build cache has a host with room for it (28 Dec 2026).
    assert "roles" not in spec["requires"]
    pinned = lane == "exchange"
    assert spec["requires"].get("hosts") == (["khaleesi-wsl"] if pinned else None)
    assert ("leaves cache" in spec.get("pin_reason", "")) is pinned
    assert "prefer" not in spec


# Spec: gate-speed-runner brief #2 (7 Dec 2026): a gate waits for its longest lane, so a merge
# gate's longer lanes ask for a higher priority in DMW's band and the fleet starts them first; the
# longest asks for the band's ceiling.
def test_a_merge_gates_longer_lanes_ask_for_a_higher_priority(fleet: ModuleType) -> None:
    request = plan.Request(purpose=plan.Purpose.MERGE, decides="a fictional merge")
    units = plan.units_for(request, FICTIONAL_COMMIT, found(packaged=True))
    asked = {
        unit.label: (spec["est_min"], spec["priority"])
        for unit in units
        for spec in [fleet.job(unit, Path("C:/checkout"))]
    }

    for longer, (minutes, priority) in asked.items():
        for shorter, (fewer, lower) in asked.items():
            if minutes > fewer:
                assert priority >= lower, (longer, shorter)
    assert max(priority for _minutes, priority in asked.values()) == DMW_PRIORITY_CEILING
    assert asked["server-library"][1] > asked["static"][1] > asked["exchange"][1]


# Spec: the gate-tool-truth brief (17 Nov 2026): of a full gate's lanes, the one shard whose
# selection holds the tests that read TypeScript is the server lane that installs the web app's
# packages (local_run.server_tests); each such test exists, so the list can't name nothing.
def test_only_the_shard_holding_the_typescript_reading_tests_needs_the_web_packages() -> None:
    request = plan.Request(purpose=plan.Purpose.MERGE, decides="a fictional merge")
    units = plan.units_for(request, FICTIONAL_COMMIT, found())

    assert {unit.label for unit in units if plan.needs_web_packages(unit)} == {"server-rest"}
    for test in plan.WEB_PACKAGE_TESTS:
        assert (REPOSITORY / "server" / test).is_file(), test


# Spec: the fleet owner, 31 Oct 2026: on dmw.gate-docker every container's --memory and --cpus
# fit within the job's ask, the containers together too; every lane of that kind is held to it,
# and so is every lane that declares a stack (fleet docker.rs `undeclarable`: the visible-ids
# check's within its 2 cores).
def test_each_docker_lanes_containers_fit_within_its_ask(fleet: ModuleType) -> None:
    stacks = {plan.Stage.SERVER_TESTS, plan.Stage.VISIBLE_IDS}
    docker_lanes = {
        name: lane
        for name, lane in fleet.LANES.items()
        if fleet.KINDS[lane.needs] == "dmw.gate-docker" or lane.stages & stacks
    }
    assert {"focused", "server", "visible-ids"} <= set(docker_lanes)
    for name, lane in docker_lanes.items():
        profile = mongo_search.PROFILES[lane.profile]
        memories = (profile.mongod_memory, profile.mongot_memory)
        assert all(memory.endswith("g") for memory in memories), name
        gibibytes = sum(float(memory.removesuffix("g")) for memory in memories)
        assert gibibytes * 2**30 <= lane.ask.ram_gb * 10**9, name
        assert 2 * float(profile.cpus) <= lane.ask.cores, name


# Spec: GR-1: a fleet job runs only the unit it was given; a unit that doesn't read, names
# another format or a short commit, or a stage its lane can't run, fails the job closed.
@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"format": "dmw-gate-unit/0"}, "doesn't read"),
        ({"revision": "0123abc"}, "full commit"),
        ({"stages": ["check-tray"], "lane": "server"}, "can't run"),
        ({"stages": ["a-stage-nobody-knows"]}, "doesn't read"),
        ({"workers": 0}, "doesn't read"),
    ],
)
def test_a_unit_that_does_not_read_fails_the_job_closed(
    change: dict[str, object], error: str
) -> None:
    unit = gate_unit("server", ["server-tests"], workers=2)
    assert plan.GateUnit.from_json(unit.to_json()) == unit
    text = json.dumps({**json.loads(unit.to_json()), **change})  # noqa: TID251 - the unit's wire form

    with pytest.raises(plan.GateError, match=error):
        plan.GateUnit.from_json(text)


MONGO: Final = {"mongod": (1.0, 1.0), "mongot": (1.0, 1.0)}
BACKUP: Final = {"backup-one-shot": (0.125, 1.0)}
UNMARKED: Final = {"unmarked-mongod": (0.5, 1.0)}


def declared(spec: dict[str, object]) -> dict[str, tuple[float, float]]:
    """A job's declared containers: memory in GB and CPUs by name."""
    containers = spec["containers"]
    assert isinstance(containers, list)
    return {each["name"]: (each["memory_gb"], each["cpus"]) for each in containers}


# Spec: the fleet owner's F61 (31 Oct 2026) and the owner's word of 27 Dec 2026 (DMW's Docker jobs
# on phuoc-yu and office-pc): a job of server tests declares its MongoDB stack and the containers
# of each test file its selection reaches, by any alias, a folder holding it or leaving server/,
# and takes the kind a host under an envelope takes. The fleet takes a declaration only within the
# job's ask, memory and CPUs, so the ask holds the containers too.
@pytest.mark.parametrize(
    ("tests", "own", "cores", "ram_gb"),
    [
        (("tests/api/a.py", "tests/accounts"), {}, 2, 5),
        (("tests/test_mongo_databases.py::test_one",), {}, 2, 5),
        (("tests/setup/test_gate_plan.py", "tests/setup/test_mongo_search.py::test_x"), {}, 2, 5),
        (("tests/api/a.py", "tests/setup/test_deploy_setup.py::test_backup"), BACKUP, 3, 6),
        (("tests/setup/test_disposable_mongo.py",), UNMARKED, 3, 6),
        (("tests/setup",), BACKUP | UNMARKED, 4, 6),
        ((".",), BACKUP | UNMARKED, 4, 6),
        (("tests/setup", "tests/api"), BACKUP | UNMARKED, 4, 6),
        (("tests/./setup/test_deploy_setup.py",), BACKUP, 3, 6),
        (("tests/accounts/../setup",), BACKUP | UNMARKED, 4, 6),
        (("../server/tests/setup",), BACKUP | UNMARKED, 4, 6),
    ],
)
def test_a_selection_declares_the_mongodb_stack_and_the_containers_its_tests_start(
    fleet: ModuleType,
    tests: tuple[str, ...],
    own: dict[str, tuple[float, float]],
    cores: int,
    ram_gb: int,
) -> None:
    # A selection holding the shipped library's modules runs them apart (selection.LIBRARY_APART).
    unit, *apart = plan.units_for(plan.Request(tests=tests), FICTIONAL_COMMIT, found())
    assert all(each.shard == "library" for each in apart)
    spec = fleet.job(unit, Path("/c"))

    assert (spec["kind"], spec["spec"]) == (fleet.DECLARED_KIND, fleet.DECLARED_CONTAINERS_SPEC)
    assert declared(spec) == MONGO | own
    assert (spec["requires"]["cores"], spec["requires"]["ram_gb"]) == (cores, ram_gb)


# Spec: the same: a folder that leaves out the own-container tests, as a large selection's rest part
# does, declares none of theirs.
def test_a_folder_less_the_own_container_tests_declares_the_stack_alone(fleet: ModuleType) -> None:
    unit = gate_unit("server", tests=("tests",), ignores=OWN_CONTAINER_TESTS)

    assert declared(fleet.job(unit, Path("/c"))) == MONGO


# Spec: the same, a full gate: every lane with Docker declares what it starts, so each can run on a
# shared host, but the packaged lane, whose privileged container no declaration covers. The shards
# ask their measured ask (plan.SHARD_ASKS, 29 Nov 2026) + 2 GB, the visible-ids check its step's
# measured 2.0 GB peak times 1.5 + 2 GB. The exchange lane counts the container that holds NRESE's
# image, though it never starts: the fleet counts it too.
def test_a_full_gates_lanes_declare_all_they_start_but_the_packaged_install(
    fleet: ModuleType,
) -> None:
    request = plan.Request(purpose=plan.Purpose.BUILD)
    units = plan.units_for(request, FICTIONAL_COMMIT, found(packaged=True, tray=True))
    specs = {unit.label: fleet.job(unit, Path("/c")) for unit in units}

    shards = {f"server-{name}" for name in plan.SHARD_ASKS}
    exchange = {"qlever": (1.0, 1.0), "nrese": (1.0, 1.0), "nrese-copy": (0.125, 0.1)}
    assert {label: declared(spec) for label, spec in specs.items() if "containers" in spec} == {
        **dict.fromkeys({*shards, "visible-ids"}, MONGO),
        "server-containers": MONGO | BACKUP | UNMARKED,
        "exchange": MONGO | exchange,
    }
    asks = {label: plan.SHARD_ASKS[label.removeprefix("server-")].ram_gb + 2 for label in shards}
    asks |= {"visible-ids": 3 + 2, "server-containers": 4 + 3, "exchange": 3 + 5}
    assert {label: specs[label]["requires"]["ram_gb"] for label in asks} == asks
    assert specs["exchange"]["requires"]["cores"] == 5
    assert [label for label, spec in specs.items() if spec["kind"] == "dmw.gate-docker"] == []


# Spec: the fleet's F61 contract (fleet-jobs SKILL.md; declared.py `check`): a declared step's
# running containers each match a declared one's --memory and --cpus. The visible-ids lane declares
# the stack of the profile its recipe's `mongo_search.py run` starts (its default, none named).
def test_the_visible_ids_lane_declares_the_profile_its_recipe_starts() -> None:
    justfile = (Path(__file__).resolve().parents[3] / "justfile").read_text(encoding="utf-8")
    recipe = justfile.split("\ncheck-visible-ids ", 1)[1].split("\n\n", 1)[0]
    (launch,) = [line for line in recipe.splitlines() if "scripts/mongo_search.py run" in line]
    named = launch.split("--profile ", 1)[1].split()[0] if "--profile " in launch else None

    assert (named or mongo_search.DEFAULT_PROFILE) == plan.LANES["visible-ids"].profile
