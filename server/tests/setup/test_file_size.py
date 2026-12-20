"""`just check-file-size` is a ratchet on file size: nothing new over 500 lines, a listed file may
not grow, and the list only shrinks (AGENTS.md, "Code organisation"). One rule and one baseline
for Python anywhere and the web app's and the connector's TypeScript (BV-8). The script is
standard library only; it is loaded from the repository's `scripts/` folder."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from collections.abc import Mapping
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


def _problems(
    guard: ModuleType, counts: dict[str, int], entries: Mapping[tuple[str, ...], object]
) -> list[str]:
    relevant = {(path,): count for path, count in counts.items() if count > guard.FAIL_LINES}
    problems: list[str] = guard.problems(guard.compare(relevant, entries), counts)
    return problems


def test_a_new_file_over_the_limit_is_refused(guard: ModuleType, tmp_path: Path) -> None:
    _write_lines(tmp_path, "server/src/new_module.py", 501)
    _write_lines(tmp_path, "server/src/at_the_limit.py", 500)

    found = _problems(guard, guard.measure(tmp_path), {})

    assert len(found) == 1
    assert found[0].startswith("server/src/new_module.py: 501 lines")
    assert "Split by job" in found[0]
    assert "Packing lines or deleting explanation to fit is not a split" in found[0]


# Spec: SC-4, WEB-8, EDGES-9: from 450 lines the check asks for a split by job, naming the files
# this branch changed with the room they have left; the others it counts. Advice never fails it.
def test_files_near_the_cap_that_the_branch_changed_are_named_for_a_split(
    guard: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def git(*arguments: str) -> None:
        identity = ["-c", "user.name=Fictional", "-c", "user.email=f@example.invalid"]
        subprocess.run(  # noqa: S603 - fixed git commands in a fictional repository
            ["git", *identity, *arguments],  # noqa: S607 - git on PATH
            cwd=tmp_path,
            check=True,
            capture_output=True,
        )

    git("init", "--quiet")
    _write_lines(tmp_path, "changed.py", 470)
    _write_lines(tmp_path, "untouched.py", 480)
    _write_lines(tmp_path, "small.py", 449)
    baseline = tmp_path / "baseline.toml"
    baseline.write_text("", encoding="utf-8")
    git("add", ".")
    git("commit", "--quiet", "-m", "fictional")
    git("update-ref", "refs/remotes/origin/v2", "HEAD")
    _write_lines(tmp_path, "changed.py", 487)
    _write_lines(tmp_path, "small.py", 450)
    arguments = ["--root", str(tmp_path), "--baseline", str(baseline)]

    assert guard.main(arguments) == 0
    output = capsys.readouterr().out
    assert "!  487  changed.py (13 lines left)" in output
    assert "!  450  small.py (50 lines left)" in output
    assert "untouched.py" not in output
    assert "Split by job" in output
    assert "3 file(s) in all have 450 to 500 lines" in output

    assert guard.main([*arguments, "--near"]) == 0
    assert "!  480  untouched.py (20 lines left)" in capsys.readouterr().out


def test_without_git_the_files_near_the_cap_are_counted(
    guard: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_lines(tmp_path, "near.py", 460)
    baseline = tmp_path / "baseline.toml"
    baseline.write_text("", encoding="utf-8")

    assert guard.main(["--root", str(tmp_path), "--baseline", str(baseline)]) == 0
    output = capsys.readouterr().out
    assert "1 file(s) in all have 450 to 500 lines" in output
    assert "near.py" not in output


# Spec: BV-8: one table says where the rule applies; the TypeScript and CSS of the web app and
# the connector are held to the same limit as Python, other files are not counted.
def test_the_web_app_and_the_connector_are_held_to_the_same_limit(
    guard: ModuleType, tmp_path: Path
) -> None:
    for checked in ("frontend/src/Big.tsx", "frontend/src/big.css", "connector/test/big.ts"):
        _write_lines(tmp_path, checked, 501)
    for unchecked in ("frontend/scripts/big.mjs", "frontend/src/big.js", "server/big.ts"):
        _write_lines(tmp_path, unchecked, 900)

    found = _problems(guard, guard.measure(tmp_path), {})

    assert sorted(problem.split(":")[0] for problem in found) == [
        "connector/test/big.ts",
        "frontend/src/Big.tsx",
        "frontend/src/big.css",
    ]


def test_a_listed_file_may_not_grow(guard: ModuleType, tmp_path: Path) -> None:
    _write_lines(tmp_path, "big.py", 601)
    baseline: dict[tuple[str, ...], object] = {
        ("big.py",): guard.Baselined(count=600, reason="split later")
    }

    found = _problems(guard, guard.measure(tmp_path), baseline)

    assert len(found) == 1
    assert "grew from 600 to 601" in found[0]


def test_a_listed_file_that_shrank_must_lower_the_baseline(
    guard: ModuleType, tmp_path: Path
) -> None:
    _write_lines(tmp_path, "big.py", 550)
    baseline: dict[tuple[str, ...], object] = {
        ("big.py",): guard.Baselined(count=600, reason="split later")
    }

    counts = guard.measure(tmp_path)
    found = _problems(guard, counts, baseline)

    assert len(found) == 1
    assert "shrank from 600 to 550" in found[0]
    path = tmp_path / "baseline.toml"
    path.write_text('[[files]]\npath = "big.py"\nlines = 600\nreason = "split later"\n')
    loaded = guard.Baseline(path, "files", ("path",), "lines")
    assert loaded.write({("big.py",): 550})
    assert guard.Baseline(path, "files", ("path",), "lines").entries[("big.py",)].count == 550


def test_tightening_drops_files_within_the_limit_and_files_that_are_gone(
    guard: ModuleType, tmp_path: Path
) -> None:
    _write_lines(tmp_path, "now_small.py", 100)
    path = tmp_path / "baseline.toml"
    path.write_text(
        '[[files]]\npath = "now_small.py"\nlines = 600\nreason = "was big"\n'
        '[[files]]\npath = "deleted.py"\nlines = 700\nreason = "was big"\n'
    )
    baseline = guard.Baseline(path, "files", ("path",), "lines")
    assert len(_problems(guard, guard.measure(tmp_path), baseline.entries)) == 2
    assert guard.main(["--root", str(tmp_path), "--baseline", str(path), "--tighten"]) == 0
    assert guard.Baseline(path, "files", ("path",), "lines").entries == {}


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
        guard.Baseline(baseline_file, "files", ("path",), "lines")


@pytest.mark.parametrize("listed", [False, True])
def test_tightening_refuses_growth(guard: ModuleType, tmp_path: Path, *, listed: bool) -> None:
    """Spec: QLR1-D1 forbids growth/new keys during tightening and preserves baseline bytes."""
    _write_lines(tmp_path, "big.py", 601)
    path = tmp_path / "baseline.toml"
    original = '[[files]]\npath = "big.py"\nlines = 600\nreason = "fixture"\n' if listed else ""
    path.write_text(original)
    assert guard.main(["--root", str(tmp_path), "--baseline", str(path), "--tighten"]) == 1
    assert path.read_text() == original
