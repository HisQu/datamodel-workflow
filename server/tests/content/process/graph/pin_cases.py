"""Fictional versions that state each kind of pin the seed does not: a declared input's
default, a maintained artifact's build step, a tool step's fixed proposal target, and a
bundled file fixed to a version (audit D1, D2). Built from the seed's own versions."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.artifacts import ArtifactContent, BuiltRecord
from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.definition_values import PinnedItemSelector
from dmw.content.process.skills import BundledArtifact, SkillContent
from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.process.tool_steps import ProposalTarget, ToolStepDefinition
from tests.content.process.graph.process_graph_inputs import fictional_versions, seed_versions
from tests.content.process.graph.process_shape_cases import library_versions, new_version

if TYPE_CHECKING:
    from dmw.content.domain.project_items import ProcessItemVersion


def with_a_default(seed: list[ProcessItemVersion], accepts: BaseType) -> ProcessItemVersion:
    """An agent step whose declared input, of base type `accepts`, defaults to the text of
    another seed version's reference."""
    step = next(
        version
        for version in seed
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, AgentStepDefinition)
    )
    assert isinstance(step.content, StepContent)
    default = next(version for version in seed if version.reference != step.reference)
    glossary = InputDeclaration(
        name="glossary",
        accepts=(TypeRef.of_base(accepts),),
        required=False,
        default=str(default.reference),
        label="Glossary",
        description="",
    )
    definition = step.content.definition.model_copy(update={"declared_inputs": (glossary,)})
    return new_version(step.content.model_copy(update={"definition": definition}))


def maintained_artifact(seed: list[ProcessItemVersion]) -> ProcessItemVersion:
    """A seed artifact as DMW's rebuild writes a maintained one: with the step it was built
    with (ADR-0044)."""
    artifact = next(version for version in seed if isinstance(version.content, ArtifactContent))
    step = next(version for version in seed if isinstance(version.content, StepContent))
    assert isinstance(artifact.content, ArtifactContent)
    built = BuiltRecord(step=str(step.reference), digest=f"sha256-jcs:{'0' * 64}")
    return new_version(artifact.content.model_copy(update={"built": built}))


def proposing_a_successor(versions: list[ProcessItemVersion]) -> ProcessItemVersion:
    """A tool step that proposes its output as the next version of an exact item version."""
    step = next(
        version
        for version in versions
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, ToolStepDefinition)
        and version.content.definition.propose is not None
        and isinstance(version.content.definition.propose.target, ProposalTarget)
    )
    assert isinstance(step.content, StepContent)
    definition = step.content.definition
    assert isinstance(definition, ToolStepDefinition)
    assert definition.propose is not None
    assert isinstance(definition.propose.target, ProposalTarget)
    other = next(version for version in versions if version.reference != step.reference)
    target = definition.propose.target.model_copy(
        update={"item": PinnedItemSelector(version=str(other.reference))}
    )
    propose = definition.propose.model_copy(update={"target": target})
    changed = definition.model_copy(update={"propose": propose})
    return new_version(step.content.model_copy(update={"definition": changed}))


def bundling_a_fixed_file() -> ProcessItemVersion:
    """A library skill whose bundled artifact is fixed to a version."""
    return next(
        version
        for version in library_versions()
        if isinstance(version.content, SkillContent)
        and any(
            isinstance(file, BundledArtifact) and isinstance(file.artifact, PinnedItemSelector)
            for file in version.content.files
        )
    )


def pins_the_seed_lacks() -> tuple[ProcessItemVersion, ...]:
    """One version for each kind of pin the seed and fictional versions do not state."""
    seed = seed_versions()
    return (
        with_a_default(seed, BaseType.ITEM_VERSION),
        maintained_artifact(seed),
        proposing_a_successor([*seed, *fictional_versions()]),
        bundling_a_fixed_file(),
    )
