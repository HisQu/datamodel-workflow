"""The impact report of a corpus change set: what rests on the changed documents (Q-115 (b),
M3-3).

Each module answers "what of mine rests on these document versions" through a
`DependentSource`: B for few-shot examples (here), C for Thread subjects and D for results
(their lanes add their sources). This service takes every document the change set modifies
or removes, asks the sources for the anchors on their old versions, and classifies each
anchor against the proposed new version with the pure rule in `kernel/anchor_impact.py`.
Reading writes nothing: classifications compare an exact head and include recorded decisions.

Merge acknowledgements and post-merge decisions are immutable app records. Each module
applies its own decisions through its dependent source.

A project change set's data model has its impact too (#247): the connected items the
conflict check lists, and what other modules keep that uses a term the check found really
changed (`term_changes`). A `TermDependentSource` answers "what of mine uses these terms"
(D for accepted results); `term_dependents` asks it when the review is read, against the
stored run's term changes and rules, and stores nothing.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING, final

from dmw.content.conflicts.findings import dependent_findings
from dmw.content.corpus.tree_layout import is_document_path, item_id_of_document_path
from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.impact.few_shot import FewShotDependents
from dmw.content.impact.model import (
    Dependent,
    DependentSource,
    ImpactAcknowledgement,
    ImpactAcknowledgementRecord,
    ImpactDecision,
    ImpactDecisionKind,
    ImpactDecisionRequest,
    ImpactFinding,
    ImpactReport,
    TermDependentSource,
)
from dmw.content.services.context import in_worker_thread
from dmw.content.services.corpus.corpus_change_set_reads import document_pair
from dmw.kernel.anchor_impact import AnchorImpact, AnchorOutcome, classify_anchor
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from dmw.content.conflicts.model import ConflictCheckRun, DependentFinding
    from dmw.content.domain.documents import DocumentVersion
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.corpus_change_sets import CorpusChangeSetService
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

__all__ = [
    "Dependent",
    "DependentSource",
    "FewShotDependents",
    "ImpactFinding",
    "ImpactReport",
    "ImpactReportService",
    "TermDependentSource",
]


@final
class ImpactReportService:
    __slots__ = (
        "_change_sets",
        "_context",
        "_deciding",
        "_owners",
        "_sources",
        "_term_sources",
    )

    def __init__(self, context: ContentContext, change_sets: CorpusChangeSetService) -> None:
        self._context = context
        self._change_sets = change_sets
        self._sources: list[DependentSource] = []
        self._term_sources: list[TermDependentSource] = []
        self._owners: dict[str, DependentSource] = {}
        self._deciding: set[ChangeSetId] = set()

    def add_source(self, source: DependentSource) -> None:
        """Register a module's dependents, at composition (before any report)."""
        self._sources.append(source)

    def add_term_source(self, source: TermDependentSource) -> None:
        """Register what of a module uses data-model terms, at composition."""
        self._term_sources.append(source)

    async def term_dependents(
        self, project_id: ProjectId, run: ConflictCheckRun
    ) -> tuple[DependentFinding, ...]:
        """What other modules keep that uses a term this check found changed, at the run's
        levels. Read only: queuing a re-check needs a stored form not yet decided (#247)."""
        changes = run.outcome.term_changes
        terms = frozenset(change.iri for change in changes)
        if not terms:
            return ()
        found = [
            dependent
            for source in self._term_sources
            for dependent in await source.dependents_using(project_id, terms)
        ]
        return dependent_findings(changes, found, rules=run.rules)

    async def report(
        self, change_set_id: ChangeSetId, *, reviewed_head: GitObjectId | None = None
    ) -> ImpactReport:
        record, corpus = await self._change_sets.corpus_change_set(change_set_id)
        view = await self._change_sets.view(
            change_set_id, offset=0, limit=1, reviewed_head=reviewed_head
        )
        head = view.head

        def changed_documents() -> frozenset[VersionRef]:
            store = self._context.open_store(record.collection_id)
            # Impact needs old identities, not review rows. Scan the tree diff once and
            # open bodies only when classifying actual dependents below. In particular,
            # additions have no old anchors, even in a full-corpus replacement import.
            return frozenset(
                VersionRef(item_id_of_document_path(change.path), change.old_blob)
                for change in store.changed_files(record.base_commit, head)
                if is_document_path(change.path) and change.old_blob is not None
            )

        old_versions = await in_worker_thread(changed_documents)
        dependents: list[Dependent] = []
        for source in self._sources:
            found = await source.dependents_of(corpus.project_id, old_versions)
            for dependent in found:
                self._owners[dependent.module] = source
            dependents += found

        def classify() -> list[ImpactFinding]:
            store = self._context.open_store(record.collection_id)
            pairs: dict[VersionRef, tuple[DocumentVersion | None, DocumentVersion | None]] = {}
            findings: list[ImpactFinding] = []
            for dependent in sorted(dependents, key=lambda d: (d.module, d.kind, d.identifier)):
                document = _document_of(dependent.anchor)
                if document not in old_versions:
                    continue
                if document not in pairs:
                    pairs[document] = document_pair(
                        store, record.base_commit, head, document.item_id
                    )
                outcome = _classify(dependent, *pairs[document])
                findings.append(ImpactFinding(dependent, outcome.impact, outcome.new_span))
            return findings

        findings = await in_worker_thread(classify)
        decisions = {
            (d.module, d.kind, d.identifier): d
            for d in await self._context.records.impact_decisions.list_for(change_set_id)
            if isinstance(d, ImpactDecision)
        }
        findings = [
            replace(
                f,
                decision=decisions.get(
                    (f.dependent.module, f.dependent.kind, f.dependent.identifier)
                ),
            )
            for f in findings
        ]
        # A module may already have merged a carried revision. Keep its recorded finding.
        present = {(f.dependent.module, f.dependent.kind, f.dependent.identifier) for f in findings}
        for key, decision in decisions.items():
            if key not in present:
                anchor = _parse_anchor(decision.anchor)
                findings.append(
                    ImpactFinding(
                        Dependent(
                            decision.module, decision.kind, decision.identifier, anchor, None
                        ),
                        decision.impact,
                        decision.new_span,
                        decision,
                    )
                )
        return ImpactReport(change_set_id, head, len(old_versions), tuple(findings))

    async def check_merge(
        self,
        change_set_id: ChangeSetId,
        head: GitObjectId,
        acknowledgement: ImpactAcknowledgement | None,
        actor: UserId,
    ) -> None:
        """Require acknowledgement of changed/removed anchors at exactly this head.

        This acknowledgement rule is built provisionally, awaiting acceptance.
        """
        report = await self.report(change_set_id, reviewed_head=head)
        records = self._context.records.impact_decisions
        if any(
            isinstance(d, ImpactAcknowledgementRecord) and d.head == head
            for d in await records.list_for(change_set_id)
        ):
            return
        changed = report.counts[AnchorImpact.CHANGED]
        removed = report.counts[AnchorImpact.REMOVED]
        if acknowledgement is None:
            if changed or removed:
                raise DmwError(
                    ErrorCode.REVIEW_ACKNOWLEDGEMENT_REQUIRED,
                    "Acknowledge the changed and removed anchors before merging.",
                    details={"changed": changed, "removed": removed},
                )
            return
        await records.insert(
            ImpactAcknowledgementRecord(
                change_set_id=change_set_id,
                head=head,
                changed=changed,
                removed=removed,
                decided_by=actor,
                decided_at=self._context.now(),
                note=acknowledgement.note,
            )
        )

    async def decide(
        self, change_set_id: ChangeSetId, decisions: Sequence[ImpactDecisionRequest], actor: UserId
    ) -> tuple[ImpactDecision, ...]:
        """Record decisions on the merged head, then ask each owning module to apply them.

        Curators decide through the API; built provisionally, awaiting acceptance.
        """
        with self._exclusive_decision(change_set_id):
            return await self._decide(change_set_id, decisions, actor)

    @contextmanager
    def _exclusive_decision(self, change_set_id: ChangeSetId) -> Iterator[None]:
        """Serialize selection, application and recording on this module's event loop.

        Manual and bulk writes share the guard. This is not a cross-process lease.
        """
        if change_set_id in self._deciding:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "Another impact decision is in progress for this corpus update.",
            )
        self._deciding.add(change_set_id)
        try:
            yield
        finally:
            self._deciding.remove(change_set_id)

    async def _decide(
        self, change_set_id: ChangeSetId, decisions: Sequence[ImpactDecisionRequest], actor: UserId
    ) -> tuple[ImpactDecision, ...]:
        report = await self._merged_report(change_set_id)
        selected: list[tuple[ImpactFinding, ImpactDecisionRequest]] = []
        seen: set[tuple[str, str, str]] = set()
        for request in decisions:
            matching = [f for f in report.findings if f.dependent.identifier == request.identifier]
            if len(matching) != 1:
                raise DmwError(ErrorCode.INVALID_VALUE, "A decision must name one impact finding.")
            finding = matching[0]
            dependent = finding.dependent
            key = (dependent.module, dependent.kind, dependent.identifier)
            if finding.decision is not None or key in seen:
                raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "This dependent has a decision.")
            if (
                request.decision is ImpactDecisionKind.CARRY_FORWARD
                and not finding.impact.carries_forward
            ):
                raise DmwError(
                    ErrorCode.INVALID_VALUE, "Only unchanged and moved anchors carry forward."
                )
            seen.add(key)
            selected.append((finding, request))
        return await self._record_decisions(report, selected, actor)

    async def carry_forward_easy(
        self, change_set_id: ChangeSetId, actor: UserId
    ) -> tuple[ImpactDecision, ...]:
        """Bulk decisions imply completed revisions; mixed result groups are skipped.

        Manual per-anchor decisions keep their staged semantics: their owner's revision
        follows only when every affected anchor has a carry-forward decision.
        Built provisionally, awaiting acceptance.
        """
        with self._exclusive_decision(change_set_id):
            return await self._carry_forward_easy(change_set_id, actor)

    async def _carry_forward_easy(
        self, change_set_id: ChangeSetId, actor: UserId
    ) -> tuple[ImpactDecision, ...]:
        report = await self._merged_report(change_set_id)
        return await self._record_decisions(
            report,
            [
                (f, ImpactDecisionRequest(f.dependent.identifier, ImpactDecisionKind.CARRY_FORWARD))
                for f in report.bulk_carry_forward
            ],
            actor,
        )

    async def _merged_report(self, change_set_id: ChangeSetId) -> ImpactReport:
        record, _ = await self._change_sets.corpus_change_set(change_set_id)
        if record.state is not ChangeSetState.MERGED or record.merge is None:
            raise DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "Impact decisions follow the merge.")
        return await self.report(change_set_id, reviewed_head=record.merge.change_set_head)

    async def _record_decisions(
        self,
        report: ImpactReport,
        selected: Sequence[tuple[ImpactFinding, ImpactDecisionRequest]],
        actor: UserId,
    ) -> tuple[ImpactDecision, ...]:
        record, _ = await self._change_sets.corpus_change_set(report.change_set_id)

        def prepare() -> tuple[ImpactDecision, ...]:
            store = self._context.open_store(record.collection_id)
            recorded: list[ImpactDecision] = []
            for finding, request in selected:
                dependent = finding.dependent
                new_anchor = None
                if request.decision is ImpactDecisionKind.CARRY_FORWARD:
                    _, new = document_pair(
                        store,
                        record.base_commit,
                        report.head,
                        _document_of(dependent.anchor).item_id,
                    )
                    if new is None:
                        raise DmwError(
                            ErrorCode.STORED_CONTENT_INVALID, "Carried document is missing."
                        )
                    new_anchor = str(
                        SegmentRef(new.reference, dependent.anchor.segment_path)
                        if isinstance(dependent.anchor, SegmentRef)
                        else new.reference
                    )
                recorded.append(
                    ImpactDecision(
                        change_set_id=report.change_set_id,
                        module=dependent.module,
                        kind=dependent.kind,
                        identifier=dependent.identifier,
                        anchor=str(dependent.anchor),
                        impact=finding.impact,
                        decision=request.decision,
                        new_anchor=new_anchor,
                        new_span=finding.new_span if new_anchor is not None else None,
                        decided_by=actor,
                        decided_at=self._context.now(),
                        note=request.note,
                    )
                )
            return tuple(recorded)

        recorded = await in_worker_thread(prepare)
        for module in dict.fromkeys(d.module for d in recorded):
            owned = [d for d in recorded if d.module == module]
            # Bulk records imply completed revisions. Manual decisions may stage
            # individual anchors until their owner has a complete revision group.
            # Owners use the source update's natural key, so a retry after an
            # interrupted apply (or a partial insert) reuses the existing revision.
            await self._owners[module].apply(owned, report)
            for decision in owned:
                await self._context.records.impact_decisions.insert(decision)
        return recorded


