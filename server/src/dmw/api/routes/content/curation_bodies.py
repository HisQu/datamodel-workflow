"""Request and response bodies of curation: candidate proposals, review units and marks
(docs/components/curation-ui.md CU-2, CU-5, CU-6)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.change_sets.change_set_bodies import ChangeSetViewBody
from dmw.api.routes.content.project_content.class_definition_bodies import DefinitionChangeBody
from dmw.content.public.process import OntologyTermKind
from dmw.content.public.reviews import (
    BulkRefusal,
    CandidateScores,
    CandidateSourceKind,
    CandidateState,
    Evidence,
    EvidenceKind,
    FieldAction,
    FieldChoice,
    MarkVerdict,
    ResolutionKind,
    ResolutionRequest,
    UnitChange,
    UnitKind,
)
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from dmw.content.public.project import ChangeSetView
    from dmw.content.public.reviews import (
        FieldComparison,
        FieldValue,
        MarkView,
        ReviewUnit,
        TermCandidate,
    )
    from dmw.content.public.services import (
        CandidateListing,
        CandidateView,
        TermSummary,
        UnitsAndMarks,
    )

MAXIMUM_REASON_CHARACTERS = 2000


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ScoresBody(_Body):
    total: float = Field(ge=0, le=1)
    lexical: float | None = Field(default=None, ge=0, le=1)
    semantic: float | None = Field(default=None, ge=0, le=1)
    structural: float | None = Field(default=None, ge=0, le=1)

    def to_scores(self) -> CandidateScores:
        return CandidateScores(
            total=self.total,
            lexical=self.lexical,
            semantic=self.semantic,
            structural=self.structural,
        )

    @classmethod
    def of(cls, scores: CandidateScores) -> Self:
        return cls(
            total=scores.total,
            lexical=scores.lexical,
            semantic=scores.semantic,
            structural=scores.structural,
        )


# Two models are named EvidenceBody, so FastAPI names this one in openapi.json by its module
# path: moving this file renames a contract schema (`just check-generated` fails).
class EvidenceBody(_Body):
    kind: EvidenceKind
    text: str = Field(min_length=1, max_length=MAXIMUM_REASON_CHARACTERS)

    def to_evidence(self) -> Evidence:
        return Evidence(kind=self.kind, text=self.text)


class ProposeCandidateBody(_Body):
    """A person's proposal that a new term may duplicate an existing one."""

    head: str = Field(description="The head the person saw.")
    term: str = Field(min_length=1, description="The IRI of a term the change set adds.")
    target: str = Field(min_length=1, description="The IRI of an existing term.")
    rationale: str = Field(default="", max_length=MAXIMUM_REASON_CHARACTERS)


class FieldChoiceBody(_Body):
    predicate: str = Field(min_length=1)
    action: FieldAction


class ResolveCandidateBody(_Body):
    expected_head: str = Field(description="The head the curator saw; a newer one is refused.")
    kind: ResolutionKind
    field_choices: list[FieldChoiceBody] = Field(
        default_factory=list,
        description="For merge_into, per predicate; others take the configured defaults.",
    )
    narrower: bool = Field(
        default=False, description="For keep_new: make it a narrower term of the target."
    )
    module: str | None = Field(
        default=None, description="For keep_new: the ontology module the term moves into."
    )
    reason: str = Field(default="", max_length=MAXIMUM_REASON_CHARACTERS)

    def to_request(self) -> ResolutionRequest:
        return ResolutionRequest(
            kind=self.kind,
            field_choices=tuple(FieldChoice(c.predicate, c.action) for c in self.field_choices),
            narrower=self.narrower,
            module=ItemId.parse(self.module) if self.module is not None else None,
            reason=self.reason,
        )


class RenameTermBody(_Body):
    expected_head: str = Field(description="The head the curator saw.")
    term: str = Field(min_length=1, description="The IRI of a term declared at the head.")
    new_iri: str = Field(min_length=1, max_length=2000, description="An IRI no term has yet.")


class DismissCandidateBody(_Body):
    reason: str = Field(min_length=1, max_length=MAXIMUM_REASON_CHARACTERS)


class SourceBody(_Body):
    kind: CandidateSourceKind
    thread_entry: str | None
    person: str | None


class RewrittenItemBody(_Body):
    item_id: str
    kind: str
    name: str
    rewritten_uses: int
    removed_triples: int
    added_triples: int


