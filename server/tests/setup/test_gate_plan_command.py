"""`just gate --plan` (BV-2, S8 slice 2): the level, its triggers and the lanes a builder's gate
and a merge gate run, printed without starting anything."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
levels: ModuleType = importlib.import_module("gate_runner.levels")
common: ModuleType = importlib.import_module("gate_runner.common")
shards: ModuleType = importlib.import_module("gate_runner.shards")
TABLE: Final = levels.read_table((REPOSITORY / levels.INPUT_FILE).read_text(encoding="utf-8"))
RULES: Final = levels.PathRules(TABLE, TABLE)


# Spec: BV-2 (orchestrator, 30 Oct) and S8 slice 2: `just gate --plan` prints the level, its
# triggers and the lanes a builder's gate and a merge gate run, and starts nothing; --raise
# needs --plan.
def test_plan_prints_the_level_and_the_lanes_each_gate_runs(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    paths = (("server/src/dmw/kernel/dmw-terms.ttl", 4), ("connector/packaging/unix/install.sh", 2))
    # The units name the full commit the change's tip is.
    at_tip = levels.Change("1" * 40, "0" * 40, tuple(levels.ChangedFile(*f) for f in paths))
    monkeypatch.setattr(levels, "classified", lambda: levels.classify(at_tip, RULES))
    monkeypatch.setattr(cli, "local_gate", lambda _arguments: pytest.fail("--plan runs no gate"))
    monkeypatch.setattr(cli, "routed", lambda _arguments: pytest.fail("--plan submits no job"))

    assert cli.main(["--plan"]) == 0
    printed = capsys.readouterr().out
    assert "Level L3." in printed
    assert "contract: server/src/dmw/kernel/dmw-terms.ttl" in printed
    exchange = f"exchange (exchange, server-tests: {common.EXCHANGE_TEST})"
    builder = f"static (db-free-tests, static-checks); {exchange}; packaged (packaged-install)"
    assert f"`just gate` runs: {builder}.\n" in printed
    merge = (
        "static (static-checks); server-api (server-tests: tests/api); server-seeding "
        "(server-tests: tests/seeding tests/seed); server-threads (server-tests: tests/threads); "
        f"server-library (server-tests: {' '.join(shards.SHIPPED_LIBRARY_TESTS)}); "
        "server-content (server-tests: tests/content); "
        "server-containers (server-tests: tests/setup/test_deploy_setup.py "
        "tests/setup/test_disposable_mongo.py); server-rest (server-tests); "
        f"{exchange}; visible-ids (check-visible-ids); packaged (packaged-install)"
    )
    assert f"`just gate --purpose merge` runs: {merge}.\n" in printed
    assert cli.main(["--plan", "--raise", "L1", "--reason", "smaller than it looks"]) == 1
    assert "computed level L3 stands" in capsys.readouterr().err
    assert cli.main(["--raise", "L3", "--reason", "riskier than its paths"]) == 1
    assert "go with --plan" in capsys.readouterr().err
    monkeypatch.setattr(levels, "classified", lambda: None)
    assert cli.main(["--plan"]) == 1
    assert "git fetch origin" in capsys.readouterr().err
