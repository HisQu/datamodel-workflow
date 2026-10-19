"""What a step requires of a model: a list of capability requirements (capabilities.md
CAP-5).

`dmw-step/2` replaces `/1`'s fixed `required_capabilities` object with `requirements`,
each `{capability, equals}` or `{capability, at_least}`. A `/1` object maps to it one to
one. A requirement names a key of the configured capability vocabulary; one on any other
key, or with a value of the wrong type, is a definition problem (W-12). Module C matches
requirements against discovered facts and reviewed overrides.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import Field

from dmw.content.process.definition_values import DefinitionModel, KeyName

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.capability_vocabulary import CapabilityVocabulary


class CapabilityKey(StrEnum):
    """The keys content's own rules name: `dmw-step/1`'s flags and context size, and the
    `tools` W-10 asks of steps with tools or structured output."""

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
    """`dmw-step/1`'s stored object; read only to turn it into requirements."""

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


def requirement_problems(
    requirements: Sequence[CapabilityRequirement], vocabulary: CapabilityVocabulary
) -> tuple[str, ...]:
    """Requirements the vocabulary cannot check, and keys named twice."""
    problems: list[str] = []
    seen: set[str] = set()
    for requirement in requirements:
        key = requirement.capability
        if key in seen:
            problems.append(f"Capability '{key}' is required twice.")
        seen.add(key)
        problem = (
            vocabulary.requirement_problem(key, at_least=True, value=requirement.at_least)
            if isinstance(requirement, AtLeastRequirement)
            else vocabulary.requirement_problem(key, at_least=False, value=requirement.equals)
        )
        if problem is not None:
            problems.append(problem)
    return tuple(problems)


def requires(requirements: Sequence[CapabilityRequirement], key: CapabilityKey) -> bool:
    return any(
        requirement.capability == key.value
        and isinstance(requirement, EqualsRequirement)
        and requirement.equals is True
        for requirement in requirements
    )
