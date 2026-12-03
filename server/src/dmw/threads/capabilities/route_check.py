"""The one capability check the runner and the route picker share (capabilities.md CAP-3):
the overrides of the Thread's bound content and of the installation, resolved with the
connector's facts and matched with what a turn requires.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.capabilities.matching import evaluate_requirements
from dmw.threads.capabilities.overrides import project_rules
from dmw.threads.capabilities.resolution import route_capabilities
from dmw.threads.domain.capability_basis import TurnCapabilityBasis

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.content import ContentModule
    from dmw.content.public.process import CapabilityRequirement
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary
    from dmw.threads.capabilities.matching import RequirementEvaluation
    from dmw.threads.capabilities.overrides import OverrideRule
    from dmw.threads.capabilities.resolution import RouteCapabilities
    from dmw.threads.protocol.capabilities import CapabilityReport
    from dmw.threads.protocol.turns import AgentSetupKind, TurnRoute

CACHED_CONTENT_VERSIONS: Final = 64
"""A content version never changes, so its overrides are kept; this many at most."""


@dataclass(frozen=True, slots=True)
class OverrideSet:
    rules: tuple[OverrideRule, ...]
    project_items: tuple[str, ...]
    """The override item versions of the content version, as `<item id>@<blob>`."""
    installation_file: bool


@dataclass(frozen=True, slots=True)
class RouteCheck:
    capabilities: RouteCapabilities
    evaluations: tuple[RequirementEvaluation, ...]
    overrides: OverrideSet

    @property
    def runs(self) -> bool:
        """The route is ready and no requirement is known to fall short; unknown warns (D17)."""
        return self.capabilities.available and not any(
            evaluation.blocks for evaluation in self.evaluations
        )

    def basis(self, report_received_at: datetime) -> TurnCapabilityBasis:
        return TurnCapabilityBasis(
            report_received_at=report_received_at,
            overrides_used=self.overrides.project_items,
            installation_overrides_file=self.overrides.installation_file,
            requirements=tuple(evaluation.basis() for evaluation in self.evaluations),
        )


@final
class CapabilityChecker:
    __slots__ = ("_cache", "_content", "_installation_rules", "_vocabulary")

    def __init__(
        self,
        content: ContentModule,
        vocabulary: CapabilityVocabulary,
        installation_rules: tuple[OverrideRule, ...],
    ) -> None:
        self._content = content
        self._vocabulary = vocabulary
        self._installation_rules = installation_rules
        self._cache: dict[str, OverrideSet] = {}

    @property
    def vocabulary(self) -> CapabilityVocabulary:
        return self._vocabulary

    async def overrides_for(self, content_version: str) -> OverrideSet:
        cached = self._cache.get(content_version)
        if cached is not None:
            return cached
        stored = await self._content.process_items.capability_overrides(
            CollectionVersionRef.parse(content_version)
        )
        rules = [
            rule for item in stored for rule in project_rules(str(item.reference), item.content)
        ]
        overrides = OverrideSet(
            rules=(*rules, *self._installation_rules),
            project_items=tuple(str(item.reference) for item in stored),
            installation_file=bool(self._installation_rules),
        )
        if len(self._cache) >= CACHED_CONTENT_VERSIONS:
            self._cache.pop(next(iter(self._cache)))
        self._cache[content_version] = overrides
        return overrides

    def check(
        self,
        route: TurnRoute,
        report: CapabilityReport,
        overrides: OverrideSet,
        requirements: Sequence[CapabilityRequirement],
        setup: AgentSetupKind,
    ) -> RouteCheck:
        """`setup`: the turn's agent setup, whose login decides whether the agent runs it."""
        capabilities = route_capabilities(route, report, overrides.rules, setup)
        return RouteCheck(
            capabilities=capabilities,
            evaluations=evaluate_requirements(requirements, capabilities, self._vocabulary),
            overrides=overrides,
        )
