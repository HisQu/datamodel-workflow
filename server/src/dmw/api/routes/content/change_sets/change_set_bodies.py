"""Request and response bodies of change sets: state, history, diff and check results."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.project_content.ontology_bodies import TermLabelBody
from dmw.content.public.project import ChangeSetEditBody, FieldDiff, ProjectItemKind
from dmw.content.public.reviews import TermChangeKind
from dmw.content.public.services import ReadinessCaseKind
from dmw.content.public.versioning import ChangeSetEvent, ChangeSetState, FileChangeKind
from dmw.kernel.checks import (
    CannotRunReason,
    CheckKind,
    CheckStatus,
    FindingSeverity,
)

if TYPE_CHECKING:
    from dmw.content.public.project import ChangeSetView, CheckRun, ItemDiff, NothingToChange
    from dmw.content.public.reviews import TermChange
    from dmw.content.public.services import DataModelReadiness, ReadinessCase, VersionChecks
    from dmw.content.public.versioning import ChangeSetRecord
    from dmw.kernel.checks import CheckFinding, CheckReport, CheckResult
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


EXACT_ITEMS_DESCRIPTION: Final = (
    "Keep every item as declared: a new Workflow under a name a current Workflow holds stays a "
    "new item instead of becoming that Workflow's next version, and no name rule refuses an "
    "edit. For loaders replaying recorded history; needs `manage_project_settings` in the project."
)


class ChangeSetProposalBody(_Body):
    client_key: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="Retry key within this project and caller; reuse with the same payload.",
    )
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(
        default="", max_length=20_000, description="What the change set is for; Markdown."
    )
    edits: list[ChangeSetEditBody] = Field(
        description="Item edits of the first commit; edits that change nothing open no change set."
    )
    exact_items: bool = Field(default=False, description=EXACT_ITEMS_DESCRIPTION)


class ChangeSetCommitBody(_Body):
    expected_head: str = Field(description="The head the edits were made on.")
    edits: list[ChangeSetEditBody] = Field(min_length=1)
    client_key: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="Key of this write. The change set keeps its last keyed write with the "
        "head it left, so a caller resuming its own commits sees whether anyone else committed.",
    )
    exact_items: bool = Field(default=False, description=EXACT_ITEMS_DESCRIPTION)


class TransitionBody(_Body):
    reason: str = Field(min_length=1, max_length=2000)


class HistoryEntryBody(_Body):
    event: ChangeSetEvent
    actor: str
    at: datetime
    reason: str


class MergeFactsBody(_Body):
    change_set_head: str
    merge_commit: str


class KeyedCommitBody(_Body):
    client_key: str
    head: str = Field(description="The head the keyed write left; later commits move away.")
    author: str | None = Field(
        description="Who gave the key; null on a write kept before the author was."
    )


class ChangeSetBody(_Body):
    change_set_id: str
    project_id: str
    title: str
    description: str
    state: ChangeSetState
    revision: int
    base_commit: str
    opened_by: str
    opened_at: datetime
    merge: MergeFactsBody | None
    history: list[HistoryEntryBody]
    origin_thread_entries: list[str] = Field(
        description="The Thread entries the change set was saved from (<thread>#<number>)."
    )
    last_keyed_commit: KeyedCommitBody | None = Field(
        default=None, description="The last write given a retry key, if any."
    )

    @classmethod
    def of(cls, record: ChangeSetRecord, project_id: ProjectId) -> Self:
        return cls(
            change_set_id=str(record.change_set_id),
            project_id=str(project_id),
            title=record.title,
            description=record.description,
            state=record.state,
            revision=record.revision,
            base_commit=str(record.base_commit),
            opened_by=str(record.opened_by),
            opened_at=record.opened_at,
            merge=(
                None
                if record.merge is None
                else MergeFactsBody(
                    change_set_head=str(record.merge.change_set_head),
                    merge_commit=str(record.merge.merge_commit),
                )
            ),
            history=[
                HistoryEntryBody(
                    event=entry.event, actor=str(entry.actor), at=entry.at, reason=entry.reason
                )
                for entry in record.history
            ],
            origin_thread_entries=(
                [str(entry) for entry in record.origin.thread_entries]
                if record.origin is not None
                else []
            ),
            last_keyed_commit=(
                None
                if record.last_keyed_commit is None
                else KeyedCommitBody(
                    client_key=record.last_keyed_commit.client_key,
                    head=str(record.last_keyed_commit.head),
                    author=(
                        None
                        if record.last_keyed_commit.author is None
                        else str(record.last_keyed_commit.author)
                    ),
                )
            ),
        )


class TermChangeBody(_Body):
    iri: str
    kinds: list[TermChangeKind]
    labels: list[TermLabelBody] = Field(description="Each with its language, for the reader's.")
    renamed_to: str | None

    @classmethod
    def of(cls, change: TermChange) -> Self:
        return cls(
            iri=change.iri,
            kinds=list(change.kinds),
            labels=[
                TermLabelBody(text=label.text, language=label.language) for label in change.labels
            ],
            renamed_to=change.renamed_to,
        )


class TripleDiffBody(_Body):
    added_triples: list[str] = Field(description="N-Triples, at most the configured number.")
    removed_triples: list[str]
    added_count: int
    removed_count: int
    touched_terms: list[str]
    term_changes: list[TermChangeBody] = Field(
        description="For an ontology module, the terms its own change changes; else empty."
    )


class ItemDiffBody(_Body):
    kind: ProjectItemKind
    item_id: str
    change: FileChangeKind
    name: str
    old: str | None = Field(description="Version reference before the change set.")
    new: str | None = Field(description="Version reference at its head.")
    triples: TripleDiffBody | None = Field(description="Set for ontology modules and shapes.")
    changed_fields: list[str] | None = Field(
        description="Set for competency questions, few-shot examples and definitions."
    )
    library_source: str | None = Field(
        description=(
            "For an added Workflow or step that is the project's own version of a library item"
            " (ADR-0037 D7): the library version it derives from and is compared with."
        )
    )
    translated_names: dict[str, str] = Field(
        description="A process definition's name in its other languages, by language tag; a"
        " reader's language picks one, else `name`."
    )

    @classmethod
    def of(cls, diff: ItemDiff) -> Self:
        content = diff.content
        return cls(
            kind=diff.kind,
            item_id=str(diff.item_id),
            change=diff.change,
            name=diff.name,
            old=str(diff.old) if diff.old is not None else None,
            new=str(diff.new) if diff.new is not None else None,
            triples=(
                None
                if isinstance(content, FieldDiff)
                else TripleDiffBody(
                    added_triples=list(content.added_triples),
                    removed_triples=list(content.removed_triples),
                    added_count=content.added_count,
                    removed_count=content.removed_count,
                    touched_terms=list(content.touched_terms),
                    term_changes=[TermChangeBody.of(change) for change in content.term_changes],
                )
            ),
            changed_fields=list(content.changed_fields) if isinstance(content, FieldDiff) else None,
            library_source=None if diff.library_source is None else str(diff.library_source),
            translated_names=dict(diff.translated_names),
        )


class InvolvedTripleBody(_Body):
    n_triples: str
    asserted: bool = Field(description="False if the triple was inferred.")


class CheckFindingBody(_Body):
    message: str
    severity: FindingSeverity
    focus: str | None
    rule: str | None
    involved_triples: list[InvolvedTripleBody]

    @classmethod
    def of(cls, finding: CheckFinding) -> Self:
        return cls(
            message=finding.message,
            severity=finding.severity,
            focus=finding.focus,
            rule=finding.rule,
            involved_triples=[
                InvolvedTripleBody(n_triples=triple.n_triples, asserted=triple.asserted)
                for triple in finding.involved_triples
            ],
        )


class RuleSetBody(_Body):
    name: str = Field(description="The engine's name for the rules, such as `OWL 2 RL subset`.")
    rules: list[str] = Field(description="Every rule the check ran, such as `cax-dw`.")


class CheckResultBody(_Body):
    check_id: str = Field(description="The checked item's version reference, or a fixed ID.")
    kind: CheckKind
    status: CheckStatus
    summary: str
    cannot_run_reason: CannotRunReason | None
    finding_count: int
    solution_count: int | None
    findings: list[CheckFindingBody]
    rule_set: RuleSetBody | None = Field(
        default=None,
        description="For a consistency or unsatisfiable-classes check that ran: exactly the "
        "rules it ran, so a pass says no more than these rules can show.",
    )
    title: str | None = Field(
        default=None,
        description="What the check is, in words: a competency question's text, a shapes "
        "item's or test data's name; null for the engine's own checks.",
    )

    @classmethod
    def of(cls, result: CheckResult) -> Self:
        return cls(
            check_id=result.check_id,
            kind=result.kind,
            status=result.status,
            title=result.title,
            summary=result.summary,
            cannot_run_reason=result.cannot_run_reason,
            finding_count=result.finding_count,
            solution_count=result.solution_count,
            findings=[CheckFindingBody.of(finding) for finding in result.findings],
            rule_set=(
                RuleSetBody(name=result.rule_set.name, rules=list(result.rule_set.rules))
                if result.rule_set is not None
                else None
            ),
        )


class ProcessCheckReportBody(_Body):
    """The checks of the process graph in the same run (process-governance.md PG-3)."""

    status: CheckStatus
    engine: str
    asserted_triple_count: int = Field(
        description="Triples of the process graph, its change context and the vocabulary."
    )
    results: list[CheckResultBody]

    @classmethod
    def of(cls, report: CheckReport) -> Self:
        return cls(
            status=report.status,
            engine=report.engine,
            asserted_triple_count=report.asserted_triple_count,
            results=[CheckResultBody.of(result) for result in report.results],
        )


class CheckReportBody(_Body):
    """The model's checks of one model version."""

    version: str = Field(description="The model version checked: <collection id>@<commit>.")
    status: CheckStatus = Field(
        description="fail if any check failed, else cannot_run if any could not run, else pass."
    )
    engine: str
    asserted_triple_count: int
    inferred_triple_count: int | None
    results: list[CheckResultBody] = Field(description="The model's checks.")

    @classmethod
    def of_report(cls, version: CollectionVersionRef, report: CheckReport) -> Self:
        return cls(
            version=str(version),
            status=report.status,
            engine=report.engine,
            asserted_triple_count=report.asserted_triple_count,
            inferred_triple_count=report.inferred_triple_count,
            results=[CheckResultBody.of(result) for result in report.results],
        )


