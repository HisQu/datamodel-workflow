"""Published tool schemas: agents read every type of a tool, its unions included (X-1).

Codex compacts an MCP input schema larger than 5,000 bytes: it drops descriptions, then the
`$defs`, then deep objects. Today's `propose_change_set` lost its edit union that way and
reached the model as `edits: Array<unknown>`. These tests defend the projection
`tools/list` serves instead (mcp-endpoint.md, Published schemas).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final, Literal

import pytest
from pydantic import BaseModel, Field

from dmw.api.mcp.client_schemas import client_schema, type_bytes
from dmw.api.mcp.tool_framework import ToolScope
from dmw.api.mcp.tools.registry import MCP_TOOLS
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.config import load_settings
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from pydantic import JsonValue

_LIBRARY_STEPS: Final = Path(__file__).resolve().parents[3] / "seed/library/items/steps"
_OPERATIONS: Final = {"create", "replace", "patch_rdf", "remove", "derive"}
_PROCESS_ASSISTANTS: Final = frozenset(
    {"Talk to the process assistant", "Propose the process change"}
)
"""The process assistant's steps, which may change nine or ten kinds: their largest kinds are
left out by design."""


def _budget() -> int:
    """The shipped budget, read inside a test: at collection, the autouse fixture that
    clears DMW_ variables hasn't run, and the gate's exchange variables would be refused."""
    return load_settings(
        local_configuration_file=None
    ).threads.mcp_endpoint.maximum_tool_input_type_bytes


def _scope(kinds: Sequence[str] = ()) -> ToolScope:
    return ToolScope(item_kinds=frozenset(kinds), maximum_input_type_bytes=_budget())


def _proposing_steps() -> list[tuple[str, tuple[str, ...]]]:
    """Each library step whose result is a change set, with the item kinds it may change."""
    steps = []
    for path in sorted(_LIBRARY_STEPS.glob("*.json")):
        step = json.loads(path.read_text(encoding="utf-8"))
        output = step.get("output") or {}
        if output.get("kind") == "change_set":
            steps.append((str(step["name"]), tuple(output["allowed_item_kinds"])))
    return steps


def _nodes(node: object) -> Iterator[Mapping[str, JsonValue]]:
    if isinstance(node, list):
        for item in node:
            yield from _nodes(item)
    elif isinstance(node, dict):
        yield node
        for key, value in node.items():
            if key in {"properties", "$defs"} and isinstance(value, dict):
                for schema in value.values():
                    yield from _nodes(schema)
            else:
                yield from _nodes(value)


def _content_branches(schema: Mapping[str, JsonValue]) -> dict[str, bool]:
    """Each item kind `propose_change_set`'s content offers: typed, or left out."""
    return {
        str(at(branch, "properties", "kind", "const")): at(branch, "additionalProperties")
        is not True
        for branch in each(schema, "$defs", "ItemContent", "anyOf")
    }


def _edit_operations(schema: Mapping[str, JsonValue]) -> set[object]:
    return {
        at(branch, "properties", "operation", "const")
        for branch in each(schema, "properties", "edits", "items", "anyOf")
    }


@pytest.mark.parametrize("name", sorted(MCP_TOOLS))
def test_every_published_input_schema_keeps_its_types_within_the_budget(name: str) -> None:
    schema = MCP_TOOLS[name].descriptor(_scope())["inputSchema"]
    assert isinstance(schema, dict)
    assert type_bytes(schema) <= _budget()
    keywords = {key for node in _nodes(schema) for key in node}
    assert not keywords & {"oneOf", "discriminator", "title"}, "the client projection"
    definitions = schema.get("$defs", {})
    assert isinstance(definitions, dict)
    for node in _nodes(schema):
        reference = node.get("$ref")
        if reference is not None:
            assert isinstance(reference, str)
            assert reference.removeprefix("#/$defs/") in definitions, reference


