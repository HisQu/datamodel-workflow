"""Spec: TR-B1b-01 item 3 (orchestrator, 28 Oct). The connector runs every library tool once in
its real sandbox (connector/test/tools/libraryToolSandbox.test.ts) on the tool's fixture,
`seed/<library>/tool-fixtures/<tool file>.json`. A fixture is a request the server could send:
every declared parameter, valid for its declaration; every required input; nothing undeclared;
and each input a value of the kind it names, one the tool accepts. Inputs the server sends by
reference (`scopes`) are text units; workspace and checkout files are what the PC owner's folder
holds.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parameter_value_problem, parse_tool
from dmw.content.process.value_kinds import ValueKind, value_problems

if TYPE_CHECKING:
    from pydantic import JsonValue

SEED: Final = Path(__file__).resolve().parents[2] / "seed"
FIXTURES: Final = sorted(SEED.glob("*/tool-fixtures/*.json"))
FIXTURE_FORMAT: Final = "dmw-tool-fixture/1"
FIXTURE_FIELDS: Final = {"format", "parameters", "inputs", "scopes", "workspace", "checkouts"}
FROZEN_UNIT_KINDS: Final = {"document", "segment", "item", "term", "statement"}
UNCHECKED_INPUT_KINDS: Final = {
    ValueKind.ANNOTATIONS: "An annotations input is the submitted object (label_list and its"
    " annotations, as ontology_slice_tool reads it); value_problems checks the list a tool"
    " produces, and the server has no check of the input form.",
}


def _units(scope: dict[str, JsonValue]) -> list[JsonValue]:
    """A scope's units as the text units the tool reads, one body each."""
    units = scope["units"]
    assert isinstance(units, list)
    return [
        {
            "unit": unit["unit"],
            "text": unit["text"],
            "text_sha256": "sha256:" + hashlib.sha256(str(unit["text"]).encode()).hexdigest(),
            "source_map": [],
        }
        for unit in units
        if isinstance(unit, dict)
    ]


@pytest.mark.parametrize("path", FIXTURES, ids=[f"{p.parts[-3]}/{p.stem}" for p in FIXTURES])
def test_a_tool_fixture_is_a_request_the_server_could_send(path: Path) -> None:
    fixture = json.loads(path.read_text(encoding="utf-8"))
    tool = parse_tool((path.parents[1] / "items" / "tools" / path.stem).read_bytes()).content

    assert fixture["format"] == FIXTURE_FORMAT
    assert set(fixture) <= FIXTURE_FIELDS
    parameters = fixture["parameters"]
    assert set(parameters) == set(tool.parameters), (
        "every declared parameter, as the server fills defaults in"
    )
    for name, value in parameters.items():
        assert parameter_value_problem(tool.parameters[name], value) is None, name
    for scope in fixture.get("scopes", {}).values():
        assert {unit["kind"] for unit in scope["units"]} <= FROZEN_UNIT_KINDS
    values = {
        **{
            name: (ValueKind(given["kind"]), given["value"])
            for name, given in fixture["inputs"].items()
        },
        **{
            name: (ValueKind.TEXT_UNITS, _units(scope))
            for name, scope in fixture.get("scopes", {}).items()
        },
    }
    assert set(values) <= set(tool.inputs), "nothing undeclared"
    assert {name for name, declared in tool.inputs.items() if declared.required} <= set(values)
    for name, (kind, value) in values.items():
        assert kind in tool.inputs[name].accepts, name
        if kind not in UNCHECKED_INPUT_KINDS:
            assert value_problems(kind, value) == (), name
