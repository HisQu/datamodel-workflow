"""`scripts/` on the import path; the `gate` fixture, a gate runner module by name, the `fleet`
fixture, its fleet jobs, and `owned`, those of a gate's set; the `worktrees` and `shared` fixtures
of the `just wt` tests;
and the `mongo` fixture: scripts/local_mongo.py loaded afresh, as each `just` run loads it."""

from __future__ import annotations

import importlib
import sys
from typing import TYPE_CHECKING

import pytest

from tests.setup.fleet_support import OWNER
from tests.setup.gate_support import FICTIONAL_COMMIT
from tests.setup.mongo_support import SCRIPTS
from tests.setup.worktree_support import FakeLords, git

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

# As when the justfile runs a script: its sibling modules import from scripts/, whichever test
# of this folder loads it first.
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


@pytest.fixture(autouse=True)
def no_fetch_of_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test here fetches the real origin: the gate's fetch (gate_runner/origin.py) does
    nothing, and the integration ref is what the test set. test_gate_origin.py fetches from a
    fictional remote."""
    monkeypatch.setattr(importlib.import_module("gate_runner.origin"), "fetch", lambda _root: None)


@pytest.fixture
def gate(request: pytest.FixtureRequest) -> ModuleType:
    """The gate runner module a test names in `indirect` parametrization."""
    return importlib.import_module(f"gate_runner.{request.param}")


@pytest.fixture
def fleet() -> ModuleType:
    """scripts/gate_runner/fleet.py, the gate's fleet jobs."""
    return importlib.import_module("gate_runner.fleet")


@pytest.fixture
def owned(fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    """The fleet module for a gate's set (fleet_set.py) at the fictional CHECKOUT (fleet_support):
    a named owner, jobs that check out the commit they gate (test_gate_gta_input.py makes real
    carriers), no deploy record (test_deployed_release.py reads real ones), a gate ref moved
    nowhere and naming the fictional commit, and a submission lock of the test's own."""
    monkeypatch.setenv("FLEET_OWNER", OWNER)
    sets = importlib.import_module("gate_runner.fleet_set")
    monkeypatch.setattr(sets.gta_input, "carrier", lambda _checkout, revision: revision)
    monkeypatch.setattr(sets.deployed_release, "environment", lambda _checkout, _commit: {})
    monkeypatch.setattr(sets, "move_gate_ref", lambda _checkout, _revision: None)
    monkeypatch.setattr(sets, "submit_lock", lambda _checkout: tmp_path / "submit.lock")
    supersede = importlib.import_module("gate_runner.supersede")
    monkeypatch.setattr(supersede, "gate_ref_now", lambda _checkout: FICTIONAL_COMMIT)
    return fleet


@pytest.fixture
def worktrees(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """scripts/worktrees.py, `just wt`'s module, with a fake Lords that holds no record of a
    fictional tree (test_worktrees_lords.py gives it others). What a `tidy` tries it tries in
    random order; here in the order of their names, so a test names which comes first."""
    monkeypatch.setattr(importlib.import_module("worktree_lords"), "capture", FakeLords())
    module = importlib.import_module("worktrees")
    for owner in (module, importlib.import_module("worktree_marks")):
        monkeypatch.setattr(owner, "shuffle", lambda _items: None, raising=False)
    return module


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