def _parse_anchor(anchor: str) -> SegmentRef | VersionRef:
    return SegmentRef.parse(anchor) if "#" in anchor else VersionRef.parse(anchor)


def _document_of(anchor: SegmentRef | VersionRef) -> VersionRef:
    return anchor.document if isinstance(anchor, SegmentRef) else anchor


def _classify(
    dependent: Dependent, old: DocumentVersion | None, new: DocumentVersion | None
) -> AnchorOutcome:
    if old is None:
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, "A changed document has no old version.")
    anchor = dependent.anchor
    old_root = old.document.root_segment
    new_document_text = None if new is None else new.document.text
    if isinstance(anchor, VersionRef):
        old_segment_text, new_segment_text = old.document.text, new_document_text
    else:
        old_segment = old_root.descendant(anchor.segment_path)
        old_segment_text = "" if old_segment is None else old.document.text_of(old_segment)
        new_segment = (
            None if new is None else new.document.root_segment.descendant(anchor.segment_path)
        )
        new_segment_text = (
            None if new is None or new_segment is None else new.document.text_of(new_segment)
        )
    quote = dependent.quote if dependent.quote and dependent.quote in old_segment_text else None
    return classify_anchor(
        old_segment_text=old_segment_text,
        quote=quote,
        new_segment_text=new_segment_text,
        new_document_text=new_document_text,
    )