class ResolutionBody(_Body):
    kind: ResolutionKind
    field_choices: list[FieldChoiceBody]
    narrower: bool
    module: str | None
    reason: str
    target: str
    resolved_head: str
    result_head: str | None
    items: list[RewrittenItemBody]
    dropped_triples: list[str]
    dropped_triple_count: int
    field_outcomes: list[FieldChoiceBody]
    actor: str
    at: datetime


class StateChangeBody(_Body):
    state: CandidateState
    actor: str | None
    at: datetime
    reason: str


class TermCandidateBody(_Body):
    candidate_id: str
    change_set_id: str
    found_at_head: str
    term: str
    target: str
    scores: ScoresBody
    evidence: list[EvidenceBody]
    sources: list[SourceBody]
    state: CandidateState
    resolution: ResolutionBody | None
    history: list[StateChangeBody]

    @classmethod
    def of(cls, candidate: TermCandidate) -> Self:
        resolution = candidate.resolution
        return cls(
            candidate_id=str(candidate.candidate_id),
            change_set_id=str(candidate.change_set_id),
            found_at_head=str(candidate.found_at_head),
            term=candidate.term,
            target=candidate.target,
            scores=ScoresBody.of(candidate.scores),
            evidence=[EvidenceBody(kind=e.kind, text=e.text) for e in candidate.evidence],
            sources=[
                SourceBody(
                    kind=source.kind,
                    thread_entry=str(source.thread_entry) if source.thread_entry else None,
                    person=str(source.person) if source.person is not None else None,
                )
                for source in candidate.sources
            ],
            state=candidate.state,
            resolution=(
                None
                if resolution is None
                else ResolutionBody(
                    kind=resolution.request.kind,
                    field_choices=_choices(resolution.request.field_choices),
                    narrower=resolution.request.narrower,
                    module=str(resolution.request.module) if resolution.request.module else None,
                    reason=resolution.request.reason,
                    target=resolution.target,
                    resolved_head=str(resolution.resolved_head),
                    result_head=(
                        str(resolution.result_head) if resolution.result_head is not None else None
                    ),
                    items=[
                        RewrittenItemBody(
                            item_id=str(item.item_id),
                            kind=item.kind,
                            name=item.name,
                            rewritten_uses=item.rewritten_uses,
                            removed_triples=item.removed_triples,
                            added_triples=item.added_triples,
                        )
                        for item in resolution.report.items
                    ],
                    dropped_triples=list(resolution.report.dropped_triples),
                    dropped_triple_count=resolution.report.dropped_triple_count,
                    field_outcomes=_choices(resolution.report.field_outcomes),
                    actor=str(resolution.actor),
                    at=resolution.at,
                )
            ),
            history=[
                StateChangeBody(
                    state=change.state,
                    actor=str(change.actor) if change.actor is not None else None,
                    at=change.at,
                    reason=change.reason,
                )
                for change in candidate.history
            ],
        )


def _choices(choices: tuple[FieldChoice, ...]) -> list[FieldChoiceBody]:
    return [FieldChoiceBody(predicate=c.predicate, action=c.action) for c in choices]


class TermSummaryBody(_Body):
    iri: str
    kind: str
    label: str | None
    module: str
    module_name: str

    @classmethod
    def of(cls, term: TermSummary | None) -> Self | None:
        if term is None:
            return None
        return cls(
            iri=term.iri,
            kind=term.kind,
            label=term.label,
            module=str(term.module),
            module_name=term.module_name,
        )


class FieldValueBody(_Body):
    text: str
    language: str | None
    is_iri: bool


class FieldComparisonBody(_Body):
    predicate: str
    term_values: list[FieldValueBody]
    target_values: list[FieldValueBody]
    differs: bool
    default_action: FieldAction

    @classmethod
    def of(cls, comparison: FieldComparison) -> Self:
        def values(side: tuple[FieldValue, ...]) -> list[FieldValueBody]:
            return [FieldValueBody(text=v.text, language=v.language, is_iri=v.is_iri) for v in side]

        return cls(
            predicate=comparison.predicate,
            term_values=values(comparison.term_values),
            target_values=values(comparison.target_values),
            differs=comparison.differs,
            default_action=comparison.default_action,
        )


class CandidateViewBody(_Body):
    candidate: TermCandidateBody
    term_summary: TermSummaryBody | None
    target_summary: TermSummaryBody | None
    fields: list[FieldComparisonBody]
    needs_resolution: bool
    suggests_merge: bool

    @classmethod
    def of(cls, view: CandidateView) -> Self:
        return cls(
            candidate=TermCandidateBody.of(view.candidate),
            term_summary=TermSummaryBody.of(view.term),
            target_summary=TermSummaryBody.of(view.target),
            fields=[FieldComparisonBody.of(field) for field in view.fields],
            needs_resolution=view.needs_resolution,
            suggests_merge=view.suggests_merge,
        )


