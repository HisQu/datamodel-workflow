"""`just check-json-layout` fails on a tracked JSON file outside the readable layout (Q-133),
skips the excluded ones, and fails on an exclusion that no longer matches anything."""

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
SCRIPT: Final = REPOSITORY / "scripts" / "check_json_layout.py"


@pytest.fixture(scope="module")
def guard() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_json_layout", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_json_layout", module)
    spec.loader.exec_module(module)
    return module


def _repository(root: Path, files: dict[str, bytes]) -> Path:
    for name, content in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(content)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)  # noqa: S607 - git on PATH
    subprocess.run(["git", "add", "."], cwd=root, check=True)  # noqa: S607 - git on PATH
    return root


def test_the_repository_is_in_the_readable_layout(guard: ModuleType) -> None:
    findings, unused = guard.check(REPOSITORY, guard.exclusions(guard.RULES_FILE), fix=False)
    assert findings == []
    assert unused == []


def test_a_planted_violation_fails_and_an_exclusion_skips(
    guard: ModuleType, tmp_path: Path
) -> None:
    root = _repository(
        tmp_path,
        {
            "good.json": b'{\n  "a": [1, 2]\n}\n',
            "split.json": b'{\n  "a": [\n    1,\n    2\n  ]\n}\n',
            "unsorted.json": b'{"b": 1, "a": 2}\n',
            "vendor/package.json": b'{\n  "b": 1\n}\n',
        },
    )
    rules = (guard.Exclusion("**/package.json", "npm"), guard.Exclusion("gone/**", "stale"))
    findings, unused = guard.check(root, rules, fix=False)
    assert [finding.path for finding in findings] == ["split.json", "unsorted.json"]
    assert [rule.pattern for rule in unused] == ["gone/**"]


# Spec: the orchestrator, 2 Nov 2026 (tooling follow-ups, item 2): the check is one of the gate's
# quick checks, which run on the builder's PC with no installed packages, so it runs on bare
# Python (`-S`: no site-packages), numbers in their ECMAScript spelling included.
def test_the_check_runs_on_bare_python(tmp_path: Path) -> None:
    root = _repository(
        tmp_path / "checkout",
        # 1e-05 as ECMAScript spells it, which Python's json would not.
        {"number.json": b'{"a": 0.00001}\n', "unsorted.json": b'{"b": 1, "a": 2}\n'},
    )
    rules = tmp_path / "rules.toml"
    rules.write_text("excluded = []\n", encoding="utf-8")
    bare = [sys.executable, "-S", str(SCRIPT), "--root", str(root), "--rules", str(rules)]

    result = subprocess.run(bare, capture_output=True, text=True, check=False, cwd=tmp_path)  # noqa: S603

    assert result.returncode == 1, result.stderr
    assert result.stderr.splitlines()[0].startswith("unsorted.json: ")
    assert "1 JSON files are not in the readable layout" in result.stderr


# Spec: the orchestrator, 4 Nov 2026 (b89): on a working tree the check also reads JSON that Git
# neither tracks nor ignores, so a new file fails before its `git add`; an ignored one stays
# unread. 4db69ec07's new seed.json passed a local run while still untracked, then failed at the
# commit.
def test_a_new_file_fails_before_it_is_tracked_and_an_ignored_one_is_not_read(
    guard: ModuleType, tmp_path: Path
) -> None:
    root = _repository(tmp_path, {"good.json": b'{\n  "a": [1, 2]\n}\n', ".gitignore": b"build/\n"})
    (root / "new.json").write_bytes(b'{"b": 1, "a": 2}\n')
    (root / "build").mkdir()
    (root / "build" / "out.json").write_bytes(b'{"b": 1, "a": 2}\n')

    findings, _unused = guard.check(root, (), fix=False)

    assert [finding.path for finding in findings] == ["new.json"]


def test_fix_rewrites_failing_files_in_the_layout(guard: ModuleType, tmp_path: Path) -> None:
    root = _repository(tmp_path, {"split.json": b'{\n  "a": [\n    1,\n    2\n  ]\n}\n'})
    guard.check(root, (), fix=True)
    assert (root / "split.json").read_bytes() == b'{\n  "a": [1, 2]\n}\n'
