"""Response bodies of a change set's conflict check: its findings, what other modules keep
that uses a changed term, and the offers to keep built artifacts up to date
(docs/components/reviews.md)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.change_sets.change_set_bodies import TermChangeBody
from dmw.content.public.project import ProjectItemKind
from dmw.content.public.reviews import (
    ConflictLevel,
    FindingKind,
    TermChangeKind,
    findings_beside,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.reviews import ConflictCheckRun, DependentFinding
    from dmw.content.public.services import MaintainOffer


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class FindingItemBody(_Body):
    kind: ProjectItemKind
    item_id: str
    name: str
    reference: str


class ConflictFindingBody(_Body):
    message: str | None = None
    level: ConflictLevel
    kind: FindingKind
    item: FindingItemBody | None
    term: str | None
    term_change_kinds: list[TermChangeKind]
    renamed_to: str | None
    via: str | None = Field(description="For steps and Workflows: the pinned version used.")
    check_id: str | None


class DependentFindingBody(_Body):
    """Work another module keeps that uses a changed term: an accepted result (#247)."""

    level: ConflictLevel
    module: str
    kind: str
    identifier: str = Field(description="The owning module's key: a result's `<thread>#<entry>`.")
    document: str = Field(description="The document version it rests on, which names it.")
    term: str
    term_change_kinds: list[TermChangeKind]
    renamed_to: str | None


class MaintainOfferBody(_Body):
    """An artifact this change leaves out of date that a tool step builds: the offer to keep
    it up to date from now on, in this change set (ADR-0044)."""

    item_id: str
    role: str
    step: str = Field(description="The step version that would keep it up to date.")
    problem: str | None = Field(description="Why that step can't; null if it can.")

    @classmethod
    def of(cls, offer: MaintainOffer) -> Self:
        return cls(
            item_id=str(offer.item_id),
            role=offer.role,
            step=offer.declaration.step,
            problem=offer.problem,
        )


class ConflictCheckBody(_Body):
    conflict_check_id: str
    version: str
    base_commit: str
    ran_at: datetime
    rules_version: str
    base_checked: bool = Field(description="Whether regressions against the base were checked.")
    counts: dict[ConflictLevel, int] = Field(
        description="The findings by level as the run stored them, without `dependents`."
    )
    term_changes: list[TermChangeBody]
    findings: list[ConflictFindingBody]
    dependents: list[DependentFindingBody] = Field(
        description="What other modules keep that uses a changed term, read with the review."
    )
    maintain_offers: list[MaintainOfferBody] = Field(
        description="For artifacts built from what the change changes that a tool step builds: "
        "the offer to keep them up to date in this change set, read with the review."
    )

    @classmethod
    def of(
        cls,
        run: ConflictCheckRun,
        dependents: Sequence[DependentFinding],
        offers: Sequence[MaintainOffer] = (),
    ) -> Self:
        outcome = run.outcome
        return cls(
            conflict_check_id=str(run.conflict_check_id),
            version=str(run.version),
            base_commit=str(run.base_commit),
            ran_at=run.ran_at,
            rules_version=run.rules.rules_version,
            base_checked=run.base_checked,
            counts={level: outcome.counts.get(level, 0) for level in ConflictLevel},
            term_changes=[TermChangeBody.of(change) for change in outcome.term_changes],
            findings=[
                ConflictFindingBody(
                    level=finding.level,
                    kind=finding.kind,
                    item=(
                        None
                        if finding.item is None
                        else FindingItemBody(
                            kind=finding.item.kind,
                            item_id=str(finding.item.item_id),
                            name=finding.item.name,
                            reference=str(finding.item.reference),
                        )
                    ),
                    term=finding.term,
                    term_change_kinds=list(finding.term_change_kinds),
                    renamed_to=finding.renamed_to,
                    via=str(finding.via) if finding.via is not None else None,
                    check_id=finding.check_id,
                    message=finding.message,
                )
                for finding in findings_beside(outcome, dependents)
            ],
            dependents=[
                DependentFindingBody(
                    level=finding.level,
                    module=finding.dependent.module,
                    kind=finding.dependent.kind,
                    identifier=finding.dependent.identifier,
                    document=str(finding.dependent.document),
                    term=finding.term,
                    term_change_kinds=list(finding.term_change_kinds),
                    renamed_to=finding.renamed_to,
                )
                for finding in dependents
            ],
            maintain_offers=[MaintainOfferBody.of(offer) for offer in offers],
        )
