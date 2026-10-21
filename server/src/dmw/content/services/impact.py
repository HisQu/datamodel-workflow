"""The impact report of a corpus change set: what rests on the changed documents (Q-115 (b),
M3-3).

Each module answers "what of mine rests on these document versions" through a
`DependentSource`: B for few-shot examples (here), C for Thread subjects and D for results
(their lanes add their sources). This service takes every document the change set modifies
or removes, asks the sources for the anchors on their old versions, and classifies each
anchor against the proposed new version with the pure rule in `kernel/anchor_impact.py`.
Reading changes nothing: the report is the same until the change set's head moves.

Not built here: the merge's acknowledgement (R-3), the bulk carry-forward decision, and the
`withdrawn` state; they build on this report.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.content.model.project_items import FewShotExampleVersion
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.corpus_change_set_reads import (
    DocumentChangeKind,
    document_changes,
    document_pair,
)
from dmw.kernel.anchor_impact import AnchorImpact, AnchorOutcome, classify_anchor
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SegmentRef, VersionRef

if TYPE_CHECKING:
    from dmw.content.model.documents import DocumentVersion
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus_change_set_reads import CorpusDocumentChange
    from dmw.content.services.corpus_change_sets import CorpusChangeSetService
    from dmw.content.services.project_content import ProjectContentService
    from dmw.kernel.ids import ChangeSetId, ProjectId
    from dmw.kernel.refs import GitObjectId

_PAGE: Final = 500


@dataclass(frozen=True, slots=True)
class Dependent:
    """Something that rests on text of an old document version."""

    module: str
    """`content`, `threads` or `data`."""
    kind: str
    """What it is, for people: `few_shot_example`, `thread_subject`, `result`."""
    identifier: str
    anchor: SegmentRef | VersionRef
    """The old segment, or the whole old document."""
    quote: str | None
    """The anchored text, if the anchor names a span."""


class DependentSource(Protocol):
    async def dependents_of(
        self, project_id: ProjectId, documents: frozenset[VersionRef]
    ) -> list[Dependent]:
        """Every dependent of the module whose anchor lies in one of these old document
        versions."""
        ...


@dataclass(frozen=True, slots=True)
class ImpactFinding:
    dependent: Dependent
    impact: AnchorImpact
    new_span: tuple[int, int] | None


@dataclass(frozen=True, slots=True)
class ImpactReport:
    change_set_id: ChangeSetId
    head: GitObjectId
    """The change set head the report was made for."""
    documents_changed: int
    findings: tuple[ImpactFinding, ...]

    @property
    def counts(self) -> dict[AnchorImpact, int]:
        tally = Counter(finding.impact for finding in self.findings)
        return {impact: tally[impact] for impact in AnchorImpact}

    @property
    def needs_review(self) -> tuple[ImpactFinding, ...]:
        """Changed and removed anchors: re-review, re-run or withdraw."""
        return tuple(f for f in self.findings if not f.impact.carries_forward)


@final
class ImpactReportService:
    __slots__ = ("_change_sets", "_context", "_sources")

    def __init__(self, context: ContentContext, change_sets: CorpusChangeSetService) -> None:
        self._context = context
        self._change_sets = change_sets
        self._sources: list[DependentSource] = []

    def add_source(self, source: DependentSource) -> None:
        """Register a module's dependents, at composition (before any report)."""
        self._sources.append(source)

    async def report(self, change_set_id: ChangeSetId) -> ImpactReport:
        record, corpus = await self._change_sets.corpus_change_set(change_set_id)
        view = await self._change_sets.view(change_set_id, offset=0, limit=1)
        head = view.head

        def changed_documents() -> list[CorpusDocumentChange]:
            store = self._context.open_store(record.collection_id)
            documents: list[CorpusDocumentChange] = []
            offset: int | None = 0
            while offset is not None:
                page = document_changes(store, record.base_commit, head, offset=offset, limit=_PAGE)
                documents += [d for d in page.documents if d.change is not DocumentChangeKind.ADDED]
                offset = page.next_offset
            return documents

        changed = await in_worker_thread(changed_documents)
        old_versions = frozenset(d.old_reference for d in changed if d.old_reference is not None)
        dependents: list[Dependent] = []
        for source in self._sources:
            dependents += await source.dependents_of(corpus.project_id, old_versions)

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
        return ImpactReport(change_set_id, head, len(changed), tuple(findings))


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


@final
class FewShotDependents:
    """Few-shot examples whose `source` names a segment or a document (reviews.md R-6):
    module B's dependents. The example's input text is the quote."""

    __slots__ = ("_project_content",)

    def __init__(self, project_content: ProjectContentService) -> None:
        self._project_content = project_content

    async def dependents_of(
        self, project_id: ProjectId, documents: frozenset[VersionRef]
    ) -> list[Dependent]:
        if await self._project_content.find_project_content(project_id) is None:
            return []
        version = await self._project_content.latest_version(project_id)
        found: list[Dependent] = []
        async for reference in self._project_content.iter_item_references(
            version, ProjectItemKind.FEW_SHOT_EXAMPLE
        ):
            item = await self._project_content.open_item(reference)
            if not isinstance(item, FewShotExampleVersion):
                continue
            anchor = _parse_source(item.content.source)
            if anchor is None or _document_of(anchor) not in documents:
                continue
            found.append(
                Dependent(
                    "content", "few_shot_example", str(reference), anchor, item.content.input_text
                )
            )
        return found


def _parse_source(source: str | None) -> SegmentRef | VersionRef | None:
    if source is None:
        return None
    try:
        return SegmentRef.parse(source) if "#" in source else VersionRef.parse(source)
    except DmwError:
        return None
