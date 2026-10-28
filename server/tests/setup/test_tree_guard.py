"""`just check-leaves` and `just verify` run under scripts/tree_guard.py: a run whose tree
changed while it ran fails and names what changed, a second edit to an already changed file
included; an untouched run keeps its own exit code; the real index is never written. The
script is standard library only; it is loaded from the repository's `scripts/` folder."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPT: Final = Path(__file__).resolve().parents[3] / "scripts" / "tree_guard.py"


@pytest.fixture
def guard() -> ModuleType:
    spec = importlib.util.spec_from_file_location("tree_guard", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("tree_guard", module)
    spec.loader.exec_module(module)
    return module


def git(checkout: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=checkout, check=True, capture_output=True)  # noqa: S603, S607


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """A repository with one commit and one file changed since, as a builder's tree often is."""
    git(tmp_path, "init", "--quiet")
    git(tmp_path, "config", "user.email", "builder@example.invalid")
    git(tmp_path, "config", "user.name", "Fictional Builder")
    (tmp_path / "module.py").write_bytes(b"first = 1\n")
    (tmp_path / "other.py").write_bytes(b"other = 1\n")
    git(tmp_path, "add", "module.py", "other.py")
    git(tmp_path, "commit", "--quiet", "-m", "fictional")
    (tmp_path / "module.py").write_bytes(b"first = 2\n")
    return tmp_path


def python(code: str) -> list[str]:
    return [sys.executable, "-c", code]


# Spec: check-run-guard brief: a run during which the tree changed fails, naming the paths.
def test_a_run_that_edits_a_changed_file_fails_and_names_it(
    guard: ModuleType, checkout: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    index = (checkout / ".git" / "index").read_bytes()
    edit = "from pathlib import Path; Path('module.py').write_bytes(b'first = 3\\n')"

    assert guard.run_guarded(checkout, python(edit)) == 1

    output = capfd.readouterr().out
    assert "The tree changed during this run; its result doesn't count." in output
    assert "  module.py" in output
    assert (checkout / ".git" / "index").read_bytes() == index, "the real index is untouched"


# Spec: check-run-guard brief: an untouched run passes; a run's own failure keeps its code.
def test_an_untouched_run_keeps_its_exit_code(guard: ModuleType, checkout: Path) -> None:
    assert guard.run_guarded(checkout, python("pass")) == 0
    assert guard.run_guarded(checkout, python("raise SystemExit(3)")) == 3


# Spec: check-run-guard brief: a new untracked file counts as a change too.
def test_a_new_untracked_file_counts(guard: ModuleType, checkout: Path) -> None:
    create = "from pathlib import Path; Path('added.py').write_bytes(b'x = 1\\n')"

    assert guard.run_guarded(checkout, python(create)) == 1


# Spec: check-run-guard review round 1: the index's flags never hide an edit.
def test_an_assume_unchanged_file_still_counts(guard: ModuleType, checkout: Path) -> None:
    git(checkout, "update-index", "--assume-unchanged", "other.py")
    edit = "from pathlib import Path; Path('other.py').write_bytes(b'other = 2\\n')"

    assert guard.run_guarded(checkout, python(edit)) == 1


# Spec: check-run-guard review round 2: a tracked file an ignore rule matches is still tracked.
def test_a_tracked_file_an_ignore_rule_matches_still_counts(
    guard: ModuleType, checkout: Path
) -> None:
    (checkout / ".git" / "info").mkdir(exist_ok=True)
    (checkout / ".git" / "info" / "exclude").write_bytes(b"other.py\n")
    edit = "from pathlib import Path; Path('other.py').write_bytes(b'other = 2\\n')"

    assert guard.run_guarded(checkout, python(edit)) == 1


# Spec: check-run-guard review round 1: a commit during the run names its paths, not only HEAD.
def test_a_commit_during_the_run_names_its_paths(guard: ModuleType, checkout: Path) -> None:
    before = guard.tree_state(checkout)
    git(checkout, "commit", "--quiet", "--all", "-m", "fictional, during the run")

    moved = guard.changes(checkout, before, guard.tree_state(checkout))

    assert moved[0].startswith("HEAD ")
    assert moved[1:] == ["module.py"]
