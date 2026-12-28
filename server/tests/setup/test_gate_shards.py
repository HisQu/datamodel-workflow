"""Which shard of the merge gate runs each server test (scripts/gate_runner/shards.py and
selection.py): every test in exactly one shard, and the shipped library's modules in one."""

from __future__ import annotations

import importlib
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.gate_support import FICTIONAL_COMMIT, found, lanes

if TYPE_CHECKING:
    from types import ModuleType

plan: ModuleType = importlib.import_module("gate_runner.plan")
selecting: ModuleType = importlib.import_module("gate_runner.selection")
OWN_CONTAINER_TESTS = tuple(importlib.import_module("gate_runner.shards").OWN_CONTAINER_TESTS)
INSTALL_FIXTURES: Final = re.compile(
    r"\b(shipped_library_(installed|world|starts)|previous_install): "
)
"""A test's argument that names a library install (tests/api/shipped_library.py,
previous_release.py)."""


# Spec: slice 3 (S8, 31 Oct 2026), and gate-speed (the orchestrator's brief, 1 Dec 2026): each
# declared shard path, a folder or a file, exists under server/ and is declared once; a path
# inside another's is a test module, run by the shard declaring it, so every test runs in exactly
# one shard; only the rest shard declares no path.
def test_every_shard_path_exists_and_each_test_runs_in_one_shard() -> None:
    server = Path(__file__).resolve().parents[2]
    paths = {path: name for name, declared in plan.SHARDS.items() for path in declared}

    assert [name for name, declared in plan.SHARDS.items() if not declared] == ["rest"]
    assert [path for path in paths if not (server / path).exists()] == []
    assert len(paths) == sum(len(declared) for declared in plan.SHARDS.values())
    inner = {path for path in paths for outer in paths if Path(path).parent.is_relative_to(outer)}
    assert all((server / path).is_file() for path in inner)
    assert {path: selecting.shard_holding(path, plan.SHARDS) for path in paths} == paths


# Spec: gate-speed (the orchestrator's brief, 1 Dec 2026): a library installs once a pytest run,
# minutes long, so every module that uses the shipped or the previous release's install, by
# its fixture, runs in the library shard.
def test_every_module_of_the_shipped_library_runs_in_its_shard() -> None:
    this = Path(__file__).resolve()
    server = this.parents[2]
    group = sorted(
        test.relative_to(server).as_posix()
        for test in (server / "tests").rglob("test_*.py")
        if test != this and INSTALL_FIXTURES.search(test.read_text(encoding="utf-8"))
    )

    assert group
    assert {test: selecting.shard_holding(test, plan.SHARDS) for test in group} == dict.fromkeys(
        group, "library"
    )


# Spec: the gate-tool-lanes brief (18 Nov 2026): a focused selection holding more test modules
# than the lane was measured for (selection.FOCUSED_MODULES) runs as the merge gate's shards, each
# path in the job of the shard holding it, others in the rest shard's; one within it stays one
# job. As in the merge gate (gate-speed, 1 Dec 2026), the shipped library's modules inside a
# selected folder run in the library shard's job alone, so it installs once; within the limit too
# (#303). A selection named with --tests runs as a mirrored one does (#303: one was never split).
@pytest.mark.parametrize("source", ["mirrored", "named"])
@pytest.mark.parametrize("extra", [0, 1])
def test_a_large_focused_selection_runs_as_the_merge_gates_shards(extra: int, source: str) -> None:
    def modules(folder: str, count: int) -> set[str]:
        return {f"{folder}/test_{number}.py" for number in range(count)}

    limit = selecting.FOCUSED_MODULES
    selection = ("tests/api", "tests/content", OWN_CONTAINER_TESTS[0], "tests/threads/a")
    tests = modules("tests/api", limit // 2) | modules("tests/threads/a", limit // 2 - 1)
    tests |= modules("tests/content", extra) | {OWN_CONTAINER_TESTS[0]}
    tests |= modules("tests/threads/b", limit) | {"tests/api/support.py"}
    if source == "named":
        request = plan.Request(tests=selection)
        units = plan.units_for(request, FICTIONAL_COMMIT, found(server_tests=frozenset(tests)))
    else:
        change = found(focused=selection, server_tests=frozenset(tests))
        units = plan.units_for(plan.Request(), FICTIONAL_COMMIT, change)[1:]

    library: tuple[str, ...] = plan.SHARDS["library"]
    in_api = tuple(test for test in library if test.startswith("tests/api/"))
    (in_content,) = (test for test in library if test.startswith("tests/content/"))
    # Whole shards keep the merge gate's names; a shard's part is named a part (#303).
    shards = [
        ("server-api", {"server-tests"}, ("tests/api",)),
        ("server-content", {"server-tests"}, ("tests/content",)),
        ("focused-containers", {"server-tests"}, OWN_CONTAINER_TESTS[:1]),
        ("focused-threads", {"server-tests"}, ("tests/threads/a",)),
        ("focused-library", {"server-tests"}, (*in_api, in_content)),
    ]
    apart = [("focused", {"server-tests"}, selection), shards[-1]]
    assert lanes(units) == (shards if extra else apart)
    ignores = {unit.label: unit.ignores for unit in units if unit.ignores}
    split = {"server-api": in_api, "server-content": (in_content,)}
    assert ignores == (split if extra else {"focused": (*in_api, in_content)})


# Spec (#303, 20 Dec 2026): the shipped library's modules never run in a focused job, whose ask
# was measured without them: of 1,626 focused jobs, all 20 the fleet ended at their memory had
# selected 12 to 14 of them. Named by module or by node id, they run in the library shard's job at
# that shard's measured ask (plan.SHARD_ASKS) and its declared stack; the rest stays focused.
def test_the_shipped_librarys_modules_run_apart_at_the_library_shards_ask(
    fleet: ModuleType,
) -> None:
    library: tuple[str, ...] = plan.SHARDS["library"]
    one, other = f"{library[0]}::test_x", library[1]
    request = plan.Request(tests=("tests/accounts", one, other))

    focused, apart = plan.units_for(request, FICTIONAL_COMMIT, found())

    assert lanes((focused, apart)) == [
        ("focused", {"server-tests"}, ("tests/accounts",)),
        ("focused-library", {"server-tests"}, (one, other)),
    ]
    declared = 2  # the focused profile's mongod and mongot, 1 GB each
    asks = (plan.LANES["focused"].ask.ram_gb, plan.SHARD_ASKS["library"].ram_gb)
    assert [fleet.job(unit, Path("/c"))["requires"]["ram_gb"] for unit in (focused, apart)] == [
        ask + declared for ask in asks
    ]