class ReadinessCaseBody(_Body):
    kind: ReadinessCaseKind = Field(
        description="positive_example (must conform and be admitted as instance data), "
        "evidence_rehearsal (a known statement of it through evidence admission), "
        "negative_example (must report its expected violations), question (asked over an "
        "example), or shape_terms (a shapes item names only the data model's terms)."
    )
    check_id: str = Field(description="The example's, question's or shapes item's VersionRef.")
    title: str | None
    status: CheckStatus = Field(description="not_checked: not exercised.")
    summary: str
    witness: bool = Field(
        description="A positive example admitted, its rehearsal, or a question that "
        "recovered its declared rows over one; readiness needs one of each."
    )
    findings: list[str] = Field(
        description="Its first problems in the checks' own words; IRIs in angle brackets."
    )
    finding_count: int = Field(description="All its problems, listed or not.")

    @classmethod
    def of(cls, case: ReadinessCase) -> Self:
        return cls(
            kind=case.kind,
            check_id=case.check_id,
            title=case.title,
            status=case.status,
            summary=case.summary,
            witness=case.witness,
            findings=list(case.findings),
            finding_count=case.finding_count,
        )


class DataModelReadinessBody(_Body):
    """Whether the version is ready for the task its reviewed examples state (ADR-0045):
    computed from its checks, never stored, and no merge rule."""

    status: CheckStatus = Field(
        description="pass: ready for these cases; fail or cannot_run: a case failed or could "
        "not run; not_checked: not exercised (no positive example admitted, no question "
        "recovering its rows over one, no evidence rehearsal, or a case not checked)."
    )
    summary: str
    cases: list[ReadinessCaseBody]

    @classmethod
    def of(cls, readiness: DataModelReadiness) -> Self:
        return cls(
            status=readiness.status,
            summary=readiness.summary,
            cases=[ReadinessCaseBody.of(case) for case in readiness.cases],
        )


