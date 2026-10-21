"""What the cross-item definition checks read, and what they report (W-12)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.content.process.bindings import ModuleKind
from dmw.content.process.requirements import requirement_problems
from dmw.content.process.vocabulary_types import no_model_classes
from dmw.kernel.config import shipped_capability_vocabulary
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.requirements import CapabilityRequirement
    from dmw.content.process.vocabulary_types import ModelClasses
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary
    from dmw.kernel.ids import ItemId


@dataclass(frozen=True, slots=True)
class DefinitionProblem:
    path: str
    message: str


@dataclass(frozen=True, slots=True)
class ResolvedItem:
    """What a pinned reference resolved to: its kind, and its content if it is a
    definition (`None` for other kinds)."""

    kind: ProjectItemKind
    definition: ProcessContent | None


type ItemResolver = Callable[[VersionRef], ResolvedItem | None]
"""Finds an item version in the repository, or among the files of the commit being made."""

type ItemLookup = Callable[[ProjectItemKind, ItemId], bool]
"""Whether an item of a kind exists in the tree the definitions are checked against."""


@dataclass(frozen=True, slots=True)
class DefinitionContext:
    """What the checks read: pinned versions, current items, the catalogue, limits and the
    capability vocabulary."""

    resolve: ItemResolver
    item_exists: ItemLookup
    catalogue: StepCatalogue
    maximum_workflow_depth: int
    vocabulary: CapabilityVocabulary = field(default_factory=shipped_capability_vocabulary)
    module: ModuleKind = ModuleKind.PROJECT
    """What the definitions' project is (its bindings, PG-5). A library holds no project
    data, so a floating item ID in it names no item of its own and is not looked up: PS-4
    reports it as a finding instead."""
    model_classes: ModelClasses = no_model_classes
    """The classes of the model at the commit, for `types` (P-18); read only when a
    definition has types."""

    def floating_target_missing(self, kind: ProjectItemKind, item_id: ItemId) -> bool:
        """Whether a floating item ID is a definition problem: in a project, when no item
        of `kind` has it."""
        return self.module is ModuleKind.PROJECT and not self.item_exists(kind, item_id)

    def read(self, reference: VersionRef) -> ProcessContent | None:
        resolved = self.resolve(reference)
        return resolved.definition if resolved is not None else None


def pinned(
    reference_text: str,
    path: str,
    expected_kind: ProjectItemKind,
    context: DefinitionContext,
    problems: list[DefinitionProblem],
) -> ResolvedItem | None:
    """The item a pinned reference names, if it is of `expected_kind`; else a problem."""
    resolved = context.resolve(VersionRef.parse(reference_text))
    if resolved is None:
        problems.append(
            DefinitionProblem(path, "No item version in this repository has this reference.")
        )
        return None
    if resolved.kind is not expected_kind:
        problems.append(
            DefinitionProblem(
                path, f"The reference names a {resolved.kind.value}, not a {expected_kind.value}."
            )
        )
        return None
    return resolved


def requirement_path_problems(
    requirements: Sequence[CapabilityRequirement], path: str, context: DefinitionContext
) -> list[DefinitionProblem]:
    return [
        DefinitionProblem(path, message)
        for message in requirement_problems(requirements, context.vocabulary)
    ]