class ModuleSummaryBody(_Body):
    item_id: str
    name: str


class CandidateListingBody(_Body):
    head: str
    candidates: list[CandidateViewBody]
    modules: list[ModuleSummaryBody]
    bulk_keep_threshold: float = Field(
        description="Open proposals scored below it may be kept in bulk (curation-ui.md CU-9)."
    )

    @classmethod
    def of(cls, listing: CandidateListing) -> Self:
        return cls(
            head=str(listing.head),
            candidates=[CandidateViewBody.of(view) for view in listing.candidates],
            modules=[
                ModuleSummaryBody(item_id=str(module.item_id), name=module.name)
                for module in listing.modules
            ],
            bulk_keep_threshold=listing.bulk_keep_threshold,
        )


class CandidateResolutionBody(_Body):
    candidate: TermCandidateBody
    change_set: ChangeSetViewBody

    @classmethod
    def of(cls, candidate: TermCandidate, view: ChangeSetView) -> Self:
        return cls(candidate=TermCandidateBody.of(candidate), change_set=ChangeSetViewBody.of(view))


class UnitItemBody(_Body):
    kind: str
    item_id: str


class ReviewUnitBody(_Body):
    key: str
    kind: UnitKind
    digest: str
    items: list[UnitItemBody]
    change: UnitChange | None = Field(
        description="A term unit's change as the model diff judges it; an item's by its file."
    )
    term: str | None
    term_kind: OntologyTermKind | None = Field(
        description="A term unit's kind in the data model; null for any other unit."
    )
    added_triples: list[str]
    removed_triples: list[str]
    added_count: int
    removed_count: int
    bulk_refusal: BulkRefusal | None = Field(
        description="Why it isn't marked OK in bulk at this head; null: it may be (CU-9)."
    )

    @classmethod
    def of(cls, unit: ReviewUnit, bulk_refusal: BulkRefusal | None) -> Self:
        return cls(
            bulk_refusal=bulk_refusal,
            key=unit.key,
            kind=unit.kind,
            digest=unit.digest,
            items=[UnitItemBody(kind=i.kind.value, item_id=str(i.item_id)) for i in unit.items],
            change=unit.change,
            term=unit.term,
            term_kind=unit.term_kind,
            added_triples=list(unit.added_triples),
            removed_triples=list(unit.removed_triples),
            added_count=unit.added_count,
            removed_count=unit.removed_count,
        )


class ReviewMarkBody(_Body):
    reviewer: str
    unit_key: str
    verdict: MarkVerdict
    comment_id: str | None
    head: str
    current: bool = Field(description="It counts at the shown head: same head or same digest.")
    at: datetime

    @classmethod
    def of(cls, view: MarkView) -> Self:
        mark = view.mark
        assert mark.verdict is not None  # noqa: S101 - cleared marks are not listed
        return cls(
            reviewer=str(mark.reviewer),
            unit_key=mark.unit_key,
            verdict=mark.verdict,
            comment_id=str(mark.comment_id) if mark.comment_id is not None else None,
            head=str(mark.head),
            current=view.current,
            at=mark.at,
        )


class UnitsBody(_Body):
    head: str
    units: list[ReviewUnitBody]
    marks: list[ReviewMarkBody]
    definitions: dict[str, DefinitionChangeBody] = Field(
        description="By term IRI: the changed classes whose definition differs, before and after."
    )

    @classmethod
    def of(cls, units: UnitsAndMarks) -> Self:
        return cls(
            head=str(units.head),
            units=[ReviewUnitBody.of(u, units.bulk_refusals.get(u.key)) for u in units.units],
            marks=[ReviewMarkBody.of(mark) for mark in units.marks],
            definitions={
                iri: DefinitionChangeBody.of(change) for iri, change in units.definitions.items()
            },
        )


class MarkRequestBody(_Body):
    head: str = Field(description="The head the reviewer saw.")
    unit_key: str = Field(min_length=1, max_length=4000, description="A unit key of the head.")
    verdict: MarkVerdict | Literal["cleared"]
    note: str = Field(
        default="", max_length=MAXIMUM_REASON_CHARACTERS, description="Required for needs_change."
    )
