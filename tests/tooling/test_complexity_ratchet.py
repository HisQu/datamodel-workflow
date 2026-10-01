"""The debt gate rejects new/worse functions and can only lower its baseline."""

from copy import deepcopy

import json
from pathlib import Path

import pytest

from scripts import check_complexity as gate


def test_existing_debt_cannot_mask_a_new_function_or_growth() -> None:
    baseline = {"one": gate.Ceiling(maximum=20, reason="reviewed debt")}
    assert gate.regressions({"one": 20}, baseline) == []
    assert gate.regressions({"one": 21, "new": 16}, baseline) == [
        "one: 21 exceeds 20",
        "new: 16 exceeds 0",
    ]
    input_before_rejection = baseline
    before = deepcopy(input_before_rejection)
    with pytest.raises(ValueError):
        gate.reduced_baseline({"one": 21}, input_before_rejection)
    assert input_before_rejection == before


def test_update_removes_resolved_entries_and_lowers_ceilings() -> None:
    baseline = {
        name: gate.Ceiling(maximum=20, reason="reviewed debt")
        for name in ("one", "gone")
    }
    assert gate.reduced_baseline({"one": 18}, baseline) == {
        "one": gate.Ceiling(maximum=18, reason="reviewed debt"),
    }


def test_function_keys_survive_line_moves_and_distinguish_nested_endpoints(
    tmp_path: Path,
) -> None:
    path = tmp_path / "router.py"
    source = (
        "def factory():\n    def endpoint():\n        return 1\n    return endpoint\n"
    )
    path.write_text(source, encoding="utf-8")
    finding = gate.Finding(
        filename=str(path),
        code="C901",
        message="too complex (16 > 15)",
        location={"row": 2, "column": 9},
    )
    original_key = gate.finding_key(finding, tmp_path)
    assert original_key == ("router.py:factory.endpoint:C901", 16)
    path.write_text("\n\n" + source, encoding="utf-8")
    moved = finding.model_copy(update={"location": {"row": 4, "column": 9}})
    assert gate.finding_key(moved, tmp_path) == original_key
    assert gate.finding_key(moved, tmp_path)[0] == "router.py:factory.endpoint:C901"


def test_catch_allowance_is_bound_to_the_actual_handler(tmp_path: Path) -> None:
    path = tmp_path / "boundary.py"
    path.write_text(
        "try:\n    run()\nexcept Exception as error:\n    report(error)\n",
        encoding="utf-8",
    )
    finding = gate.Finding(
        filename=str(path),
        code="BLE001",
        message="broad exception",
        location={"row": 3, "column": 8},
    )
    key, _ = gate.finding_key(finding, tmp_path)
    path.write_text(
        "try:\n    run()\nexcept BaseException as error:\n    report(error)\n",
        encoding="utf-8",
    )
    assert gate.finding_key(finding, tmp_path)[0] != key


def test_ci_mode_is_read_only_and_requires_removing_resolved_debt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline = tmp_path / "baseline.json"
    original = json.dumps({"gone": {"maximum": 20, "reason": "debt"}})
    baseline.write_text(original, encoding="utf-8")
    monkeypatch.setattr(gate, "BASELINE", baseline)
    monkeypatch.setattr(gate, "measure", lambda: {})
    monkeypatch.setattr(gate.sys, "argv", ["check_complexity.py"])
    assert gate.main() == 1
    assert baseline.read_text(encoding="utf-8") == original
    monkeypatch.setattr(gate.sys, "argv", ["check_complexity.py", "--update"])
    assert gate.main() == 0
    assert json.loads(baseline.read_text(encoding="utf-8")) == {}


def _measure_router(tmp_path: Path, source: str) -> dict[str, int]:
    (tmp_path / "src").mkdir()
    (tmp_path / "src/router.py").write_text(source, encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        "[tool.ruff.lint.mccabe]\nmax-complexity = 15\n",
        encoding="utf-8",
    )
    return gate.measure(tmp_path)


def test_many_simple_handlers_do_not_spend_an_assembly_allowance(
    tmp_path: Path,
) -> None:
    handlers = "".join(
        f"    @router.get('/{index}')\n    def endpoint_{index}(value):\n"
        "        if value:\n            return value\n        return None\n"
        for index in range(20)
    )
    assert (
        _measure_router(
            tmp_path,
            "def factory():\n    router = APIRouter()\n"
            + handlers
            + "    return router\n",
        )
        == {}
    )


def test_router_handler_complexity_remains_independently_checked(
    tmp_path: Path,
) -> None:
    branches = "".join(
        f"        if value == {index}:\n            return {index}\n"
        for index in range(18)
    )
    current = _measure_router(
        tmp_path,
        "def factory():\n    router = APIRouter()\n"
        "    @router.get('/')\n    def endpoint(value):\n"
        + branches
        + "    return router\n",
    )
    assert current["src/router.py:factory.endpoint:C901"] > 15
    assert "src/router.py:factory:C901" not in current


def test_inline_noqa_cannot_hide_a_function_regression(tmp_path: Path) -> None:
    branches = "".join(
        f"        if value == {index}:\n            return {index}\n"
        for index in range(18)
    )
    current = _measure_router(
        tmp_path,
        "def factory():\n    router = APIRouter()\n"
        "    @router.get('/')\n"
        "    def endpoint(value):  # noqa: C901, PLR0912\n"
        + branches
        + "    return router\n",
    )
    assert current["src/router.py:factory.endpoint:C901"] > 15
    assert gate.regressions(current, {})


def test_router_assembly_logic_cannot_escape_the_threshold(tmp_path: Path) -> None:
    branches = "".join(
        f"    if value == {index}:\n        return router\n" for index in range(18)
    )
    current = _measure_router(
        tmp_path,
        "def factory(value):\n    router = APIRouter()\n"
        "    @router.get('/')\n    def endpoint():\n        return None\n"
        + branches
        + "    return router\n",
    )
    assert current["src/router.py:factory:C901"] > 15
    assert gate.regressions(current, {})


def test_class_body_effects_are_assembly_logic_not_callable_declarations(
    tmp_path: Path,
) -> None:
    branches = "".join(
        f"        if value == {index}:\n            selected = {index}\n"
        for index in range(18)
    )
    current = _measure_router(
        tmp_path,
        "def factory(value):\n    router = APIRouter()\n"
        "    @router.get('/')\n    def endpoint():\n        return None\n"
        "    class Selection:\n" + branches + "    return router\n",
    )
    assert current["src/router.py:factory:C901"] > 15
    assert gate.regressions(current, {})
