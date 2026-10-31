"""`just check-generated` runs every offline generator into a scratch folder and compares the
output with the committed files, so a hand edit or a forgotten regeneration fails locally and not
only in cloud CI. The full run needs node and the installed packages; these tests cover the
comparison, which is where a check could pass while checking nothing."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "check_generated.py"


@pytest.fixture(scope="module")
def guard() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_generated", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_generated", module)
    spec.loader.exec_module(module)
    return module


def _set(guard: ModuleType) -> object:
    return guard.GeneratedSet("types", "out", "*", "npm run generate")


def test_every_checked_set_has_committed_files(guard: ModuleType) -> None:
    for generated in guard.SETS:
        assert guard.read_set(REPOSITORY, generated), f"{generated.name}: nothing committed"


def test_every_input_the_generators_read_exists(guard: ModuleType) -> None:
    inputs = (guard.CONNECTOR_SCRIPT, guard.CONNECTOR_CONFIGURATION_SCHEMA, *guard.FRONTEND_SCRIPTS)

    assert [path for path in inputs if not (REPOSITORY / path).is_file()] == []


def test_identical_files_are_not_a_difference(guard: ModuleType) -> None:
    files = {"a.ts": "one\ntwo\n", "b.ts": "three\n"}

    assert guard.differences(_set(guard), files, dict(files)) == []


def test_a_windows_checkout_with_crlf_is_not_a_difference(
    guard: ModuleType, tmp_path: Path
) -> None:
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "a.ts").write_bytes(b"one\r\ntwo\r\n")

    assert guard.read_set(tmp_path, _set(guard)) == {"a.ts": "one\ntwo\n"}


def test_a_hand_edited_file_is_reported_with_the_changed_line(guard: ModuleType) -> None:
    found = guard.differences(_set(guard), {"a.ts": "one\ntwo\n"}, {"a.ts": "one\nTWO\n"})

    assert len(found) == 1
    assert "out/a.ts: differs from a fresh run" in found[0]
    assert "-TWO" in found[0]
    assert "+two" in found[0]


def test_a_file_the_generator_stopped_writing_or_never_committed_is_reported(
    guard: ModuleType,
) -> None:
    found = guard.differences(
        _set(guard), {"new.ts": "x\n", "same.ts": "y\n"}, {"old.ts": "z\n", "same.ts": "y\n"}
    )

    assert sorted(found) == [
        "  out/new.ts: generated, but not committed",
        "  out/old.ts: committed, but the generator no longer writes it",
    ]


def test_a_generator_that_wrote_nothing_fails(guard: ModuleType) -> None:
    found = guard.differences(_set(guard), {}, {})

    assert len(found) == 1
    assert "the generator wrote no * files in out" in found[0]


# Spec: the product lead, 31 Oct 2026: when a generated set is stale, the check leaves the fresh
# files as one patch that `git apply`, at the repository root, turns the committed files into,
# so a builder without the installed packages commits it instead of regenerating.
def test_a_stale_set_leaves_a_patch_that_applies_to_the_fresh_files(
    guard: ModuleType, tmp_path: Path
) -> None:
    committed = {"a.ts": "one\ntwo\n", "old.ts": "gone\n", "same.ts": "kept\n"}
    fresh = {"a.ts": "one\nTWO\n", "new.ts": "added\n", "same.ts": "kept\n", "tail.ts": "no end"}
    (tmp_path / "out").mkdir()
    for name, content in committed.items():
        (tmp_path / "out" / name).write_bytes(content.encode())
    git = [
        "git",
        "-c",
        "user.name=Fictional",
        "-c",
        "user.email=f@example.org",
        "-c",
        "core.autocrlf=false",
    ]
    for argv in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "committed"]):
        subprocess.run([*git, *argv], cwd=tmp_path, check=True, capture_output=True)  # noqa: S603 - fixed git argv
    patch = tmp_path / "generated.patch"
    patch.write_bytes(guard.stale_patch(_set(guard), fresh, committed).encode())

    subprocess.run([*git, "apply", str(patch)], cwd=tmp_path, check=True, capture_output=True)  # noqa: S603 - fixed git argv

    assert {path.name: path.read_bytes().decode() for path in (tmp_path / "out").iterdir()} == fresh


def test_a_generator_that_wrote_nothing_leaves_no_patch(guard: ModuleType) -> None:
    assert guard.stale_patch(_set(guard), {}, {"a.ts": "one\n"}) == ""


# Spec: Sol r1 on the patch (31 Oct 2026): a run that fails before it compares, a generator that
# can't start included, leaves no earlier run's patch for a gate to collect as its own.
def test_a_run_that_fails_before_comparing_leaves_no_earlier_patch(
    guard: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    earlier = tmp_path / guard.CHECK_OUTPUTS / guard.PATCH_NAME
    earlier.parent.mkdir(parents=True)
    earlier.write_text("an earlier run's patch\n", encoding="utf-8")

    def generate(_repository: Path, _scratch: Path) -> None:
        message = "frontend/node_modules is missing"
        raise guard.GenerationError(message)

    monkeypatch.setattr(guard, "generate", generate)

    with pytest.raises(guard.GenerationError):
        guard.check(tmp_path, tmp_path / "scratch")
    assert not earlier.exists()
