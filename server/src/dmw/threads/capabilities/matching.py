"""Whether a route has what a step requires (capabilities.md CAP-3, CAP-5; threads.md T-4).

Every requirement is evaluated against the resolved capabilities and keeps the value,
source and evidence it was decided by, so the route picker can show it and the turn can
record it. Only a known value that falls short blocks a turn. An unknown one is a warning
(D17, Johannes 2026-10-26): the turn runs, records the requirement as unknown, and what
the agent or provider reports then makes it known. An estimate an agent passed on never
meets or blocks a requirement: it stays unknown, with the estimate as its hint.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.public.process import AtLeastRequirement, EqualsRequirement
from dmw.threads.domain.capability_basis import (
    RequirementBasis,
    RequirementHint,
    RequirementOutcome,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.process import CapabilityRequirement
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary
    from dmw.threads.capabilities.resolution import (
        CapabilityClaim,
        ResolvedCapability,
        RouteCapabilities,
    )


@dataclass(frozen=True, slots=True)
class RequirementEvaluation:
    requirement: CapabilityRequirement
    outcome: RequirementOutcome
    deciding: ResolvedCapability | None
    """The resolved capability that decided: the required key, or an alternative the
    vocabulary allows; `None` when nothing is known."""
    hint: CapabilityClaim | None = None
    """For an unknown requirement, the estimate an agent reported (D17): never matched."""

    @property
    def capability(self) -> str:
        return self.requirement.capability

    @property
    def met(self) -> bool:
        return self.outcome is RequirementOutcome.MET

    @property
    def blocks(self) -> bool:
        """A known value falls short; unknown warns instead (D17)."""
        return self.outcome is RequirementOutcome.NOT_MET

    def basis(self) -> RequirementBasis:
        decided = self.deciding.decided if self.deciding is not None else None
        return RequirementBasis(
            capability=self.requirement.capability,
            equals=self.requirement.equals
            if isinstance(self.requirement, EqualsRequirement)
            else None,
            at_least=self.requirement.at_least
            if isinstance(self.requirement, AtLeastRequirement)
            else None,
            outcome=self.outcome,
            matched_key=self.deciding.key if self.deciding is not None else None,
            value=decided.value if decided is not None else None,
            source=decided.source if decided is not None else None,
            observed_at=decided.observed_at if decided is not None else None,
            evidence=decided.evidence if decided is not None else None,
            override=decided.override if decided is not None else None,
            hint=RequirementHint(
                value=self.hint.value,
                source=self.hint.source,
                observed_at=self.hint.observed_at,
                evidence=self.hint.evidence,
            )
            if self.hint is not None
            else None,
        )


def evaluate_requirements(
    requirements: Sequence[CapabilityRequirement],
    capabilities: RouteCapabilities,
    vocabulary: CapabilityVocabulary,
) -> tuple[RequirementEvaluation, ...]:
    return tuple(_evaluate(requirement, capabilities, vocabulary) for requirement in requirements)


def _evaluate(
    requirement: CapabilityRequirement,
    capabilities: RouteCapabilities,
    vocabulary: CapabilityVocabulary,
) -> RequirementEvaluation:
    resolved = capabilities.resolved(requirement.capability)
    outcome = _outcome(requirement, resolved)
    if outcome is RequirementOutcome.MET:
        return RequirementEvaluation(requirement, outcome, resolved)
    definition = vocabulary.definition(requirement.capability)
    if (
        isinstance(requirement, EqualsRequirement)
        and requirement.equals is True
        and definition is not None
    ):
        for alternative in definition.met_by_any:
            alternative_resolved = capabilities.resolved(alternative)
            if alternative_resolved is not None and alternative_resolved.value is True:
                return RequirementEvaluation(
                    requirement, RequirementOutcome.MET, alternative_resolved
                )
    known = resolved if resolved is not None and resolved.value is not None else None
    hint = resolved.hint if resolved is not None and known is None else None
    return RequirementEvaluation(requirement, outcome, known, hint)


def _outcome(
    requirement: CapabilityRequirement, resolved: ResolvedCapability | None
) -> RequirementOutcome:
    value = resolved.value if resolved is not None else None
    if value is None:
        return RequirementOutcome.UNKNOWN
    if isinstance(requirement, AtLeastRequirement):
        if isinstance(value, bool) or not isinstance(value, int):
            return RequirementOutcome.UNKNOWN
        return (
            RequirementOutcome.MET if value >= requirement.at_least else RequirementOutcome.NOT_MET
        )
    return (
        RequirementOutcome.MET
        if value == requirement.equals and type(value) is type(requirement.equals)
        else RequirementOutcome.NOT_MET
    )
