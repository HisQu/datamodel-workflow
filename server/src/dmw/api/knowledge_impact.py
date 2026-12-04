"""Compose B's impact ports with D's results (K-11): which accepted results rest on changed
documents, with their revision service, and which use changed data-model terms (#247)."""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

from dmw.content.public.reviews import ImpactDecisionKind, TermDependent
from dmw.content.public.services import Dependent
from dmw.data import (
    CarriedAnchor,
    CarriedForwardGeneration,
    CurationDecisionKind,
    CurationState,
    ResultKey,
    evidence_spans,
    uses_by_document,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.public.reviews import ImpactDecision
    from dmw.content.public.services import ImpactReport
    from dmw.data import KnowledgeData, RecordedAnnotation, RecordedEvidence
    from dmw.kernel.ids import ProjectId


class KnowledgeImpact:
    def __init__(self, knowledge: KnowledgeData, content: ContentModule) -> None:
        self._knowledge = knowledge
        self._content = content

    async def dependents_of(
        self,
        project_id: ProjectId,
        documents: frozenset[VersionRef],
    ) -> list[Dependent]:
        return [
            Dependent(
                module="data",
                kind="result",
                identifier=f"{record.facts.key}~{index}",
                anchor=SegmentRef.parse(span.segment),
                quote=span.quote,
                revision_group=str(record.facts.key),
            )
            for record in await self._knowledge.extractions.impact_candidates(project_id)
            for index, span in enumerate(evidence_spans(record.facts))
            if SegmentRef.parse(span.segment).document in documents
        ]

    async def dependents_using(
        self, project_id: ProjectId, terms: frozenset[str]
    ) -> list[TermDependent]:
        """The accepted results (each lineage's accepted head) that use one of these terms:
        their statements' classes and properties, or the terms their labels stand for."""
        found: list[TermDependent] = []
        for record in await self._knowledge.extractions.attached_to_documents(project_id):
            if record.state is not CurationState.ACCEPTED:
                continue
            used = terms & {
                term.value for use in uses_by_document(record.facts).values() for term in use.terms
            }
            if used:
                found.append(
                    TermDependent(
                        module="data",
                        kind="result",
                        identifier=str(record.facts.key),
                        document=VersionRef.parse(record.facts.document),
                        terms=frozenset(used),
                    )
                )
        return found

    async def apply(self, decisions: Sequence[ImpactDecision], report: ImpactReport) -> None:
        groups: dict[str, list[ImpactDecision]] = defaultdict(list)
        for decision in decisions:
            key, separator, index = decision.identifier.rpartition("~")
            if not separator or not index.isdecimal():
                raise DmwError(ErrorCode.INVALID_VALUE, "A result dependent needs its span index.")
            groups[key].append(decision)
        touched: dict[str, set[str]] = defaultdict(set)
        for finding in report.findings:
            dependent = finding.dependent
            if dependent.module == "data" and dependent.kind == "result":
                result = dependent.identifier.rpartition("~")[0]
                if result not in groups:
                    continue
                touched[result].add(dependent.identifier)
                if finding.decision is not None and finding.decision not in groups[result]:
                    groups[result].append(finding.decision)
        for key, group in groups.items():
            withdrawn = next((d for d in group if d.decision is ImpactDecisionKind.WITHDRAW), None)
            if withdrawn is not None:
                record = await self._knowledge.extractions.view(ResultKey.parse(key))
                if record.state is CurationState.WITHDRAWN:
                    continue
                await self._knowledge.extractions.decide(
                    ResultKey.parse(key),
                    kind=CurationDecisionKind.WITHDRAW,
                    comment=withdrawn.note,
                    curator=withdrawn.decided_by,
                )
            elif {d.identifier for d in group} == touched[key] and all(
                d.decision is ImpactDecisionKind.CARRY_FORWARD for d in group
            ):
                await self._carry(key, group)

    async def _carry(self, key: str, decisions: Sequence[ImpactDecision]) -> None:
        record = await self._knowledge.extractions.view(ResultKey.parse(key))
        spans = evidence_spans(record.facts)
        anchors: dict[int, CarriedAnchor] = {}
        for decision in decisions:
            index = int(decision.identifier.rpartition("~")[2])
            if index >= len(spans):
                raise DmwError(ErrorCode.INVALID_VALUE, "No evidence span has this index.")
            anchors[index] = await self._anchor(spans[index], decision)
        first = decisions[0]
        await self._knowledge.extractions.carry_forward(
            key,
            anchors,
            CarriedForwardGeneration(
                revises=key,
                change_set_id=str(first.change_set_id),
                impact="moved"
                if any(d.impact.value == "moved" for d in decisions)
                else "unchanged",
                curator=str(first.decided_by),
                at=first.decided_at,
                note=first.note,
            ),
        )

    async def _anchor(
        self,
        span: RecordedAnnotation | RecordedEvidence,
        decision: ImpactDecision,
    ) -> CarriedAnchor:
        if decision.new_anchor is None or not decision.impact.carries_forward:
            raise DmwError(ErrorCode.INVALID_VALUE, "Only unchanged or moved spans carry forward.")
        old = SegmentRef.parse(span.segment)
        new = SegmentRef.parse(decision.new_anchor)
        opened = await self._content.corpora.open_document(new.document)
        segment = opened.document.root_segment.descendant(new.segment_path)
        if segment is None:
            if decision.impact.value != "moved" or decision.new_span is None:
                raise DmwError(ErrorCode.INVALID_VALUE, "The carried segment is missing.")
            start, end = decision.new_span
            # B found the quote in the document. Select its deepest enclosing segment.
            segment = opened.document.root_segment
            path: list[str] = []
            while child := next(
                (c for c in segment.children if c.start <= start < end <= c.end), None
            ):
                segment = child
                path.append(str(child.step))
            if not path:
                raise DmwError(ErrorCode.INVALID_VALUE, "The moved quote has no evidence segment.")
            new = SegmentRef.parse(f"{new.document}#{'/'.join(path)}")
            if opened.document.text[start:end] != span.quote:
                raise DmwError(ErrorCode.INVALID_VALUE, "The moved quote does not match.")
            return CarriedAnchor(new, start, end)
        if decision.impact.value == "moved":
            if decision.new_span is None:
                raise DmwError(ErrorCode.INVALID_VALUE, "A moved quote needs its new span.")
            start, end = decision.new_span
            start += segment.start
            end += segment.start
        else:
            previous = await self._content.corpora.open_document(old.document)
            old_segment = previous.document.root_segment.descendant(old.segment_path)
            if old_segment is None:
                raise DmwError(ErrorCode.INVALID_VALUE, "The previous segment is missing.")
            start = segment.start + span.start - old_segment.start
            end = segment.start + span.end - old_segment.start
        if (
            not segment.start <= start < end <= segment.end
            or opened.document.text[start:end] != span.quote
        ):
            raise DmwError(
                ErrorCode.INVALID_VALUE, "The carried quote does not match its new source."
            )
        return CarriedAnchor(new, start, end)
