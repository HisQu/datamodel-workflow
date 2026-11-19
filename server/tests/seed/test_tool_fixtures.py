"""Spec: TR-B1b-01 item 3 (orchestrator, 28 Oct). The connector runs every library tool once in
its real sandbox (connector/test/tools/libraryToolSandbox.test.ts) on the tool's fixture,
`<library seed>/tool-fixtures/<tool file>.json`, which names the tool by its path in the seed.
Every tool of a library seed (its bindings declare the module a library, PG-5) has a fixture,
or an entry with its reason in the baseline beside this file. A fixture is a request the server
could send: every declared parameter, valid for its declaration; every required input; nothing
undeclared; and each input a value of the kind it names, one the tool accepts. Inputs the server
sends by reference (`scopes`) are frozen units and text units; workspace and checkout files are
what the PC owner's folder holds.
"""

from __future__ import annotations

import json
import tomllib
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import ModuleKind, ProjectBindings
from dmw.content.process.tool_parameters import parameter_value_problem
from dmw.content.process.tools import ToolContent, parse_tool
from dmw.content.process.value_kinds import ValueKind, value_problems
from dmw.kernel.digests import sha256_digest
from dmw.seeding.process_seed import read_process_seed
from dmw.seeding.process_seeding import seed_bindings
from dmw.threads.frozen_scopes.models import FrozenUnit

if TYPE_CHECKING:
    from pydantic import JsonValue

SEED: Final = Path(__file__).resolve().parents[2] / "seed"
BASELINE: Final = Path(__file__).with_name("test_tool_fixtures_baseline.toml")
FIXTURES: Final = sorted(SEED.glob("*/tool-fixtures/*.json"))
FIXTURE_FORMAT: Final = "dmw-tool-fixture/1"
FIXTURE_FIELDS: Final = {
    "format",
    "tool",
    "parameters",
    "inputs",
    "scopes",
    "workspace",
    "checkouts",
}
UNCHECKED_INPUT_KINDS: Final = {
    ValueKind.ANNOTATIONS: "An annotations input is the submitted object (label_list and its"
    " annotations, as ontology_slice_tool reads it); value_problems checks the list a tool"
    " produces, and the server has no check of the input form.",
    ValueKind.CHANGE_SET: "A change_set input is the change set and head the step was given,"
    " with the items it changes there (G-C1, change_set_inputs.py); value_problems checks what a"
    " tool produces, and a tool produces a change set only as a staged revision"
    " (output_value_problems).",
}


@cache
def _library_tools() -> frozenset[str]:
    """Every tool of every library seed, by its path below `seed/`."""
    tools: set[str] = set()
    for manifest in sorted(SEED.glob("*/seed.json")):
        seed = read_process_seed(manifest.parent)
        bindings = seed_bindings(seed)
        if bindings is None or not isinstance(bindings.file.content, ArtifactContent):
            continue
        declared = ProjectBindings.model_validate(bindings.file.content.content)
        if declared.module is not ModuleKind.LIBRARY:
            continue
        tools.update(
            item.path.relative_to(SEED).as_posix()
            for item in seed.items
            if isinstance(item.file.content, ToolContent)
        )
    return frozenset(tools)


def _tool_of(path: Path) -> str:
    """The fixture's tool, by its path below `seed/`."""
    return f"{path.parents[1].name}/{json.loads(path.read_text(encoding='utf-8'))['tool']}"


def test_every_library_tool_has_a_fixture_or_a_baseline_entry_with_its_reason() -> None:
    baseline = {
        entry["path"]: entry["reason"]
        for entry in tomllib.loads(BASELINE.read_text(encoding="utf-8"))["tools"]
    }
    fixtures = {_tool_of(path) for path in FIXTURES}

    assert _library_tools(), "the library seeds have tools"
    assert sorted(_library_tools() - fixtures - set(baseline)) == []
    assert sorted((fixtures | set(baseline)) - _library_tools()) == []
    assert sorted(fixtures & set(baseline)) == [], "a tool with a fixture leaves the baseline"
    assert all(reason.strip() for reason in baseline.values())


def _units(scope: dict[str, JsonValue]) -> list[JsonValue]:
    """A scope's units as the text units the tool reads, each a valid frozen unit."""
    units = scope["units"]
    assert isinstance(units, list)
    texts: list[JsonValue] = []
    for unit in units:
        assert isinstance(unit, dict)
        body = str(unit["text"]).encode()
        frozen = FrozenUnit.model_validate(
            {
                "unit": unit["unit"],
                "kind": unit["kind"],
                "text_sha256": sha256_digest(body),
                "size_bytes": len(body),
            }
        )
        texts.append(
            {
                "unit": frozen.unit,
                "text": unit["text"],
                "text_sha256": frozen.text_sha256,
                "source_map": [],
            }
        )
    return texts


@pytest.mark.parametrize("path", FIXTURES, ids=[f"{p.parts[-3]}/{p.stem}" for p in FIXTURES])
def test_a_tool_fixture_is_a_request_the_server_could_send(path: Path) -> None:
    fixture = json.loads(path.read_text(encoding="utf-8"))
    tool = parse_tool((path.parents[1] / fixture["tool"]).read_bytes()).content

    assert fixture["format"] == FIXTURE_FORMAT
    assert set(fixture) <= FIXTURE_FIELDS
    parameters = fixture["parameters"]
    assert set(parameters) == set(tool.parameters), (
        "every declared parameter, as the server fills defaults in"
    )
    for name, value in parameters.items():
        assert parameter_value_problem(tool.parameters[name], value) is None, name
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
