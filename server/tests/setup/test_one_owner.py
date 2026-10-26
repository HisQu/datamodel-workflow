"""`just check-one-owner` fails when a rule with one owner is written again elsewhere: a child
process environment built outside the connector's `childProcess/`, or a second SPARQL
`SERVICE` guard. The script is standard library only; it is loaded from `scripts/`."""

from __future__ import annotations

import importlib.util
import sys
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "check_one_owner.py"


@pytest.fixture(scope="module")
def check() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_one_owner", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_one_owner", module)
    spec.loader.exec_module(module)
    return module


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_the_repository_is_within_its_baseline(check: ModuleType) -> None:
    found = check.find(REPOSITORY)

    assert check.problems(found, check.read_baseline(check.BASELINE_FILE)) == []


@pytest.mark.parametrize(
    "line",
    [
        "const environment = { ...process.env, GIT_TERMINAL_PROMPT: '0' };",
        "export function f(environment: NodeJS.ProcessEnv = process.env) {}",
        "spawn('git', [], { env: process.env });",
    ],
)
def test_the_whole_connector_environment_outside_child_process_is_refused(
    check: ModuleType, tmp_path: Path, line: str
) -> None:
    _write(tmp_path, "connector/src/workspaces/git.ts", f"{line}\n")
    _write(tmp_path, "connector/src/childProcess/environment.ts", f"{line}\n")
    _write(tmp_path, "connector/src/cli/main.ts", 'const url = process.env["DMW_MCP_URL"];\n')

    assert check.find(tmp_path) == {("child-environment", "connector/src/workspaces/git.ts"): [1]}


@pytest.mark.parametrize(
    ("relative", "text"),
    [
        ("server/src/dmw/store.py", 'import re\nP = re.compile(r"\\bSERVICE\\b", re.I)\n'),
        ("server/src/dmw/store.py", 'KEYWORDS = frozenset({"LOAD", "SERVICE"})\n'),
        ("frontend/src/sparql.ts", "const federated = /\\bservice\\s*</i;\n"),
        ("connector/src/sparql.ts", 'const federated = new RegExp("SERVICE\\\\s", "i");\n'),
    ],
)
def test_a_second_service_guard_is_refused(
    check: ModuleType, tmp_path: Path, relative: str, text: str
) -> None:
    _write(tmp_path, relative, text)
    _write(tmp_path, "server/src/dmw/data/sparql_guard.py", text)
    _write(tmp_path, "server/src/dmw/git.py", 'if name == "service": pass\n')

    assert set(check.find(tmp_path)) == {("sparql-guard", relative)}


def test_the_baseline_only_shrinks(check: ModuleType) -> None:
    found = {("child-environment", "connector/src/a.ts"): [3, 9]}

    grown = check.problems(found, Counter({("child-environment", "connector/src/a.ts"): 1}))
    shrunk = check.problems(found, Counter({("child-environment", "connector/src/a.ts"): 3}))
    gone = check.problems({}, Counter({("child-environment", "connector/src/a.ts"): 2}))

    assert len(grown) == 1
    assert "connector/src/a.ts:3, connector/src/a.ts:9" in grown[0]
    assert "Lower it" in shrunk[0]
    assert "Remove it" in gone[0]
