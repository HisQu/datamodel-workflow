"""Which shard of the merge gate runs each server test (scripts/gate_runner/shards.py and
selection.py): every test in exactly one shard, and the shipped library's modules in one."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import ModuleType

plan: ModuleType = importlib.import_module("gate_runner.plan")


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
    assert {path: plan.shard_holding(path, plan.SHARDS) for path in paths} == paths


# Spec: gate-speed (the orchestrator's brief, 1 Dec 2026): the shipped library installs once a
# pytest session, minutes long, so every module of its xdist group runs in the library shard.
def test_every_module_of_the_shipped_library_runs_in_its_shard() -> None:
    this = Path(__file__).resolve()
    server = this.parents[2]
    group = sorted(
        test.relative_to(server).as_posix()
        for test in (server / "tests").rglob("test_*.py")
        if test != this and "xdist_group(SHIPPED_LIBRARY_GROUP)" in test.read_text(encoding="utf-8")
    )

    assert group
    assert {test: plan.shard_holding(test, plan.SHARDS) for test in group} == dict.fromkeys(
        group, "library"
    )
