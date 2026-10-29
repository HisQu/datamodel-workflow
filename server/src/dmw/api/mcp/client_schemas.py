"""Tool schemas as agents read them (mcp-endpoint.md, Published schemas).

An agent fits each tool's input schema into its model's tool declaration within a budget.
Codex compacts an MCP input schema larger than 5,000 bytes of its type and descriptions:
first it drops the descriptions, then the `$defs` (each `$ref` becomes "anything"), then
every object deeper than three levels (openai/codex `tools/src/json_schema/compaction.rs`;
`mcp_servers.<name>.tool_input_schema_max_bytes` changes the budget). The 74 KB edit union of
`propose_change_set` lost its `$defs` that way and reached the model as
`edits: Array<unknown>`, so agents guessed the edit shape (X-1). DMW therefore publishes a
projection of each tool's Pydantic schema, made from the same models:

- Local `$ref`s are inlined, so a client's reference budget isn't spent and clients without
  `$ref` read them too. A union that two or more definitions use stays one definition, so
  it is written once: the item content that `create` and `replace` both take. A type that
  contains itself is written out once, then named.
- `oneOf` becomes `anyOf` and the OpenAPI `discriminator` keyword goes. The branches differ
  by their discriminator's constant, so a value still matches exactly one, and clients that
  take only `anyOf` read them (OpenAI's strict function schemas, Gemini).
- Pydantic's generated `title`s go; descriptions stay.
- When the schema's type (`type_bytes`) is over the endpoint's budget, the largest branch of
  a union inside another union's branch is published as an object with its discriminator
  alone and the tool's hint where its shape is shown, until it fits. A tool's own choices,
  the unions outside any branch, are always written out: `propose_change_set` keeps its
  edit operations and leaves out the content of its largest item kinds. Within the budget a
  client that drops descriptions still has every type.

Calls are still validated against the full model (`McpTool.validate`).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, Self

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from pydantic import JsonValue

_DEFINITIONS: Final = "$defs"
_REFERENCE_PREFIX: Final = f"#/{_DEFINITIONS}/"
_ROOT: Final = ""
_LEFT_OUT: Final = frozenset({"title", "discriminator"})
_UNIONS: Final = ("oneOf", "anyOf")
_NAMED_SCHEMAS: Final = frozenset({"properties", _DEFINITIONS})
"""Keywords whose value maps names to schemas: the names are not keywords."""
_TYPE_KEYWORDS: Final = frozenset(
    {
        "type",
        "properties",
        "required",
        "items",
        "prefixItems",
        "enum",
        "const",
        "anyOf",
        "oneOf",
        "allOf",
        "additionalProperties",
        "$ref",
        _DEFINITIONS,
    }
)
"""What a client renders into a declaration's type: no annotations, no value limits."""
_WORD_START: Final = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def type_bytes(schema: Mapping[str, JsonValue]) -> int:
    """The size of the schema's type as compact UTF-8 JSON, the part a client keeps when it
    drops descriptions to fit its budget."""
    return len(compact_json_text(_type_of(schema)).encode())


def client_schema(
    schema: Mapping[str, JsonValue],
    *,
    maximum_type_bytes: int | None = None,
    omitted_shape: str = "",
) -> dict[str, JsonValue]:
    """The projection of a Pydantic JSON Schema that agents read, with its type within
    `maximum_type_bytes` when the largest nested union branches can be left out;
    `omitted_shape` says where to read a left-out branch's shape."""
    definitions = _definitions(schema)
    projection = _Projection(
        definitions=definitions,
        shared=_shared_unions(schema, definitions),
        omitted_shape=omitted_shape,
    )
    root = {key: value for key, value in schema.items() if key != _DEFINITIONS}
    while True:
        published = projection.publish(root)
        if maximum_type_bytes is None or type_bytes(published) <= maximum_type_bytes:
            return published
        candidates = {
            name: size
            for name, size in projection.branch_sizes.items()
            if name not in projection.omitted
        }
        if not candidates:
            return published
        projection.omitted.add(max(candidates, key=lambda name: (candidates[name], name)))


