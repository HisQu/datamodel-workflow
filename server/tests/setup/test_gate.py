"""`just gate` is the one full run before a push: `just check` on a snapshot of HEAD, then the whole
server suite against a disposable MongoDB and the exchange stack. It must fail when a database or
exchange test is skipped, and it must read every value it needs from the files that declare it."""

from __future__ import annotations

import argparse
import importlib
import io
import os
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "gate.py"


@pytest.fixture
def gate(request: pytest.FixtureRequest) -> ModuleType:
    sys.path.insert(0, str(SCRIPT.parent))
    return importlib.import_module(f"gate_runner.{request.param}")


class FakeArchive:
    """What `git archive` returns: a tar stream and an exit code."""

    def __init__(self, files: dict[str, str]) -> None:
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w") as tar:
            for name, text in files.items():
                data = text.encode()
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        buffer.seek(0)
        self.stdout = buffer

    def wait(self) -> int:
        return 0


# Spec: finding 2 requires marker/node-ID outcomes, independent of skip reason text.
@pytest.mark.parametrize("outcome", ["skip", "xfail"])
@pytest.mark.parametrize("gate", ["outcomes"], indirect=True)
def test_required_outcomes_use_pytest_reports(
    gate: ModuleType, tmp_path: Path, outcome: str
) -> None:
    test_file = tmp_path / "test_required.py"
    test_file.write_text(
        "import pytest\n"
        "@pytest.mark.mongo_integration\n"
        f"def test_required(): pytest.{outcome}('unrelated wording')\n"
        "def test_optional(): pytest.skip('optional')\n",
        encoding="utf-8",
    )
    report = tmp_path / "outcomes.xml"
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "gate",
            str(test_file),
            f"--junitxml={report}",
        ],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(SCRIPT.parent)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    rejected = gate.forbidden_outcomes(report)
    assert len(rejected) == 1
    assert "test_required" in rejected[0]


@pytest.mark.parametrize("gate", ["outcomes"], indirect=True)
def test_missing_outcome_report_fails_closed(gate: ModuleType, tmp_path: Path) -> None:
    with pytest.raises(gate.GateError, match="outcome report"):
        gate.forbidden_outcomes(tmp_path / "missing.xml")


@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_the_gate_reads_ports_token_and_mongo_digest_from_the_compose_files(
    gate: ModuleType,
) -> None:
    exchange = gate.Exchange.read((REPOSITORY / "compose.exchange.yml").read_text(encoding="utf-8"))
    mongo = gate.pinned_mongo_image((REPOSITORY / "compose.yaml").read_text(encoding="utf-8"))

    assert (exchange.qlever_port, exchange.nrese_port) == (7019, 7020)
    assert exchange.token == "fictional-exchange-token"  # noqa: S105 - the compose file's fictional token
    assert mongo.startswith("mongo@sha256:")
    assert len(mongo) == len("mongo@sha256:") + 64


@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_a_compose_file_without_a_loopback_port_is_refused(gate: ModuleType) -> None:
    with pytest.raises(gate.GateError, match="no loopback port for qlever"):
        gate.published_port("services:\n  qlever:\n    image: x\n", "qlever")


@pytest.mark.parametrize("gate", ["snapshot"], indirect=True)
def test_a_new_snapshot_replaces_the_files_and_keeps_the_installed_packages(
    gate: ModuleType, tmp_path: Path
) -> None:
    snapshot, kept = tmp_path / "gate", tmp_path / "kept"
    (snapshot / "server" / ".venv").mkdir(parents=True)
    (snapshot / "server" / ".venv" / "installed").write_text("env", encoding="utf-8")
    (snapshot / "frontend" / "node_modules").mkdir(parents=True)
    (snapshot / "frontend" / "node_modules" / "left-pad").write_text("pkg", encoding="utf-8")
    (snapshot / "server" / "old_module.py").write_text("stale", encoding="utf-8")
    archive = FakeArchive({"server/new_module.py": "fresh", "justfile": "check:"})

    gate.refresh_snapshot(snapshot, kept, archive)

    assert (snapshot / "server" / "new_module.py").read_text(encoding="utf-8") == "fresh"
    assert not (snapshot / "server" / "old_module.py").exists()
    assert (snapshot / "server" / ".venv" / "installed").read_text(encoding="utf-8") == "env"
    assert (snapshot / "frontend" / "node_modules" / "left-pad").is_file()
    assert not kept.exists()


