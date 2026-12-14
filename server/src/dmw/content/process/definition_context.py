"""What the cross-item definition checks read, and what they report (W-12)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, Literal

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.bindings import LibraryUnavailableError, ModuleKind, UnavailableLibrary
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.requirements import requirement_problems
from dmw.content.process.vocabulary_types import no_model_classes
from dmw.content.project.project_repository import item_version_from
from dmw.kernel.config import shipped_capability_vocabulary
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.requirements import CapabilityRequirement
    from dmw.content.process.vocabulary_types import ModelClasses
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


type RuleCode = Literal["input_unbound", "output_part_missing", "wire_types"]
"""A rule a new author meets, so a form says it in the reader's language (the hand-over of 14
Dec, number 2); every other rule only in `message`."""


@dataclass(frozen=True, slots=True)
class RuleText:
    """What a coded rule's sentence names, for a form to word it: its code and values."""

    code: RuleCode
    values: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class DefinitionProblem:
    path: str
    message: str
    check: str | None = None
    """The field check that failed, by its validator's name (`missing`, `too_short`,
    `string_pattern_mismatch` …), so a form says it in the reader's language (TB2-02);
    `None` for a rule, which `message` says in a sentence of its own."""
    limit: int | None = None
    """A length check's bound: the least or most characters or entries."""
    rule: RuleText | None = None
    """A rule's code and values, where it has one; `message` says the same in English."""


@dataclass(frozen=True, slots=True)
class ResolvedItem:
    """What a pinned reference resolved to: its kind, and its content if it is a
    definition (`None` for other kinds)."""

    kind: ProjectItemKind
    definition: ProcessContent | None


UNRESOLVED_REFERENCE: Final = (
    "No item version in this project or the libraries it pins has this reference."
)

type ItemResolver = Callable[[VersionRef], ResolvedItem | UnavailableLibrary | None]
"""Finds an item version among the files of the commit being made, or where a run finds
it: in the project's repository, then in the library versions it pins (PG-5). A library
that cannot be searched is `UnavailableLibrary`, not `None` (absent)."""

type TypeModelReader = Callable[[], TypeModel]
"""The data types the definitions are checked against, read when first needed."""

type BlobReader = Callable[[GitObjectId], bytes | None]
"""Reads a blob from the repositories a reference may name; `None` if none holds it."""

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
    types: TypeModelReader = core_types
    """The data types of the content version being validated, read when a Workflow's wiring
    is checked (ADR-0043 D6); a library's are the core vocabulary's."""

    def floating_target_missing(self, kind: ProjectItemKind, item_id: ItemId) -> bool:
        """Whether a floating item ID is a definition problem: in a project, when no item
        of `kind` has it."""
        return self.module is ModuleKind.PROJECT and not self.item_exists(kind, item_id)

    def read(self, reference: VersionRef) -> ProcessContent | None:
        resolved = self.resolve(reference)
        return resolved.definition if isinstance(resolved, ResolvedItem) else None


def pinned(
    reference_text: str,
    path: str,
    expected_kind: ProjectItemKind,
    context: DefinitionContext,
    problems: list[DefinitionProblem],
) -> ResolvedItem | None:
    """The item a pinned reference names, if it is of `expected_kind`; else a problem."""
    resolved = context.resolve(VersionRef.parse(reference_text))
    if resolved is None or isinstance(resolved, UnavailableLibrary):
        problems.append(DefinitionProblem(path, unresolved_message(resolved)))
        return None
    if resolved.kind is not expected_kind:
        problems.append(
            DefinitionProblem(
                path, f"The reference names a {resolved.kind.value}, not a {expected_kind.value}."
            )
        )
        return None
    return resolved


def resolve_pinned(
    read_blob: BlobReader, codec: ItemFileCodec, reference: VersionRef
) -> ResolvedItem | UnavailableLibrary | None:
    """The item a pinned reference names, as runs and the definition checks both resolve
    it; `None` if no repository holds the blob or it is no valid item file, and the
    library if a pinned one could not be searched."""
    try:
        version = item_version_from(read_blob, reference, codec)
    except LibraryUnavailableError as error:
        return error.unavailable
    if version is None:
        return None
    definition = version.content if isinstance(version, ProcessItemVersion) else None
    return ResolvedItem(kind=version.kind, definition=definition)


def unresolved_message(unavailable: UnavailableLibrary | None) -> str:
    """Why a pinned reference was not checked: no such item version, or a library the
    project pins could not be searched."""
    if unavailable is None:
        return UNRESOLVED_REFERENCE
    return f"{unavailable.message} The reference could not be checked."


def requirement_path_problems(
    requirements: Sequence[CapabilityRequirement], path: str, context: DefinitionContext
) -> list[DefinitionProblem]:
    return [
        DefinitionProblem(path, message)
        for message in requirement_problems(requirements, context.vocabulary)
    ]
