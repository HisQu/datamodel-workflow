"""`just gate` is the one full run before a push: `just check` on a snapshot of HEAD, then the whole
server suite against a disposable MongoDB and the exchange stack. It must fail when a database or
exchange test is skipped, and it must read every value it needs from the files that declare it."""

from __future__ import annotations

import argparse
import importlib.util
import io
import sys
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "gate.py"
MONGO_SKIP: Final = "DMW_TEST_MONGO_URL is not set; this test needs a real MongoDB"
EXCHANGE_SKIP: Final = "Set DMW_TEST_{engine}_URL to a disposable real {name} Graph Store endpoint"


@pytest.fixture(scope="module")
def gate() -> ModuleType:
    spec = importlib.util.spec_from_file_location("gate", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("gate", module)
    spec.loader.exec_module(module)
    return module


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


def test_a_skipped_database_or_exchange_test_fails_the_gate(gate: ModuleType) -> None:
    qlever = EXCHANGE_SKIP.format(engine="QLEVER", name="qlever")
    nrese = EXCHANGE_SKIP.format(engine="NRESE", name="nrese")
    report = "\n".join(
        [
            f"SKIPPED [95] tests/x.py:3: {MONGO_SKIP}",
            f"SKIPPED [2] tests/data/test_real_exchange.py:61: {qlever}",
            f"SKIPPED [1] tests/y.py:9: {nrese}",
            "SKIPPED [1] tests/z.py:9: uv is not installed",
            "1700 passed, 4 skipped in 90s",
        ]
    )

    found = gate.forbidden_skips(report)

    assert [line.split(":")[0] for line in found] == [
        "tests/x.py",
        "tests/data/test_real_exchange.py",
        "tests/y.py",
    ]


def test_skips_unrelated_to_the_databases_do_not_fail_the_gate(gate: ModuleType) -> None:
    report = "SKIPPED [1] tests/a.py:1: uv is not installed\n12 passed, 1 skipped in 1s"

    assert gate.forbidden_skips(report) == []


def test_a_mongo_only_run_ignores_exchange_skips(gate: ModuleType) -> None:
    skip = EXCHANGE_SKIP.format(engine="QLEVER", name="qlever")
    report = f"SKIPPED [2] tests/e.py:61: {skip}"

    assert gate.forbidden_skips(report, gate.FORBIDDEN_SKIP_MARKERS[:1]) == []


def test_the_skip_reasons_the_gate_looks_for_are_the_ones_the_suite_writes(
    gate: ModuleType,
) -> None:
    conftest = (REPOSITORY / "server/tests/conftest.py").read_text(encoding="utf-8")
    exchange = (REPOSITORY / "server/tests/data/knowledge/test_real_exchange.py").read_text(
        encoding="utf-8"
    )

    assert "DMW_TEST_MONGO_URL" in conftest
    assert "is not set; this test needs a real MongoDB" in conftest
    assert 'f"DMW_TEST_{engine.upper()}_URL"' in exchange
    assert "Graph Store endpoint" in exchange
    assert {m for m in gate.FORBIDDEN_SKIP_MARKERS if m.startswith("DMW_TEST_Q")} == {
        "DMW_TEST_QLEVER"
    }


def test_the_gate_reads_ports_token_and_mongo_digest_from_the_compose_files(
    gate: ModuleType,
) -> None:
    exchange = gate.Exchange.read((REPOSITORY / "compose.exchange.yml").read_text(encoding="utf-8"))
    mongo = gate.pinned_mongo_image((REPOSITORY / "compose.yaml").read_text(encoding="utf-8"))

    assert (exchange.qlever_port, exchange.nrese_port) == (7019, 7020)
    assert exchange.token == "fictional-exchange-token"  # noqa: S105 - the compose file's fictional token
    assert mongo.startswith("mongo@sha256:")
    assert len(mongo) == len("mongo@sha256:") + 64


def test_a_compose_file_without_a_loopback_port_is_refused(gate: ModuleType) -> None:
    with pytest.raises(gate.GateError, match="no loopback port for qlever"):
        gate.published_port("services:\n  qlever:\n    image: x\n", "qlever")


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


def test_the_plan_names_every_stage_and_a_mongo_only_run_leaves_out_the_exchange(
    gate: ModuleType,
) -> None:
    exchange = gate.Exchange(qlever_port=1, nrese_port=2, token="t")  # noqa: S106 - fictional
    pytest_command = ["uv", "run", "pytest"]

    def steps(*, only_mongo: bool, tests: list[str] | None) -> list[str]:
        arguments = argparse.Namespace(only_mongo=only_mongo, tests=tests)
        result: list[str] = gate.plan(
            arguments, "abc1234", "mongo@sha256:x", "dmw-nrese:t", exchange, pytest_command, ("M",)
        )
        return result

    full = " | ".join(steps(only_mongo=False, tests=None))
    limited = " | ".join(steps(only_mongo=True, tests=["tests/a.py"]))

    assert "just check" in full
    assert "exchange stack" in full
    assert "just check" not in limited
    assert "exchange stack" not in limited
    assert "disposable MongoDB" in limited


# Spec: finding 1 requires cleanup after readiness failure and preserves both failures.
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