class VersionChecksBody(CheckReportBody):
    """The checks of one merged version: the model's, then its process graph's, and its
    readiness for its examples."""

    process: ProcessCheckReportBody = Field(
        description="The process graph's checks: consistency first, then the project's and "
        "its libraries' process shapes and questions."
    )
    readiness: DataModelReadinessBody
    may_run_again: bool = Field(
        description="Whether the engine stopped a check of the model or the process graph, so "
        "running them again (`again=true`) may get further (checks.md, reuse of a report)."
    )

    @classmethod
    def of(
        cls, version: CollectionVersionRef, checks: VersionChecks, readiness: DataModelReadiness
    ) -> Self:
        return cls(
            **dict(CheckReportBody.of_report(version, checks.model)),
            process=ProcessCheckReportBody.of(checks.process),
            readiness=DataModelReadinessBody.of(readiness),
            may_run_again=checks.may_run_again,
        )


class CheckRunBody(CheckReportBody):
    """A change set head's stored check run; its status covers the process checks too."""

    check_run_id: str
    ran_at: datetime
    process: ProcessCheckReportBody | None = Field(
        description="The process graph's checks; null if the change set touches no process "
        "item or the project has no process shapes or questions."
    )

    @classmethod
    def of(cls, run: CheckRun) -> Self:
        report = dict(CheckReportBody.of_report(run.version, run.report))
        report["status"] = run.status
        return cls(
            **report,
            check_run_id=str(run.check_run_id),
            ran_at=run.ran_at,
            process=(
                ProcessCheckReportBody.of(run.process_report)
                if run.process_report is not None
                else None
            ),
        )


