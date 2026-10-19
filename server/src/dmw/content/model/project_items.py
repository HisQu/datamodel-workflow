"""Items of a project's content at exact versions, and how a change set changes them."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.ids import TypedIdentifier

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.content.model.change_sets import ChangeSetRecord
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.item_contents import (
        CompetencyQuestionContent,
        FewShotExampleContent,
    )
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.versioning.ports import FileChangeKind
    from dmw.kernel.checks import CheckReport, InferenceMode
    from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef


@final
class CheckRunId(TypedIdentifier):
    """One run of the checks on one change-set head."""

    __slots__ = ()


@dataclass(frozen=True, slots=True)
class ProjectItemEntry:
    kind: ProjectItemKind
    item_id: ItemId
    name: str
    reference: VersionRef


@dataclass(frozen=True, slots=True)
class ProjectItemListing:
    """One page of the items in a model version, by kind, then in creation order."""

    version: CollectionVersionRef
    items: tuple[ProjectItemEntry, ...]
    total_item_count: int


@dataclass(frozen=True, slots=True)
class RdfItemVersion:
    """An ontology module or shapes graph at one version, as stored: canonical Turtle."""

    reference: VersionRef
    kind: ProjectItemKind
    name: str
    inference: InferenceMode | None
    turtle: str
    triple_count: int


@dataclass(frozen=True, slots=True)
class CompetencyQuestionVersion:
    reference: VersionRef
    content: CompetencyQuestionContent

    @property
    def kind(self) -> ProjectItemKind:
        return self.content.item_kind


@dataclass(frozen=True, slots=True)
class FewShotExampleVersion:
    """A few-shot example at one version; its output Turtle is in canonical form (R-6)."""

    reference: VersionRef
    content: FewShotExampleContent

    @property
    def kind(self) -> ProjectItemKind:
        return self.content.item_kind


@dataclass(frozen=True, slots=True)
class ProcessItemVersion:
    """A prompt, label list, step or Workflow at one version (workflows.md W-1)."""

    reference: VersionRef
    content: ProcessContent

    @property
    def kind(self) -> ProjectItemKind:
        return self.content.item_kind


type ProjectItemVersion = (
    RdfItemVersion | CompetencyQuestionVersion | FewShotExampleVersion | ProcessItemVersion
)


@dataclass(frozen=True, slots=True)
class ListedTripleDiff:
    """Added and removed triples in N-Triples syntax, listed up to a limit; the counts are
    complete."""

    added_triples: tuple[str, ...]
    removed_triples: tuple[str, ...]
    added_count: int
    removed_count: int
    touched_terms: tuple[str, ...]
    """IRIs of the domain terms the change touches (content spec D-12)."""


@dataclass(frozen=True, slots=True)
class FieldDiff:
    changed_fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ItemDiff:
    kind: ProjectItemKind
    item_id: ItemId
    change: FileChangeKind
    name: str
    old: VersionRef | None
    new: VersionRef | None
    content: ListedTripleDiff | FieldDiff


@dataclass(frozen=True, slots=True)
class ChangeSetDiff:
    """What the change set changes: from `base` (its merge base with the target) to `head`."""

    base: GitObjectId
    head: GitObjectId
    items: tuple[ItemDiff, ...]


@dataclass(frozen=True, slots=True)
class CheckRun:
    """One check report, for exactly one change-set head (invariant 9)."""

    check_run_id: CheckRunId
    change_set_id: ChangeSetId
    version: CollectionVersionRef
    ran_at: datetime
    report: CheckReport


@dataclass(frozen=True, slots=True)
class ChangeSetView:
    """A change set as a reviewer sees it: record, diff, and the checks of its head."""

    record: ChangeSetRecord
    project_id: ProjectId
    diff: ChangeSetDiff
    check_run: CheckRun | None
    """The latest run on `diff.head`; `None` if the head has not been checked."""
