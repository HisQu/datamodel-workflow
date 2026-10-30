"""`just check-file-size` is a ratchet on file size: nothing new over 500 lines, a listed file may
not grow, and the list only shrinks (AGENTS.md, "Code organisation"). One rule and one baseline
for Python anywhere and the web app's and the connector's TypeScript (BV-8). The script is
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
SCRIPT: Final = REPOSITORY / "scripts" / "check_file_size.py"


@pytest.fixture(scope="module")
def guard() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_file_size", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_file_size", module)
    spec.loader.exec_module(module)
    return module


def _write_lines(root: Path, relative: str, lines: int) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x = 1\n" * lines, encoding="utf-8")


def test_the_repository_is_within_its_baseline(guard: ModuleType) -> None:
    counts = guard.measure(REPOSITORY)
    baseline = guard.read_baseline(guard.BASELINE_FILE)

    assert any(path.endswith(".py") for path in counts), "the scan found no Python files"
    assert any(path.startswith("frontend/src/") for path in counts), "nor the web app's source"
    assert any(path.startswith("connector/src/") for path in counts), "nor the connector's"
    assert guard.problems(counts, baseline) == []


def test_every_file_over_the_limit_is_in_the_baseline_with_a_reason(guard: ModuleType) -> None:
    counts = guard.measure(REPOSITORY)
    baseline = guard.read_baseline(guard.BASELINE_FILE)

    over = {path for path, lines in counts.items() if lines > guard.FAIL_LINES}

    assert over == set(baseline)
    assert all(listed.reason.strip() for listed in baseline.values())


def test_a_new_file_over_the_limit_is_refused(guard: ModuleType, tmp_path: Path) -> None:
    _write_lines(tmp_path, "server/src/new_module.py", 501)
    _write_lines(tmp_path, "server/src/at_the_limit.py", 500)

    found = guard.problems(guard.measure(tmp_path), {})

    assert len(found) == 1
    assert found[0].startswith("server/src/new_module.py: 501 lines")


# Spec: BV-8: one table says where the rule applies; the TypeScript and CSS of the web app and
# the connector are held to the same limit as Python, other files are not counted.
def test_the_web_app_and_the_connector_are_held_to_the_same_limit(
    guard: ModuleType, tmp_path: Path
) -> None:
    for checked in ("frontend/src/Big.tsx", "frontend/src/big.css", "connector/test/big.ts"):
        _write_lines(tmp_path, checked, 501)
    for unchecked in ("frontend/scripts/big.mjs", "frontend/src/big.js", "server/big.ts"):
        _write_lines(tmp_path, unchecked, 900)

    found = guard.problems(guard.measure(tmp_path), {})

    assert sorted(problem.split(":")[0] for problem in found) == [
        "connector/test/big.ts",
        "frontend/src/Big.tsx",
        "frontend/src/big.css",
    ]


def test_a_listed_file_may_not_grow(guard: ModuleType, tmp_path: Path) -> None:
    _write_lines(tmp_path, "big.py", 601)
    baseline = {"big.py": guard.Baselined(lines=600, reason="split later")}

    found = guard.problems(guard.measure(tmp_path), baseline)

    assert len(found) == 1
    assert "grew from 600 to 601" in found[0]


def test_a_listed_file_that_shrank_must_lower_the_baseline(
    guard: ModuleType, tmp_path: Path
) -> None:
    _write_lines(tmp_path, "big.py", 550)
    baseline = {"big.py": guard.Baselined(lines=600, reason="split later")}

    counts = guard.measure(tmp_path)
    found = guard.problems(counts, baseline)

    assert len(found) == 1
    assert "shrank from 600 to 550" in found[0]
    assert guard.tightened(counts, baseline)["big.py"].lines == 550


def test_tightening_drops_files_within_the_limit_and_files_that_are_gone(
    guard: ModuleType, tmp_path: Path
) -> None:
    _write_lines(tmp_path, "now_small.py", 100)
    baseline = {
        "now_small.py": guard.Baselined(lines=600, reason="was big"),
        "deleted.py": guard.Baselined(lines=700, reason="was big"),
    }

    assert guard.tightened(guard.measure(tmp_path), baseline) == {}
    assert len(guard.problems(guard.measure(tmp_path), baseline)) == 2


# Spec: BV-8: generated code is left out by its path, so a hand-written folder that happens to be
# named `generated` (the web app's avatars) is still checked.
def test_environments_caches_and_generated_code_are_not_scanned(
    guard: ModuleType, tmp_path: Path
) -> None:
    for folder in (".venv/lib", "node_modules/x", "__pycache__", ".local/gate"):
        _write_lines(tmp_path, f"{folder}/big.py", 900)
    for generated in guard.GENERATED_DIRECTORIES:
        _write_lines(tmp_path, f"{generated}/schema.ts", 900)
    _write_lines(tmp_path, "tools/rg/small.py", 3)
    _write_lines(tmp_path, "frontend/src/ui/avatars/generated/avatar.ts", 4)

    assert guard.measure(tmp_path) == {
        "frontend/src/ui/avatars/generated/avatar.ts": 4,
        "tools/rg/small.py": 3,
    }


def test_a_baseline_entry_without_a_reason_is_refused(guard: ModuleType, tmp_path: Path) -> None:
    baseline_file = tmp_path / "baseline.toml"
    baseline_file.write_text(
        '[[files]]\npath = "a.py"\nlines = 600\nreason = " "\n', encoding="utf-8"
    )

    with pytest.raises(ValueError, match=r"a\.py has no reason"):
        guard.read_baseline(baseline_file)