class ChangeSetViewBody(_Body):
    change_set: ChangeSetBody
    head: str = Field(description="The head shown, and the one to name when merging.")
    diff_base: str
    items: list[ItemDiffBody]
    checks: CheckRunBody | None = Field(
        description="The latest check run of this head; null if it has not been checked."
    )
    written_head: str | None = Field(
        description="In the answer to a commit or a proposal, the head that write left, also "
        "where someone committed before `head` was read; null where an earlier request under "
        "the same key made the change set, and in any other answer."
    )

    @classmethod
    def of(cls, view: ChangeSetView) -> Self:
        return cls(
            change_set=ChangeSetBody.of(view.record, view.project_id),
            head=str(view.diff.head),
            diff_base=str(view.diff.base),
            items=[ItemDiffBody.of(item) for item in view.diff.items],
            checks=CheckRunBody.of(view.check_run) if view.check_run is not None else None,
            written_head=None if view.written_head is None else str(view.written_head),
        )


class NothingToChangeBody(_Body):
    """A proposal whose every edit would store what the version holds: no change set
    opened, and none waits for a review."""

    outcome: Literal["nothing_to_change"] = "nothing_to_change"
    version: str = Field(description="The model version the edits were planned on.")

    @classmethod
    def of(cls, unchanged: NothingToChange) -> Self:
        return cls(version=str(unchanged.version))