def union_branches_only(
    schema: Mapping[str, JsonValue], *, discriminating: frozenset[str], kept: frozenset[str]
) -> dict[str, JsonValue]:
    """`schema` with the discriminated union over exactly `discriminating` keeping the
    branches of `kept` alone; unchanged when no union discriminates by those values."""
    narrowed: dict[str, JsonValue] = {}
    for name, definition in _definitions(schema).items():
        union = _Union.of(definition)
        if union is None or frozenset(union.values) != discriminating:
            narrowed[name] = dict(definition)
            continue
        values = sorted(kept & discriminating)
        references = {union.values[value] for value in values}
        narrowed[name] = {
            **definition,
            "oneOf": [branch for branch in union.branches if _reference_of(branch) in references],
            "discriminator": {
                "propertyName": union.property_name,
                "mapping": {value: union.values[value] for value in values},
            },
        }
    return {**schema, _DEFINITIONS: narrowed}


@dataclass(frozen=True, slots=True)
class _Union:
    """A discriminated union as Pydantic writes it: `oneOf` with a `discriminator` mapping."""

    property_name: str
    values: Mapping[str, str]
    """Each branch's reference by its discriminator value."""
    branches: list[JsonValue]

    @classmethod
    def of(cls, node: Mapping[str, JsonValue]) -> Self | None:
        branches = node.get("oneOf")
        discriminator = node.get("discriminator")
        if not isinstance(branches, list) or not isinstance(discriminator, Mapping):
            return None
        property_name = discriminator.get("propertyName")
        mapping = discriminator.get("mapping")
        if not isinstance(property_name, str) or not isinstance(mapping, Mapping):
            return None
        return cls(
            property_name=property_name,
            values={str(value): str(reference) for value, reference in mapping.items()},
            branches=branches,
        )


@dataclass(slots=True)
class _Projection:
    definitions: Mapping[str, Mapping[str, JsonValue]]
    shared: frozenset[str]
    """Unions written once, under `$defs`."""
    omitted_shape: str
    omitted: set[str] = field(default_factory=set)
    """Union branches published by their discriminator alone."""
    branch_sizes: dict[str, int] = field(default_factory=dict)
    """Each branch of a nested union, by its type's size as written in the last pass."""
    unions_entered: int = 0
    """How many union branches enclose the node being written."""
    referenced: dict[str, int] = field(default_factory=dict)
    """The shared unions the last pass referred to, each by its fewest enclosing branches."""

    def publish(self, root: Mapping[str, JsonValue]) -> dict[str, JsonValue]:
        self.branch_sizes.clear()
        self.referenced.clear()
        self.unions_entered = 0
        published = self.object(root, frozenset())
        written: dict[str, JsonValue] = {}
        while pending := [name for name in self.referenced if name not in written]:
            for name in pending:
                self.unions_entered = self.referenced[name]
                written[name] = self.object(self.definitions[name], frozenset({name}))
        self.unions_entered = 0
        if written:
            published[_DEFINITIONS] = {name: written[name] for name in sorted(written)}
        return published

    def value(self, node: JsonValue, expanding: frozenset[str]) -> JsonValue:
        if isinstance(node, list):
            return [self.value(item, expanding) for item in node]
        if isinstance(node, Mapping):
            return self.object(node, expanding)
        return node

    def object(
        self, node: Mapping[str, JsonValue], expanding: frozenset[str]
    ) -> dict[str, JsonValue]:
        name = _definition_name(_reference_of(node))
        if name is not None and name in self.definitions:
            # The reference's own keywords, such as its description, win over the target's.
            siblings = self.object({k: v for k, v in node.items() if k != "$ref"}, expanding)
            if name in self.shared:
                depth = min(self.referenced.get(name, self.unions_entered), self.unions_entered)
                self.referenced[name] = depth
                return {"$ref": f"{_REFERENCE_PREFIX}{name}", **siblings}
            if name in expanding:
                return {
                    "description": f"The same shape as the enclosing {_words(name)}.",
                    **siblings,
                }
            return {**self.object(self.definitions[name], expanding | {name}), **siblings}
        union = _Union.of(node)
        published: dict[str, JsonValue] = {}
        for key, value in node.items():
            if key in _LEFT_OUT:
                continue
            if key == "oneOf":
                published["anyOf"] = (
                    self._branches(union, expanding)
                    if union is not None
                    else self.value(value, expanding)
                )
            elif key in _NAMED_SCHEMAS and isinstance(value, Mapping):
                # Property names, not keywords: a property may be called `title`.
                published[key] = {
                    property_name: self.value(schema, expanding)
                    for property_name, schema in value.items()
                }
            else:
                published[key] = self.value(value, expanding)
        return published

    def _branches(self, union: _Union, expanding: frozenset[str]) -> list[JsonValue]:
        """A union's branches, each written out or, if omitted, as its discriminator
        constant with the branch's description and the tool's hint."""
        values = {reference: value for value, reference in union.values.items()}
        nested = self.unions_entered > 0
        published: list[JsonValue] = []
        self.unions_entered += 1
        for branch in union.branches:
            reference = _reference_of(branch)
            name = _definition_name(reference)
            if not nested or reference not in values or name is None or name in expanding:
                published.append(self.value(branch, expanding))
            elif name in self.omitted:
                published.append(self._omitted(name, union.property_name, values[reference]))
            else:
                written = self.value(branch, expanding)
                size = type_bytes(written) if isinstance(written, dict) else 0
                self.branch_sizes[name] = max(self.branch_sizes.get(name, 0), size)
                published.append(written)
        self.unions_entered -= 1
        return published

    def _omitted(self, name: str, property_name: str, value: str) -> dict[str, JsonValue]:
        described = self.definitions[name].get("description")
        description = " ".join(
            part for part in (described, self.omitted_shape) if isinstance(part, str) and part
        )
        stub: dict[str, JsonValue] = {
            "type": "object",
            "properties": {property_name: {"const": value, "type": "string"}},
            "required": [property_name],
            "additionalProperties": True,
        }
        if description:
            stub["description"] = description
        return stub