@pytest.mark.parametrize(("step", "kinds"), _proposing_steps())
def test_each_library_proposal_shows_the_agent_every_edit_and_kind_it_may_make(
    step: str, kinds: tuple[str, ...]
) -> None:
    """The step's agent sees the five edit operations (PK-12 added `derive`) and only the
    kinds it may change, each with its full type; only the process assistant's largest kinds
    are left out."""
    schema = MCP_TOOLS["propose_change_set"].descriptor(_scope(kinds))["inputSchema"]
    assert isinstance(schema, dict)
    assert type_bytes(schema) <= _budget()
    assert _edit_operations(schema) == _OPERATIONS
    offered = _content_branches(schema)
    assert set(offered) == set(kinds)
    if step not in _PROCESS_ASSISTANTS:
        assert all(offered.values()), offered
    else:
        assert any(offered.values()), offered


def test_a_session_that_names_no_kinds_sees_every_kind() -> None:
    schema = MCP_TOOLS["propose_change_set"].descriptor(_scope())["inputSchema"]
    assert isinstance(schema, dict)
    assert set(_content_branches(schema)) == {kind.value for kind in ProjectItemKind}


class FictionalCat(BaseModel):
    """A fictional cat."""

    kind: Literal["cat"]
    title: str
    """A property may be called `title`."""


class FictionalDog(BaseModel):
    """A fictional dog with a long pedigree."""

    kind: Literal["dog"]
    pedigree: list[str] = Field(min_length=1)
    kennel: str
    breeder: str
    champion_titles: list[str]
    vaccinations: list[str]


type FictionalPet = Annotated[FictionalCat | FictionalDog, Field(discriminator="kind")]


class FictionalAdoption(BaseModel):
    """Adopt a pet."""

    operation: Literal["adopt"]
    pet: FictionalPet


class FictionalSwap(BaseModel):
    """Swap a pet for another."""

    operation: Literal["swap"]
    pet: FictionalPet
    returned: str


type FictionalAction = Annotated[
    FictionalAdoption | FictionalSwap, Field(discriminator="operation")
]


class FictionalTree(BaseModel):
    """A fictional tree."""

    children: list[FictionalTree]


class FictionalRequest(BaseModel):
    actions: list[FictionalAction]
    tree: FictionalTree


def test_projection_writes_a_shared_union_once_and_the_rest_inline() -> None:
    published = client_schema(FictionalRequest.model_json_schema())
    assert set(at(published, "$defs")) == {"FictionalPet"}  # type: ignore[call-overload]
    keywords = {key for node in _nodes(published) for key in node}
    assert not keywords & {"oneOf", "discriminator", "title"}
    cat = next(node for node in _nodes(published) if node.get("description") == "A fictional cat.")
    assert set(at(cat, "properties")) == {"kind", "title"}  # type: ignore[call-overload]
    assert at(published, "properties", "tree", "properties", "children", "items") == {
        "description": "The same shape as the enclosing fictional tree."
    }


def test_over_the_budget_the_largest_nested_branch_is_left_out_not_a_top_level_choice() -> None:
    schema = FictionalRequest.model_json_schema()
    whole = client_schema(schema)
    published = client_schema(
        schema, maximum_type_bytes=type_bytes(whole) - 1, omitted_shape="Read a dog for it."
    )
    actions = each(published, "properties", "actions", "items", "anyOf")
    assert [at(action, "properties", "operation", "const") for action in actions] == [
        "adopt",
        "swap",
    ]
    cat, dog = each(published, "$defs", "FictionalPet", "anyOf")
    assert set(at(cat, "properties")) == {"kind", "title"}  # type: ignore[call-overload]
    assert dog == {
        "type": "object",
        "properties": {"kind": {"const": "dog", "type": "string"}},
        "required": ["kind"],
        "additionalProperties": True,
        "description": "A fictional dog with a long pedigree. Read a dog for it.",
    }
