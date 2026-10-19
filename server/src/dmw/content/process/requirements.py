"""What a step requires of a model: a list of capability requirements (capabilities.md
CAP-5).

`dmw-step/2` replaces `/1`'s fixed `required_capabilities` object with `requirements`,
each `{capability, equals}` or `{capability, at_least}`. A `/1` object maps to it one to
one. Until capability facts are discovered (wave 2), the runner matches the keys today's
matching knows; `required_capabilities` turns a list into that matching input, and a
requirement on any other key is a definition problem.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import Field

from dmw.content.process.definition_values import DefinitionModel, KeyName

if TYPE_CHECKING:
    from collections.abc import Sequence


class CapabilityKey(StrEnum):
    """The keys today's route matching knows (threads T-4)."""

    TEXT = "text"
    REASONING = "reasoning"
    TOOLS = "tools"
    SKILLS = "skills"
    IMAGE_INPUT = "image_input"
    CONTEXT_TOKENS = "context_tokens"


class EqualsRequirement(DefinitionModel):
    capability: KeyName
    equals: bool | int | str


class AtLeastRequirement(DefinitionModel):
    capability: KeyName
    at_least: Annotated[int, Field(ge=0)]


type CapabilityRequirement = EqualsRequirement | AtLeastRequirement
"""Told apart by `equals` or `at_least`; an open key so the vocabulary can grow by
configuration (CAP-5)."""


class RequiredCapabilities(DefinitionModel):
    """The matching input of today's route check, and `dmw-step/1`'s stored object."""

    text: bool
    reasoning: bool
    tools: bool
    skills: bool
    image_input: bool
    minimum_context_tokens: Annotated[int, Field(ge=1)] | None


NO_REQUIREMENTS: Final = RequiredCapabilities(
    text=False,
    reasoning=False,
    tools=False,
    skills=False,
    image_input=False,
    minimum_context_tokens=None,
)


def requirements_of_version_1(
    capabilities: RequiredCapabilities,
) -> tuple[CapabilityRequirement, ...]:
    """A `/1` object as `/2` requirements: each true flag as `equals: true`, the minimum
    context as `context_tokens at_least`."""
    flags = capabilities.model_dump(exclude={"minimum_context_tokens"})
    requirements: list[CapabilityRequirement] = [
        EqualsRequirement(capability=key, equals=True) for key, value in flags.items() if value
    ]
    if capabilities.minimum_context_tokens is not None:
        requirements.append(
            AtLeastRequirement(
                capability=CapabilityKey.CONTEXT_TOKENS.value,
                at_least=capabilities.minimum_context_tokens,
            )
        )
    return tuple(requirements)


def requirement_problems(requirements: Sequence[CapabilityRequirement]) -> tuple[str, ...]:
    """Requirements today's matching cannot check, and keys named twice."""
    problems: list[str] = []
    seen: set[str] = set()
    for requirement in requirements:
        key = requirement.capability
        if key in seen:
            problems.append(f"Capability '{key}' is required twice.")
        seen.add(key)
        if key not in CapabilityKey.__members__.values():
            problems.append(f"No capability '{key}' is known.")
        elif key == CapabilityKey.CONTEXT_TOKENS:
            if not isinstance(requirement, AtLeastRequirement):
                problems.append("'context_tokens' is required with at_least.")
        elif not (isinstance(requirement, EqualsRequirement) and requirement.equals is True):
            problems.append(f"'{key}' is required with equals: true.")
    return tuple(problems)


def requires(requirements: Sequence[CapabilityRequirement], key: CapabilityKey) -> bool:
    return any(
        requirement.capability == key.value
        and isinstance(requirement, EqualsRequirement)
        and requirement.equals is True
        for requirement in requirements
    )


def required_capabilities(
    requirements: Sequence[CapabilityRequirement],
) -> RequiredCapabilities:
    """The matching input for the keys today's matching knows."""
    minimum_context = next(
        (
            requirement.at_least
            for requirement in requirements
            if isinstance(requirement, AtLeastRequirement)
            and requirement.capability == CapabilityKey.CONTEXT_TOKENS.value
        ),
        None,
    )
    return RequiredCapabilities(
        text=requires(requirements, CapabilityKey.TEXT),
        reasoning=requires(requirements, CapabilityKey.REASONING),
        tools=requires(requirements, CapabilityKey.TOOLS),
        skills=requires(requirements, CapabilityKey.SKILLS),
        image_input=requires(requirements, CapabilityKey.IMAGE_INPUT),
        minimum_context_tokens=minimum_context or None,
    )
