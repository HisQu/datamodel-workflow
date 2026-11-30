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
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.gate_support import FICTIONAL_COMMIT, REPOSITORY, gate_unit

if TYPE_CHECKING:
    from types import ModuleType

    from tests.setup.gate_support import Unit

# The fleet's owner set DMW's band: at or below 550, after OWL-RS's work (26 Oct 2026).
DMW_PRIORITY_CEILING: Final = 550
plan: ModuleType = importlib.import_module("gate_runner.plan")
levels: ModuleType = importlib.import_module("gate_runner.levels")
common: ModuleType = importlib.import_module("gate_runner.common")
mongo_search: ModuleType = importlib.import_module("mongo_search")
EXCHANGE_TEST: Final = common.EXCHANGE_TEST
# The server tests that start containers of their own beside the MongoDB stack, as the rest
# shard's runs show them (dmw-gate-server-rest-fae790cb-b2c2, 4 Nov 2026): the F144 proof's
# mongod and the backup proof's one-shot containers, whose limits no declaration can name.
OWN_CONTAINER_TESTS: Final = (
    "tests/setup/test_deploy_setup.py",
    "tests/setup/test_disposable_mongo.py",
)


def found(
    at_tip: set[str] | None = None,
    focused: tuple[str, ...] = (),
    *,
    packaged: bool = False,
    tray: bool = False,
    server_tests: frozenset[str] = frozenset(),
) -> SimpleNamespace:
    """What levels.classify found that the planner reads."""
    return SimpleNamespace(
        stages_at_tip=at_tip or set(),
        focused_tests=focused,
        packaged_in_full_gate=packaged,
        tray_in_full_gate=tray,
        server_tests=server_tests,
    )


def lanes(units: tuple[Unit, ...]) -> list[tuple[str, set[str], tuple[str, ...]]]:
    return [(unit.label, {str(stage) for stage in unit.stages}, unit.tests) for unit in units]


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
        (found({"exchange"}), [("exchange", {"server-tests", "exchange"}, (EXCHANGE_TEST,))]),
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

    whole = [
        ("static", {"static-checks"}, ()),
        ("server-api", {"server-tests"}, ("tests/api",)),
        ("server-seeding", {"server-tests"}, ("tests/seeding", "tests/seed")),
        ("server-threads", {"server-tests"}, ("tests/threads",)),
        ("server-containers", {"server-tests"}, OWN_CONTAINER_TESTS),
        ("server-rest", {"server-tests"}, ()),
        ("exchange", {"server-tests", "exchange"}, (EXCHANGE_TEST,)),
        ("visible-ids", {"check-visible-ids"}, ()),
    ]
    stages = {"packaged": {"packaged-install"}, "tray": {"check-tray"}}
    assert lanes(units) == [*whole, *((lane, stages[lane], ()) for lane in extra)]
    assert {(unit.purpose, unit.decides) for unit in units} == {(purpose, decides)}
    # The rest shard runs every test outside the other shards' paths.
    (rest,) = (unit for unit in units if unit.label == "server-rest")
    shards = ("tests/api", "tests/seeding", "tests/seed", "tests/threads")
    assert rest.ignores == (*shards, *OWN_CONTAINER_TESTS)


