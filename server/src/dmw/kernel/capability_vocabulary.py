"""The capability vocabulary: which capability keys exist and what kind of value each has
(capabilities.md CAP-5).

The vocabulary is configuration, not code: a new capability is one more entry in
`[content.capability_vocabulary]`. Module B checks requirements and overrides against it;
module C resolves facts and matches requirements with it. A discovered key outside it is
kept and shown, and becomes usable by adding it here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


class CapabilityValueType(StrEnum):
    BOOLEAN = "boolean"
    INTEGER = "integer"
    STRING = "string"

    def accepts(self, value: bool | int | str) -> bool:  # noqa: FBT001 - a fact's value
        match self:
            case CapabilityValueType.BOOLEAN:
                return isinstance(value, bool)
            case CapabilityValueType.INTEGER:
                return isinstance(value, int) and not isinstance(value, bool)
            case CapabilityValueType.STRING:
                return isinstance(value, str)


@dataclass(frozen=True, slots=True)
class CapabilityDefinition:
    key: str
    value_type: CapabilityValueType
    description: str
    met_by_any: tuple[str, ...]
    """Boolean keys only: `equals: true` is also met when one of these keys resolves to
    true (W-10: skills reach an agent natively or through DMW's MCP, so `skills` is met by
    `native_skills` or `tools`)."""


@dataclass(frozen=True, slots=True)
class CapabilityVocabulary:
    definitions: Mapping[str, CapabilityDefinition]

    def definition(self, key: str) -> CapabilityDefinition | None:
        return self.definitions.get(key)

    def requirement_problem(
        self, key: str, *, at_least: bool, value: bool | int | str
    ) -> str | None:
        """Why a requirement on `key` cannot be checked, or `None`."""
        definition = self.definitions.get(key)
        if definition is None:
            return f"No capability '{key}' is in the vocabulary."
        if at_least:
            if definition.value_type is not CapabilityValueType.INTEGER:
                kind = definition.value_type.value
                return f"'{key}' is a {kind}; at_least needs an integer capability."
            return None
        if not definition.value_type.accepts(value):
            return f"'{key}' takes a {definition.value_type.value} value."
        return None