@pytest.mark.parametrize("gate", ["cli"], indirect=True)
def test_the_plan_names_every_stage_and_a_mongo_only_run_leaves_out_the_exchange(
    gate: ModuleType,
) -> None:
    exchange = gate.Exchange(qlever_port=1, nrese_port=2, token="t")  # noqa: S106 - fictional
    pytest_command = ["uv", "run", "pytest"]

    def steps(*, only_mongo: bool, tests: list[str] | None) -> list[str]:
        arguments = argparse.Namespace(only_mongo=only_mongo, tests=tests)
        result: list[str] = gate.plan(
            arguments, "abc1234", "mongo@sha256:x", "dmw-nrese:t", exchange, pytest_command
        )
        return result

    full = " | ".join(steps(only_mongo=False, tests=None))
    limited = " | ".join(steps(only_mongo=True, tests=["tests/a.py"]))

    assert "just check" in full
    assert "exchange stack" in full
    assert "just check" not in limited
    assert "exchange stack as project" not in limited
    assert "disposable MongoDB" in limited
    for name, reason in gate.OPT_IN_EXCLUSIONS.items():
        assert f"exclude {name}: {reason}" in full


# Spec: finding 1 requires cleanup after readiness failure and preserves both failures.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_readiness_and_cleanup_errors_are_both_reported(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    removed: list[str] = []
    monkeypatch.setattr(gate, "tool", lambda name: name)
    monkeypatch.setattr(gate, "container_exists", lambda *_args: True)

    def run(argv: list[str], *_args: object, **_kwargs: object) -> str:
        if "run" in argv:
            assert (tmp_path / ".gate-override.yml").is_file()
        if "down" in argv:
            message = "compose cleanup failed"
            raise gate.GateError(message)
        if "rm" in argv:
            removed.append(argv[-1])
        return ""

    def not_ready(*_args: object) -> None:
        message = "MongoDB was not ready"
        raise gate.GateError(message)

    monkeypatch.setattr(gate, "run", run)
    monkeypatch.setattr(gate, "wait_until", not_ready)
    with pytest.raises(gate.GateError) as caught:
        gate.test_against_databases(
            argparse.Namespace(only_mongo=False),
            tmp_path,
            ["pytest"],
            gate.Exchange(1, 2, "fictional"),
            "mongo",
            "nrese",
        )
    assert "MongoDB was not ready" in str(caught.value)
    assert "compose cleanup failed" in str(caught.value)
    assert removed == [gate.MONGO_CONTAINER]


# Spec: docs-pass brief requires snapshot commands to sync their own environments,
# even when UV_NO_SYNC is inherited or supplied explicitly; host commands retain it.
@pytest.mark.filterwarnings("ignore:unclosed file:ResourceWarning")
@pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning")
@pytest.mark.parametrize("gate", ["common"], indirect=True)
@pytest.mark.parametrize("explicit_env", [False, True])
@pytest.mark.parametrize("in_snapshot", [False, True])
def test_snapshot_commands_allow_uv_sync(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    explicit_env: bool,
    in_snapshot: bool,
) -> None:
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setenv("UV_NO_SYNC", "1")
    cwd = tmp_path / ".local" / "gate" / "server" if in_snapshot else tmp_path
    cwd.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ) if explicit_env else None
    result = gate.run(
        [sys.executable, "-c", "import os; print(os.environ.get('UV_NO_SYNC', 'missing'))"],
        cwd,
        environment,
        quiet=True,
    )
    assert result.strip() == ("missing" if in_snapshot else "1")
    assert os.environ["UV_NO_SYNC"] == "1"
    if environment is not None:
        assert environment["UV_NO_SYNC"] == "1"
