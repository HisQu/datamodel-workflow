"""`just check-fleet-scripts` fails on a fleet script `sh` can't parse, such as the apostrophe
inside a single-quoted awk program that broke every Linux fleet job on 29 Oct 2026. The script is
standard library only; it is loaded from the repository's `scripts/` folder."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "check_fleet_scripts.py"


@pytest.fixture(scope="module")
def guard() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_fleet_scripts", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_fleet_scripts", module)
    spec.loader.exec_module(module)
    return module


def _write_script(root: Path, name: str, text: str) -> None:
    path = root / "scripts" / "fleet" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def test_the_fleet_scripts_of_the_repository_parse(guard: ModuleType) -> None:
    assert guard.problems(REPOSITORY) == []


def test_an_apostrophe_inside_a_single_quoted_program_is_named(
    guard: ModuleType, tmp_path: Path
) -> None:
    _write_script(tmp_path, "good.sh", "echo 'fine'\n")
    _write_script(tmp_path, "bad.sh", "awk 'BEGIN { print \"it's\" }'\n")

    found = guard.problems(tmp_path)

    assert [line.split(":")[0] for line in found] == ["scripts/fleet/bad.sh"]


def test_a_tree_without_fleet_scripts_does_not_pass_silently(
    guard: ModuleType, tmp_path: Path
) -> None:
    assert guard.problems(tmp_path) != []
