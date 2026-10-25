"""`just check-generated` runs every offline generator into a scratch folder and compares the
output with the committed files, so a hand edit or a forgotten regeneration fails locally and not
only in cloud CI. The full run needs node and the installed packages; these tests cover the
comparison, which is where a check could pass while checking nothing."""

from __future__ import annotations

import importlib.util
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
