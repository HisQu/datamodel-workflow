"""Items of a project's content at exact versions, and how a change set changes them."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.checks import CheckKind, CheckReport, CheckResult, CheckStatus, overall_status
from dmw.kernel.ids import TypedIdentifier

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.content.conflicts.model import TermChange
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.item_contents import (
        CompetencyQuestionContent,
        DerivationRuleContent,
        FewShotExampleContent,
    )
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.versioning.ports import FileChangeKind
    from dmw.kernel.checks import InferenceMode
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
class DerivationRuleVersion:
    """A derivation rule at one version (checks.md DR-1)."""

    reference: VersionRef
    content: DerivationRuleContent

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
    RdfItemVersion
    | CompetencyQuestionVersion
    | FewShotExampleVersion
    | DerivationRuleVersion
    | ProcessItemVersion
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
    term_changes: tuple[TermChange, ...]
    """For an ontology module, how its own change changes terms (`module_term_changes`): what
    a review says first. Empty for other RDF items."""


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
    library_source: VersionRef | None = None
    """For an added item its commit recorded as this project's own version of a library item
    (ADR-0037 D7, `library_edits.py`): that library version, which `content` is compared with.
    The file is new to the project; to the person it changes that item."""
    translated_names: tuple[tuple[str, str], ...] = ()
    """A process definition's name in its other languages, by language tag, from its
    `translations` at the newer side: what a reader of that language calls it (P-21)."""


@dataclass(frozen=True, slots=True)
class ChangeSetDiff:
    """What the change set changes: from `base` (its merge base with the target) to `head`."""

    base: GitObjectId
    head: GitObjectId
    items: tuple[ItemDiff, ...]


_PROCESS_RUN_CHECK_ID: Final = "process:run"
PROCESS_GRAPH_NOT_CHECKED: Final = CheckReport(
    engine="none",
    asserted_triple_count=0,
    inferred_triple_count=None,
    results=(
        CheckResult(
            check_id=_PROCESS_RUN_CHECK_ID,
            kind=CheckKind.RUN,
            status=CheckStatus.NOT_CHECKED,
            title="Process graph",
            summary="This load did not check the process graph of this version.",
            cannot_run_reason=None,
            findings=(),
            finding_count=0,
            solution_count=None,
        ),
    ),
)
"""The process report of a run that left the process graph's checks out (PRV-197)."""


@dataclass(frozen=True, slots=True)
class CheckRun:
    """One check report, for exactly one change-set head (invariant 9)."""

    check_run_id: CheckRunId
    change_set_id: ChangeSetId
    version: CollectionVersionRef
    ran_at: datetime
    report: CheckReport
    """The model's checks (D-13)."""
    process_report: CheckReport | None = None
    """The process graph's checks (process-governance.md PG-3), in the same run; `None` if
    the change set touches nothing they read. A process graph that is checked always gets its
    consistency checks, even without shapes or questions (F72)."""

    @property
    def results(self) -> tuple[CheckResult, ...]:
        """Every result of the run, the model's first."""
        process = self.process_report.results if self.process_report is not None else ()
        return (*self.report.results, *process)

    @property
    def status(self) -> CheckStatus:
        return overall_status(result.status for result in self.results)

    @property
    def process_graph_not_checked(self) -> bool:
        """Whether this run left the process graph's checks out, which `status` doesn't say."""
        return self.process_report is not None and any(
            result.check_id == _PROCESS_RUN_CHECK_ID
            and result.kind is CheckKind.RUN
            and result.status is CheckStatus.NOT_CHECKED
            for result in self.process_report.results
        )


@dataclass(frozen=True, slots=True)
class ChangeSetView:
    """A change set as a reviewer sees it: record, diff, and the checks of its head."""

    record: ChangeSetRecord
    project_id: ProjectId
    diff: ChangeSetDiff
    check_run: CheckRun | None
    """The latest run on `diff.head`; `None` if the head has not been checked."""
    written_head: GitObjectId | None = None
    """In the answer to a commit or a proposal, the head that write left, `None` where an earlier
    call made it. `diff.head` is read after the checks, so it may be a later commit's."""


@dataclass(frozen=True, slots=True)
class NothingToChange:
    """A proposal whose every edit would store what `version` already holds: no change set
    opens, so none waits for a review with nothing in it. The planned result decides, not
    the text proposed: an RDF item is stored in canonical form."""

    version: CollectionVersionRef
    """The model version the edits were planned on."""
