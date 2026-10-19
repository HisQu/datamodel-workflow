"""Capability overrides: a team's reviewed assertions about what models can do
(capabilities.md CAP-4, `dmw-capability-overrides/1`).

An override is data, versioned and reviewed like any item, so a project's judgement about
models is visible and every Thread records the override version it relied on. It comes
first when module C resolves a capability: it is deliberate, named and recorded.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import Field, StrictBool, StrictInt, StringConstraints, model_validator

from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    KeyName,
)
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary

OverrideGlob = Annotated[str, StringConstraints(min_length=1, max_length=200, pattern=r"^\S+$")]
"""`*` and `?` over the whole text; `*` alone matches anything."""
OverrideText = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class OverrideRouteKind(StrEnum):
    AGENT = "agent"
    API_KEY = "api_key"


class CapabilityOverrideEntry(DefinitionModel):
    route_kind: OverrideRouteKind
    route_match: OverrideGlob
    """Over the agent's own name (from ACP `initialize`) or the API's base URL host, so an
    override speaks for the same agent or provider on every host's PC."""
    model_match: OverrideGlob
    """Over the model ID; `*` also matches an agent's default model."""
    key: KeyName
    value: StrictBool | StrictInt | OverrideText
    note: DefinitionText
    """Why the team asserts this; shown wherever the override decides."""


class CapabilityOverridesContent(DefinitionModel):
    kind: Literal["capability_overrides"]
    name: ItemName
    description: DefinitionText
    entries: tuple[CapabilityOverrideEntry, ...] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def _one_value_per_claim(self) -> Self:
        values: dict[tuple[str, str, str, str], bool | int | str] = {}
        for entry in self.entries:
            claim = (entry.route_kind.value, entry.route_match, entry.model_match, entry.key)
            if claim in values and values[claim] != entry.value:
                message = (
                    f"entries assert two values of '{entry.key}' for "
                    f"{entry.route_match} / {entry.model_match}"
                )
                raise ValueError(message)
            values[claim] = entry.value
        return self

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.CAPABILITY_OVERRIDES


def override_problems(
    content: CapabilityOverridesContent, vocabulary: CapabilityVocabulary
) -> list[tuple[int, str]]:
    """(entry index, message) for every entry the vocabulary cannot take."""
    problems: list[tuple[int, str]] = []
    for index, entry in enumerate(content.entries):
        definition = vocabulary.definition(entry.key)
        if definition is None:
            problems.append((index, f"No capability '{entry.key}' is in the vocabulary."))
        elif not definition.value_type.accepts(entry.value):
            problems.append((index, f"'{entry.key}' takes a {definition.value_type.value} value."))
    return problems
