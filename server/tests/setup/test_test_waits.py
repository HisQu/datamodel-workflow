"""Spec: QL-R1 allows literal test waits below 100 ms and ratchets the others."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from ratchet_baseline import Baseline

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/check_test_waits.py"


def check(root: Path, *flags: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed check script against a disposable repository
        [sys.executable, str(SCRIPT), "--root", str(root), *flags],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/test_waits_baseline.toml").write_text("")
    (tmp_path / ".gate-tracked-files").write_text("test_case.py\0case.test.ts\0")
    return tmp_path


@pytest.mark.parametrize(
    ("python", "typescript", "fails"),
    [
        ("0.099", "99", False),
        ("0", "0", False),
        ("0.1", "100", True),
        ("0.15", "150", True),
        ("delay", "delay", True),
        ("0.05 + 0.05", "50 + 50", True),
    ],
)
def test_literal_boundary_and_computed_waits(
    repository: Path, python: str, typescript: str, *, fails: bool
) -> None:
    """Spec: QL-R1 ignores zero/short literals; >=100 ms and computed delays need entries."""
    (repository / "test_case.py").write_bytes(
        f"\ufeffimport asyncio\nasync def case():\n await asyncio.sleep({python})\n".encode()
    )
    (repository / "case.test.ts").write_text(
        f"function caseTest() {{ setTimeout(() => {{}}, {typescript}); }}"
    )
    result = check(repository)
    assert result.returncode == int(fails), result.stderr
    if fails:
        assert "python:test_case.py:case:asyncio.sleep" in result.stderr
        assert "typescript:case.test.ts:caseTest:setTimeout" in result.stderr


def test_growth_and_removal_require_the_right_baseline_action(repository: Path) -> None:
    """Spec: QL-R1 rejects growth in every mode and requires --tighten for removed waits."""
    source = repository / "test_case.py"
    source.write_text("import time\ntime.sleep(1)\n")
    (repository / "case.test.ts").write_text("")
    path = repository / "scripts/test_waits_baseline.toml"
    original = (
        '[[entries]]\nlanguage = "python"\npath = "test_case.py"\nsymbol = "<module>"\n'
        'kind = "time.sleep"\ncount = 1\nreason = "Fixture clock boundary."\n'
    )
    path.write_text(original)
    assert check(repository).returncode == 0
    source.write_text("import time\ntime.sleep(1)\ntime.sleep(1)\n")
    assert check(repository).returncode == 1
    assert check(repository, "--tighten").returncode == 1
    assert path.read_text() == original
    source.write_text("")
    assert check(repository).returncode == 1
    assert check(repository, "--tighten").returncode == 0
    assert Baseline(path, "entries", ("language", "path", "symbol", "kind"), "count").entries == {}
