"""The justfile's default RG_data clone, `rg_data`, which `just seed-rg` and `just sandbox walk`
read: `components/RG_data` beside the shared checkout, from the shared checkout and from a
package worktree alike; RG_DATA_DIRECTORY names another clone."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.gate_support import REPOSITORY
from tests.setup.worktree_support import made

if TYPE_CHECKING:
    from types import ModuleType

JUST: Final = shutil.which("just")
# just's functions that take a part of a path and fail on one that lacks it: `/` has no file name
# and no parent.
PATH_PARTS: Final = frozenset(
    {"file_name", "file_stem", "parent_directory", "extension", "without_extension"}
)


def evaluated_rg_data(tree: Path) -> Path:
    """`just --evaluate rg_data` with the repository's justfile in `tree`."""
    assert JUST is not None
    shutil.copyfile(REPOSITORY / "justfile", tree / "justfile")
    evaluate = [JUST, "--justfile", str(tree / "justfile"), "--evaluate", "rg_data"]
    answer = subprocess.run(evaluate, cwd=tree, capture_output=True, text=True, check=True)  # noqa: S603
    return Path(answer.stdout.strip())


# Spec: the orchestrator, 2 Nov 2026 (tooling follow-ups, item 3): the default pointed nowhere
# from a package worktree under .local/wt/, so walks found no RG data there; it resolves from the
# shared checkout's location (worktrees.py places each package worktree beside it).
@pytest.mark.skipif(JUST is None, reason="just is not on PATH")
def test_rg_data_defaults_beside_the_shared_checkout_from_any_worktree(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("RG_DATA_DIRECTORY", raising=False)
    package = made(worktrees, shared)
    beside = (shared.parent / "components" / "RG_data").resolve()

    for tree in (shared, package):
        assert evaluated_rg_data(tree).resolve() == beside, tree


def _calls(node: object) -> set[str]:
    """The functions an expression of `just --dump --dump-format json` calls."""
    if not isinstance(node, list):
        return set()
    found = {node[1]} if node[:1] == ["call"] else set()
    return found.union(*(_calls(each) for each in node))


# Spec: the orchestrator, 2 Nov 2026 (batch 61, dmw-gate-packaged-03699b34-b656): just evaluates
# every top-level assignment for every recipe, so one that fails for some checkout fails every
# recipe there. The packaged lane builds in a container whose checkout sits right under `/`,
# where `file_name` failed and `just test-connector-install-linux` exited 2. No top-level
# assignment takes a part of a path, which some checkout lacks.
@pytest.mark.skipif(JUST is None, reason="just is not on PATH")
def test_no_assignment_takes_a_part_of_a_path() -> None:
    assert JUST is not None
    dump = [JUST, "--justfile", str(REPOSITORY / "justfile"), "--dump", "--dump-format", "json"]
    answer = subprocess.run(dump, capture_output=True, text=True, check=True)  # noqa: S603
    assignments: dict[str, dict[str, object]] = json.loads(answer.stdout)["assignments"]

    taking = {
        name: sorted(_calls(assignment["value"]) & PATH_PARTS)
        for name, assignment in assignments.items()
    }

    assert {name: parts for name, parts in taking.items() if parts} == {}


# Spec: docs/demo/rg/README.md: RG_DATA_DIRECTORY can name another clone.
@pytest.mark.skipif(JUST is None, reason="just is not on PATH")
def test_rg_data_directory_names_another_clone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clone = tmp_path / "elsewhere" / "RG_data"
    monkeypatch.setenv("RG_DATA_DIRECTORY", str(clone))

    assert evaluated_rg_data(tmp_path) == clone
