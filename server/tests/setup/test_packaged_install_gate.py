"""PK-0: packaging and library changes require an installed-connector check in the gate.

Unrelated changes state their skip reason; a failed recipe must fail the gate.
"""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

import pytest
from gate_runner import packaged_install
from gate_runner.common import GateError, tool
from gate_runner.phases import PhaseLog, PhaseStatus, Scope

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("path", "required"),
    [
        ("connector/src/tools/python/uvProgram.ts", True),
        ("connector/packaging/unix/install.sh", True),
        ("versions.toml", True),
        ("server/seed/library/items/tools/merge-rankings.py", True),
        ("tools/text-corpus/pyproject.toml", True),
        ("scripts/tool_wheels.toml", True),
        ("scripts/gate_runner/cli.py", True),
        ("justfile", True),
        ("frontend/src/main.tsx", False),
        ("docs/connector-release.md", False),
    ],
)
def test_changes_that_can_break_an_install_require_the_stage(path: str, *, required: bool) -> None:
    assert packaged_install.touches_package([path]) is required


def test_unrelated_work_states_why_it_runs_no_install(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected(*_args: object, **_kwargs: object) -> None:
        pytest.fail("Unrelated work must start no packaged install")

    monkeypatch.setattr(packaged_install, "run", unexpected)
    packaged_install.check(tmp_path, PhaseLog("test", "head", Scope.FULL), selected=False)
    assert "SKIP test-connector-install-linux: no connector" in capsys.readouterr().out


def test_a_failed_installed_tool_fails_the_gate_phase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failed(*_args: object, **_kwargs: object) -> None:
        message = "installed Python unavailable"
        raise GateError(message)

    monkeypatch.setattr(packaged_install, "run", failed)
    monkeypatch.setattr(packaged_install, "tool", lambda name: name)
    phases = PhaseLog("test", "head", Scope.FULL)
    with pytest.raises(GateError, match="installed Python unavailable"):
        packaged_install.check(tmp_path, phases, selected=True)
    assert phases.phases[-1].status is PhaseStatus.FAILED


def test_scope_keeps_earlier_connector_changes_after_a_docs_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scope covers the whole unmerged branch, not only its last commit."""

    def git(*args: str) -> None:
        subprocess.run([tool("git"), *args], cwd=tmp_path, check=True, capture_output=True)  # noqa: S603

    git("init")
    git("config", "user.name", "Fictional packager")
    git("config", "user.email", "packager@example.invalid")
    (tmp_path / "README.md").write_text("Initial\n")
    git("add", ".")
    git("commit", "-m", "Initial")
    git("update-ref", "refs/remotes/origin/v2", "HEAD")
    (tmp_path / "connector").mkdir()
    (tmp_path / "connector" / "runtime.ts").write_text("export {};\n")
    git("add", ".")
    git("commit", "-m", "Connector change")
    (tmp_path / "README.md").write_text("Later docs\n")
    git("add", ".")
    git("commit", "-m", "Docs after connector")
    monkeypatch.setattr(packaged_install, "ROOT", tmp_path)
    assert packaged_install.needed()