# Spec: the gate-tool-lanes brief (18 Nov 2026): a focused selection holding more test modules than
# the lane was measured for (plan.FOCUSED_MODULES) runs as the merge gate's shards, each path in
# the job of the shard holding it, others in the rest shard's; one within it stays one job.
@pytest.mark.parametrize("extra", [0, 1])
def test_a_large_focused_selection_runs_as_the_merge_gates_shards(extra: int) -> None:
    def modules(folder: str, count: int) -> set[str]:
        return {f"{folder}/test_{number}.py" for number in range(count)}

    limit = plan.FOCUSED_MODULES
    selection = ("tests/api", "tests/content", OWN_CONTAINER_TESTS[0], "tests/threads/a")
    tests = modules("tests/api", limit // 2) | modules("tests/threads/a", limit // 2 - 1)
    tests |= modules("tests/content", extra) | {OWN_CONTAINER_TESTS[0]}
    tests |= modules("tests/threads/b", limit) | {"tests/api/support.py"}
    change = found(focused=selection, server_tests=frozenset(tests))
    units = plan.units_for(plan.Request(), FICTIONAL_COMMIT, change)[1:]

    shards = [
        ("server-api", {"server-tests"}, ("tests/api",)),
        ("server-rest", {"server-tests"}, ("tests/content",)),
        ("server-containers", {"server-tests"}, OWN_CONTAINER_TESTS[:1]),
        ("server-threads", {"server-tests"}, ("tests/threads/a",)),
    ]
    assert lanes(units) == (shards if extra else [("focused", {"server-tests"}, selection)])


# Spec: slice 3 (S8, 31 Oct 2026): each declared shard path, a folder or a file, exists under
# server/, and none holds another, so every test runs in exactly one shard; only the rest shard
# declares no path.
def test_every_shard_path_exists_and_none_holds_another() -> None:
    server = Path(__file__).resolve().parents[2]
    folders = [folder for folders in plan.SHARDS.values() for folder in folders]

    assert [name for name, declared in plan.SHARDS.items() if not declared] == ["rest"]
    assert [folder for folder in folders if not (server / folder).exists()] == []
    assert len(set(folders)) == len(folders)
    assert not [
        (outer, inner)
        for outer in folders
        for inner in folders
        if outer != inner and Path(inner).is_relative_to(outer)
    ]


# Spec: the fleet owner, 31 Oct 2026: named MongoDB tests go to dmw.gate-docker on the focused
# profile, about 3 GB from the proof's 1.2 GB peak; no exchange stack; no full gate takes them.
def test_named_tests_are_one_focused_docker_job_without_the_exchange_stack(
    fleet: ModuleType,
) -> None:
    (unit,) = plan.units_for(plan.Request(tests=("tests/api/a.py",)), FICTIONAL_COMMIT, found())
    spec = fleet.job(unit, Path("/c"))

    # It starts only the MongoDB stack, so it declares it (F61), the ask holding its 2 GB.
    assert spec["kind"] == fleet.DECLARED_KIND
    assert spec["requires"] == {"os": "linux", "has": ["docker"], "cores": 2, "ram_gb": 5}
    assert unit.stages == {plan.Stage.SERVER_TESTS}
    assert unit.tests == ("tests/api/a.py",)
    assert plan.LANES[unit.lane].profile == "focused"
    with pytest.raises(plan.GateError, match="--tests"):
        plan.Request(tests=("tests/api/a.py",), purpose=plan.Purpose.BUILD)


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
                ("exchange", {"server-tests", "exchange"}, (EXCHANGE_TEST,)),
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


# Spec: parent 6 Nov: named static never repeats database-free/server tests or exchange;
# ordinary builder/merge plans retain their existing independently asserted behaviour.
def test_named_static_ignores_change_selected_server_and_exchange_lanes() -> None:
    units = plan.units_for(
        plan.Request(stages=("static",)),
        FICTIONAL_COMMIT,
        found({"exchange"}, focused=("tests/api/a.py",)),
    )
    assert lanes(units) == [("static", {"static-checks"}, ())]
    assert units[0].revision == FICTIONAL_COMMIT
    assert units[0].purpose is None
    assert plan.LANES["static"].stages == {plan.Stage.STATIC, plan.Stage.DB_FREE_TESTS}


# Spec: S8 slices 1 and 2 (31 Oct 2026): a lane's needs pick one kind each (the fleet owner: one
# kind per need set, merge purpose on the job, F64); until F64 folds them, merge gates of the full
# kind take its twin. The static lane asks for no Docker, so any host can take it; only the
# packaged lane asks for privileged Docker (BV-7 D6); the visible-ids check needs Chromium's
# libraries; the tray needs Windows with Rust (the fleet owner: capability `rust`). The job's
# requested priority stays 540 (the fleet owns effective priority); the unit travels in the job's
# environment, its worker count filled from the ask.
@pytest.mark.parametrize(
    ("lane", "purpose", "kind", "has"),
    [
        ("static", None, "dmw.gate", None),
        ("focused", None, "dmw.gate-db", ["docker"]),
        ("server", "build", "dmw.gate-docker", ["docker"]),
        ("server", "merge", "dmw.gate-docker", ["docker"]),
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
    assert spec["priority"] <= DMW_PRIORITY_CEILING
    assert spec["priority"] == 540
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
    cores = spec["requires"]["cores"]
    filled = gate_unit(lane, tests=tests, purpose=purpose, decides=decides, workers=cores)
    assert sent == filled
    # The kind owns roles and hosts; a job only adds to them and names no host.
    assert "roles" not in spec["requires"]
    assert "hosts" not in spec["requires"]
    assert "prefer" not in spec


# Spec: the gate-tool-truth brief (17 Nov 2026): of a full gate's lanes, the one shard whose
# selection holds the tests that read TypeScript is the server lane that installs the web app's
# packages (local_run.server_tests); each such test exists, so the list can't name nothing.
def test_only_the_shard_holding_the_typescript_reading_tests_needs_the_web_packages() -> None:
    request = plan.Request(purpose=plan.Purpose.MERGE, decides="a fictional merge")
    units = plan.units_for(request, FICTIONAL_COMMIT, found())

    assert {unit.label for unit in units if plan.needs_web_packages(unit)} == {"server-rest"}
    for test in plan.WEB_PACKAGE_TESTS:
        assert (REPOSITORY / "server" / test).is_file(), test


# Spec: Sol r1 on slice 1 (31 Oct 2026): every lane's needs are a set one fleet kind takes.
def test_every_lanes_needs_have_a_kind(fleet: ModuleType) -> None:
    for name, lane in plan.LANES.items():
        assert lane.needs in fleet.KINDS, name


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


# Spec: the fleet owner's F61 (31 Oct 2026), ported from its coder's 4aec883c8..4f90b017d: a
# dmw.gate-docker job whose selection starts only the MongoDB stack declares that stack's
# containers (spec 9) and takes the kind a host under an envelope (office-pc) takes. One whose
# tests reach a file that starts containers of its own (OWN_CONTAINER_TESTS), by any alias, a
# folder holding it or leaving server/, declares nothing and stays dmw.gate-docker. The fleet takes
# declared containers off the step's limit, so the ask holds them too: 3 + 2 GB. Since fleet
# 08655db a host under an envelope takes dmw.gate-docker too and refuses it undeclared (the
# fleet owner's 6492190: until DMW's lanes declare): the rest of tests/setup declares.
@pytest.mark.parametrize(
    ("tests", "declared"),
    [
        (("tests/api/a.py", "tests/accounts"), True),
        (("tests/test_mongo_databases.py::test_one",), True),
        (("tests/setup/test_gate_plan.py", "tests/setup/test_mongo_search.py::test_x"), True),
        (("tests/api/a.py", "tests/setup/test_deploy_setup.py::test_backup"), False),
        (("tests/setup/test_disposable_mongo.py",), False),
        (("tests/setup",), False),
        (("tests",), False),
        ((".",), False),
        (("tests/./setup/test_deploy_setup.py",), False),
        (("tests/accounts/../setup",), False),
        (("../server/tests/setup",), False),
    ],
)
def test_a_selection_that_starts_only_the_mongodb_stack_declares_its_containers(
    fleet: ModuleType, tests: tuple[str, ...], *, declared: bool
) -> None:
    (unit,) = plan.units_for(plan.Request(tests=tests), FICTIONAL_COMMIT, found())
    spec = fleet.job(unit, Path("/c"))

    if declared:
        assert (spec["kind"], spec["spec"]) == (fleet.DECLARED_KIND, fleet.DECLARED_CONTAINERS_SPEC)
        assert spec["containers"] == [
            {"name": "mongod", "memory_gb": 1.0, "cpus": 1.0},
            {"name": "mongot", "memory_gb": 1.0, "cpus": 1.0},
        ]
        assert spec["requires"]["ram_gb"] == plan.LANES["focused"].ask.ram_gb + 2
    else:
        assert spec["kind"] == "dmw.gate-docker"
        assert ("containers" not in spec, "spec" not in spec) == (True, True)
        assert spec["requires"]["ram_gb"] == plan.LANES["focused"].ask.ram_gb


# Spec: the orchestrator, 31 Oct 2026, from S8's F61 review, and 4 Nov 2026 (the gate's declared
# containers, after fleet 08655db refused undeclared Docker lanes): a full gate's shards declare
# their stack and ask their measured ask (plan.SHARD_ASKS, 29 Nov 2026) + 2 GB, but the shard of
# the own-container tests, which declares none. The visible-ids check declares its recipe's stack:
# its step's measured 2.0 GB peak times 1.5, plus 2 GB. The exchange and packaged lanes declare
# none: they build images, which run outside any job's limits.
def test_a_full_gates_lanes_declare_their_stacks_but_where_tests_start_their_own(
    fleet: ModuleType,
) -> None:
    request = plan.Request(purpose=plan.Purpose.BUILD)
    units = plan.units_for(request, FICTIONAL_COMMIT, found(packaged=True, tray=True))
    specs = {unit.label: fleet.job(unit, Path("/c")) for unit in units}

    declared = {label for label, spec in specs.items() if "containers" in spec}
    shards = {"server-api", "server-seeding", "server-threads", "server-rest"}
    assert declared == {*shards, "visible-ids"}
    asks = {label: plan.SHARD_ASKS[label.removeprefix("server-")].ram_gb + 2 for label in shards}
    assert {label: specs[label]["requires"]["ram_gb"] for label in shards} == asks
    assert specs["visible-ids"]["requires"]["ram_gb"] == 3 + 2
    focused = mongo_search.PROFILES["focused"].declared()
    assert all(specs[label]["containers"] == focused for label in declared)
    assert specs["server-containers"]["requires"]["ram_gb"] == 4
    assert specs["server-containers"]["kind"] == "dmw.gate-docker"
    assert {label for label, spec in specs.items() if spec["kind"] == "dmw.gate-docker"} == {
        "server-containers",
        "exchange",
    }


# Spec: the fleet's F61 contract (fleet-jobs SKILL.md; declared.py `check`): a declared step's
# running containers each match a declared one's --memory and --cpus. The visible-ids lane declares
# the stack of the profile its recipe's `mongo_search.py run` starts (its default, none named).
def test_the_visible_ids_lane_declares_the_profile_its_recipe_starts() -> None:
    justfile = (Path(__file__).resolve().parents[3] / "justfile").read_text(encoding="utf-8")
    recipe = justfile.split("\ncheck-visible-ids ", 1)[1].split("\n\n", 1)[0]
    (launch,) = [line for line in recipe.splitlines() if "scripts/mongo_search.py run" in line]
    named = launch.split("--profile ", 1)[1].split()[0] if "--profile " in launch else None

    assert (named or mongo_search.DEFAULT_PROFILE) == plan.LANES["visible-ids"].profile
