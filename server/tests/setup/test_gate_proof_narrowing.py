"""`just gate --proof` of a server test file named whole: it proves the tests HEAD adds or changes
in it, not those already on the base, but only where nothing else could change what its other
tests do; else it asks for the tests by name (scripts/gate_runner/proof.py, the gate-tool-lanes
brief and Sol's round on it, 18 Nov 2026). The proof route itself: test_gate_proof.py. Fictional
repositories only."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import git

if TYPE_CHECKING:
    from pathlib import Path

AREA = "server/tests/test_area.py"
BASE = """import pytest


@pytest.fixture
def value():
    return 1


def helper():
    return 1


def test_old(value):
    assert helper() == value


class TestKept:
    def test_in_class(self):
        assert True
"""
NEW_TEST = "\n\ndef test_new():\n    assert False\n"
# HEAD changes one test, adds another and only reformats test_old.
ONLY_TESTS = BASE.replace("helper() == value", "(helper()) == value").replace("ert True", "ert 2")


def committed(root: Path, files: dict[str, str], message: str) -> str:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD").strip()


def proof_of(
    root: Path, base: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str]:
    """`just gate --proof <AREA> --at <base> --dry-run` here: its exit code and what it said."""
    cli = importlib.import_module("gate_runner.cli")
    sets = importlib.import_module("gate_runner.fleet_set")
    monkeypatch.setattr(cli, "ROOT", root)
    monkeypatch.setattr(cli, "head", lambda **_: git(root, "rev-parse", "HEAD").strip())
    monkeypatch.setattr(cli, "gate_code", list)
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setenv("FLEET_OWNER", "t3:fictional-builder")
    monkeypatch.setattr(sets.gta_input, "carrier", lambda _checkout, revision: revision)
    code = cli.main(["--proof", AREA, "--dry-run", "--at", base])
    printed = capsys.readouterr()
    return code, printed.out + printed.err


# Spec: the brief (18 Nov 2026): a file named whole proves the tests its HEAD adds or changes, so
# one already on the base, which passes there, doesn't judge the proof (dmw-gate-proof-db-6c309828:
# five new tests red, an older one passed, the verdict "failed"); a reformatting changes nothing.
def test_a_file_named_whole_proves_the_tests_head_adds_or_changes(
    shared: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    base = committed(shared, {AREA: BASE}, "base tests")
    committed(shared, {AREA: ONLY_TESTS + NEW_TEST}, "new tests")

    code, said = proof_of(shared, base, monkeypatch, capsys)

    assert code == 0
    assert f"{AREA}::test_new, {AREA}::TestKept::test_in_class of HEAD" in said


# Spec: Sol's round on the brief (P1, 18 Nov 2026), the orchestrator's decision: narrowing is only
# for a file whose code beside its tests is the base's, as parsed, with no conftest or support
# module under server/tests changed; a fixture, helper, module-level mark, class decorator or
# class fixture that changed, a test class that inherits, or a changed conftest, refuses the
# whole file and asks for its tests by name: a test they change would otherwise never run.
@pytest.mark.parametrize(
    ("base_text", "head_text", "beside", "why"),
    [
        (
            BASE,
            BASE.replace("    return 1\n\n\ndef helper", "    return 2\n\n\ndef helper"),
            {},
            "",
        ),
        (BASE, BASE.replace("def helper():\n    return 1", "def helper():\n    return 2"), {}, ""),
        (
            BASE,
            BASE.replace("import pytest\n", "import pytest\n\npytestmark = pytest.mark.x\n"),
            {},
            "",
        ),
        (BASE, BASE.replace("class TestKept:", "@pytest.mark.x\nclass TestKept:"), {}, ""),
        (
            BASE,
            BASE.replace("Kept:\n", "Kept:\n    def setup_method(self):\n        pass\n\n"),
            {},
            "",
        ),
        (
            f"{BASE}\n\nclass TestMore(TestKept):\n    pass\n",
            f"{ONLY_TESTS}\n\nclass TestMore(TestKept):\n    pass\n",
            {},
            "its class TestMore inherits",
        ),
        (
            BASE,
            ONLY_TESTS,
            {"server/tests/conftest.py": "# changed\n"},
            "server/tests/conftest.py changed",
        ),
    ],
    ids=[
        "fixture",
        "helper",
        "module mark",
        "class decorator",
        "class fixture",
        "inherited",
        "conftest",
    ],
)
def test_a_file_whose_other_code_changed_is_refused_whole(
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    base_text: str,
    head_text: str,
    beside: dict[str, str],
    why: str,
) -> None:
    base = committed(shared, {AREA: base_text, "server/tests/conftest.py": "\n"}, "base tests")
    committed(shared, {AREA: head_text + NEW_TEST, **beside}, "new tests")

    code, said = proof_of(shared, base, monkeypatch, capsys)

    assert code == 1
    assert f"--proof names {AREA} whole, and {why or 'code beside its tests changed'}" in said
    assert "name its tests with `::`" in said
    assert git(shared, "for-each-ref", "refs/proofs") == ""
