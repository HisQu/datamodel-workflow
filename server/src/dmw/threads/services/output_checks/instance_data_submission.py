"""Turn what an agent submits as instance data into the recorded output (knowledge-data.md
K-9): every statement's evidence is anchored to an exact span, and the statements' triples
come from the project's model check (module B). All problems come back at once."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.checks import ClaimKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.turn_entries import InstanceEvidence, InstanceStatement
from dmw.threads.services.output_checks.span_anchoring import anchor_span

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.public.corpus import CorpusDocument
    from dmw.content.public.services import CheckedInstanceData
    from dmw.kernel.refs import SegmentRef, VersionRef
    from dmw.threads.services.output_checks.selection_anchoring import SelectionAnchors


@dataclass(frozen=True, slots=True)
class EvidenceDraft:
    """A quote and its occurrence, never offsets (W-6)."""

    segment_path: str
    quote: str
    occurrence: int
    document: str | None = None


@dataclass(frozen=True, slots=True)
class StatementDraft:
    """What an agent submits for one statement: Turtle, and the evidence that says it."""

    turtle: str
    evidence: tuple[EvidenceDraft, ...]
    note: str
    claim: ClaimKind = ClaimKind.EXPLICIT
    """What it claims about the passage (R6); recorded as given, refused at acceptance if
    interpretive."""


def anchored_evidence(
    document: CorpusDocument,
    reference: VersionRef,
    drafts: Sequence[StatementDraft],
    *,
    scope: SegmentRef | None,
    sources: SelectionAnchors | None = None,
) -> tuple[list[tuple[InstanceEvidence, ...]], list[JsonValue]]:
    """Each statement's anchored evidence, and the problems of those that have none or whose
    quote cannot be found."""
    anchored: list[tuple[InstanceEvidence, ...]] = []
    problems: list[JsonValue] = []
    for index, draft in enumerate(drafts):
        spans: list[InstanceEvidence] = []
        if not draft.evidence:
            problems.append({"index": index, "reason": "The statement has no evidence."})
        for item in draft.evidence:
            if not item.quote or item.occurrence < 1:
                problems.append(
                    {"index": index, "reason": "A quote is needed; occurrences count from 1."}
                )
                continue
            span = (
                sources.anchor(
                    document=item.document,
                    segment_path=item.segment_path,
                    quote=item.quote,
                    occurrence=item.occurrence,
                )
                if sources is not None
                else anchor_span(
                    document,
                    reference,
                    segment_path=item.segment_path,
                    quote=item.quote,
                    occurrence=item.occurrence,
                    within=() if scope is None else (scope,),
                )
            )
            if isinstance(span, str):
                problems.append({"index": index, "reason": f"Evidence: {span}"})
            else:
                spans.append(
                    InstanceEvidence(
                        segment=span.segment, start=span.start, end=span.end, quote=item.quote
                    )
                )
        anchored.append(tuple(spans))
    return anchored, problems


def recorded_statements(
    drafts: Sequence[StatementDraft],
    evidence: Sequence[tuple[InstanceEvidence, ...]],
    checked: CheckedInstanceData,
) -> tuple[InstanceStatement, ...]:
    return tuple(
        InstanceStatement(triples=triples, evidence=spans, note=draft.note, claim=draft.claim)
        for draft, spans, triples in zip(drafts, evidence, checked.statements, strict=True)
    )


def model_problems(checked: CheckedInstanceData) -> list[JsonValue]:
    """The data model's findings on submitted statements, a person's or an agent's. A
    transient engine stop says nothing about them: nothing is recorded, and the submitter
    tries again (S-03). Any other reason a check could not run is one of B's problems."""
    if checked.report is not None and any(
        check.cannot_run_reason is not None and check.cannot_run_reason.is_transient
        for check in checked.report.results
    ):
        raise DmwError(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            "The data model checks could not run; nothing was recorded. Try again.",
        )
    return [{"index": problem.index, "reason": problem.reason} for problem in checked.problems]