def _shared_unions(
    schema: Mapping[str, JsonValue], definitions: Mapping[str, Mapping[str, JsonValue]]
) -> frozenset[str]:
    """The unions that two or more definitions (or a definition and the root) refer to."""
    referrers: dict[str, set[str]] = {}
    for owner, node in ((_ROOT, schema), *definitions.items()):
        for name in _references_in(node, top=True):
            referrers.setdefault(name, set()).add(owner)
    return frozenset(
        name
        for name, owners in referrers.items()
        if len(owners) > 1
        and name in definitions
        and any(key in definitions[name] for key in _UNIONS)
    )


def _references_in(node: JsonValue | Mapping[str, JsonValue], *, top: bool = False) -> set[str]:
    """The definitions a schema refers to directly, not through another definition."""
    if isinstance(node, list):
        return {name for item in node for name in _references_in(item)}
    if not isinstance(node, Mapping):
        return set()
    names = {name} if (name := _definition_name(_reference_of(node))) is not None else set()
    for key, value in node.items():
        if top and key == _DEFINITIONS:
            continue
        if key in _NAMED_SCHEMAS and isinstance(value, Mapping):
            names.update(name for schema in value.values() for name in _references_in(schema))
        else:
            names.update(_references_in(value))
    return names


def _type_of(node: JsonValue | Mapping[str, JsonValue]) -> JsonValue:
    if isinstance(node, list):
        return [_type_of(item) for item in node]
    if not isinstance(node, Mapping):
        return node
    kept: dict[str, JsonValue] = {}
    for key, value in node.items():
        if key not in _TYPE_KEYWORDS:
            continue
        if key in _NAMED_SCHEMAS and isinstance(value, Mapping):
            kept[key] = {name: _type_of(schema) for name, schema in value.items()}
        else:
            kept[key] = _type_of(value)
    return kept


def _definitions(schema: Mapping[str, JsonValue]) -> dict[str, Mapping[str, JsonValue]]:
    definitions = schema.get(_DEFINITIONS)
    if not isinstance(definitions, Mapping):
        return {}
    return {
        name: definition
        for name, definition in definitions.items()
        if isinstance(definition, Mapping)
    }


def _reference_of(node: JsonValue | Mapping[str, JsonValue]) -> str | None:
    reference = node.get("$ref") if isinstance(node, Mapping) else None
    return reference if isinstance(reference, str) else None


def _definition_name(reference: str | None) -> str | None:
    if reference is None or not reference.startswith(_REFERENCE_PREFIX):
        return None
    return reference.removeprefix(_REFERENCE_PREFIX)


def _words(name: str) -> str:
    return _WORD_START.sub(" ", name).lower()
