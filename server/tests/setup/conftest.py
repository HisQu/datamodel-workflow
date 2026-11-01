"""`scripts/` on the import path; the `gate` fixture, a gate runner module by name, and the
`fleet` fixture, its fleet jobs; the `worktrees` and `shared` fixtures of the `just wt` tests;
and the `mongo` fixture: scripts/local_mongo.py loaded afresh, as each `just` run loads it."""

from __future__ import annotations

import importlib
import sys
from typing import TYPE_CHECKING

import pytest

from tests.setup.mongo_support import SCRIPTS
from tests.setup.worktree_support import FakeLords, git

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

# As when the justfile runs a script: its sibling modules import from scripts/, whichever test
# of this folder loads it first.
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


@pytest.fixture
def gate(request: pytest.FixtureRequest) -> ModuleType:
    """The gate runner module a test names in `indirect` parametrization."""
    return importlib.import_module(f"gate_runner.{request.param}")


@pytest.fixture
def fleet() -> ModuleType:
    """scripts/gate_runner/fleet.py, the gate's fleet jobs."""
    return importlib.import_module("gate_runner.fleet")


@pytest.fixture
def worktrees(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """scripts/worktrees.py, `just wt`'s module, with a fake Lords that holds no record of a
    fictional tree (test_worktrees_lords.py gives it others)."""
    monkeypatch.setattr(importlib.import_module("worktree_lords"), "capture", FakeLords())
    return importlib.import_module("worktrees")


@pytest.fixture
def shared(tmp_path: Path) -> Path:
    """A fictional shared checkout on branch v2, `origin/v2` at its tip, `.local/wt` beside it."""
    checkout = tmp_path / "dmw" / "v2"
    checkout.mkdir(parents=True)
    git(checkout, "init", "--quiet", "--initial-branch", "v2")
    git(checkout, "config", "user.email", "ada@example.org")
    git(checkout, "config", "user.name", "Ada Fictional")
    (checkout / ".gitignore").write_text("node_modules/\n.local/\n", encoding="utf-8")
    (checkout / "notes.txt").write_text("fictional\n", encoding="utf-8")
    git(checkout, "add", ".")
    git(checkout, "commit", "--quiet", "-m", "start")
    git(checkout, "update-ref", "refs/remotes/origin/v2", "HEAD")
    return checkout


@pytest.fixture
def mongo(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in ("local_mongo", "local_settings"):
        sys.modules.pop(name, None)
    return importlib.import_module("local_mongo")
