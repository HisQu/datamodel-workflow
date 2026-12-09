"""The built-in lexical matcher on every change-set head, with the conflict check
(curation-ui.md CU-6), and the merging of proposals of the same term and target.

An open proposal stays open across heads while its term and target exist. It is
superseded when the term is gone at a later head, and dismissed when the target is. The
terms a pinned upstream module brings in the change that adds or moves its pin are the
upstream owner's (OMQ-8), and so are those of a module that is exactly a DMW ontology this
server ships (`aligned_new_terms`): never proposed, and superseded if proposed at an earlier
head.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, final

from dmw.content.candidates.lexical import MatcherSettings, lexical_matches
from dmw.content.candidates.model import (
    CandidateEvent,
    CandidateId,
    CandidateScores,
    CandidateSource,
    CandidateSourceKind,
    CandidateState,
    StateChange,
    TermCandidate,
)
from dmw.content.services.context import in_worker_thread
from dmw.content.services.project.term_alignments import aligned_new_terms
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.content.candidates.model import Evidence
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.ontology import OntologyService
    from dmw.kernel.ids import ChangeSetId, CollectionId, UserId
    from dmw.kernel.refs import GitObjectId


def new_proposal(  # noqa: PLR0913 - one proposal, by keyword
    *,
    change_set_id: ChangeSetId,
    head: GitObjectId,
    term: str,
    target: str,
    scores: CandidateScores,
    evidence: Sequence[Evidence],
    source: CandidateSource,
    actor: UserId | None,
    at: datetime,
) -> TermCandidate:
    return TermCandidate(
        candidate_id=CandidateId.generate(),
        change_set_id=change_set_id,
        found_at_head=head,
        term=term,
        target=target,
        scores=scores,
        evidence=tuple(dict.fromkeys(evidence)),
        sources=(source,),
        state=CandidateState.OPEN,
        resolution=None,
        history=(StateChange(state=CandidateState.OPEN, actor=actor, at=at, reason="proposed"),),
        revision=1,
    )


def merged_proposal(
    candidate: TermCandidate,
    *,
    scores: CandidateScores,
    evidence: Sequence[Evidence],
    source: CandidateSource,
) -> TermCandidate | None:
    """The proposal with another source's evidence and scores; `None` if nothing is new.
    Each score keeps the best value any source gave."""
    merged_scores = CandidateScores(
        total=max(candidate.scores.total, scores.total),
        lexical=_best(candidate.scores.lexical, scores.lexical),
        semantic=_best(candidate.scores.semantic, scores.semantic),
        structural=_best(candidate.scores.structural, scores.structural),
    )
    merged_evidence = tuple(dict.fromkeys((*candidate.evidence, *evidence)))
    sources = tuple(dict.fromkeys((*candidate.sources, source)))
    if (merged_scores, merged_evidence, sources) == (
        candidate.scores,
        candidate.evidence,
        candidate.sources,
    ):
        return None
    return replace(
        candidate,
        scores=merged_scores,
        evidence=merged_evidence,
        sources=sources,
        revision=candidate.revision + 1,
    )


def _best(left: float | None, right: float | None) -> float | None:
    values = [value for value in (left, right) if value is not None]
    return max(values) if values else None


@final
class CandidateMatcher:
    """Runs after each conflict check: proposes what the matcher finds at the head, and
    closes proposals whose term or target is gone."""

    __slots__ = ("_context", "_ontology")

    def __init__(self, context: ContentContext, ontology: OntologyService) -> None:
        self._context = context
        self._ontology = ontology

    async def refresh(
        self,
        *,
        change_set_id: ChangeSetId,
        collection_id: CollectionId,
        base: GitObjectId,
        head: GitObjectId,
    ) -> None:
        settings = self._context.candidates
        base_version = CollectionVersionRef(collection_id, base)
        head_version = CollectionVersionRef(collection_id, head)
        base_model = await self._ontology.model_graph(base_version)
        head_model = await self._ontology.model_graph(head_version)
        # A pinned upstream module's own terms in the change that adds or moves its pin
        # (OMQ-8), and a shipped DMW ontology's: no duplicate proposals, as no alignment rules.
        proposable = frozenset(
            await in_worker_thread(
                lambda: aligned_new_terms(
                    self._context,
                    base_version,
                    head_version,
                    base_model=base_model,
                    head_model=head_model,
                )
            )
        )
        matches = [
            match
            for match in lexical_matches(
                base_model,
                head_model,
                settings=MatcherSettings(
                    proposal_threshold=settings.proposal_threshold,
                    maximum_per_term=settings.maximum_per_term,
                    structural_bonus=settings.structural_bonus,
                ),
            )
            if match.term in proposable
        ]
        records = self._context.records.term_candidates
        existing = {(c.term, c.target): c for c in await records.list_for(change_set_id)}
        now = self._context.now()
        builtin = CandidateSource(kind=CandidateSourceKind.BUILTIN_LEXICAL)
        for match in matches:
            found = existing.get((match.term, match.target))
            if found is None:
                await records.insert(
                    new_proposal(
                        change_set_id=change_set_id,
                        head=head,
                        term=match.term,
                        target=match.target,
                        scores=match.scores,
                        evidence=match.evidence,
                        source=builtin,
                        actor=None,
                        at=now,
                    )
                )
            elif found.state is CandidateState.OPEN:
                merged = merged_proposal(
                    found, scores=match.scores, evidence=match.evidence, source=builtin
                )
                if merged is not None:
                    await records.replace(merged)
        new_terms = {iri for iri in head_model.terms if iri not in base_model.terms}
        for candidate in existing.values():
            if candidate.state is not CandidateState.OPEN:
                continue
            if candidate.term not in new_terms:
                event, reason = CandidateEvent.SUPERSEDE, "the term is gone at this head"
            elif candidate.term not in proposable:
                event = CandidateEvent.SUPERSEDE
                reason = "its owner's module brings it: a moved pin or a shipped DMW ontology"
            elif (
                candidate.target not in base_model.terms or candidate.target not in head_model.terms
            ):
                event, reason = CandidateEvent.DISMISS, "the target is gone at this head"
            else:
                continue
            current = await records.find(candidate.candidate_id)
            if current is not None and current.state is CandidateState.OPEN:
                await records.replace(current.with_state(event, actor=None, at=now, reason=reason))
