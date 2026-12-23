"""What a check engine opens each run's graphs with: one RDF engine and the held vocabularies
kept across its runs."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.data.checks.dataset.check_graphs import CheckGraphs
from dmw.data.checks.dataset.held_graphs import HeldVocabularyCache

if TYPE_CHECKING:
    from dmw.data.checks.dataset.ports import DatasetSpec, RdfEngine
    from dmw.data.checks.outcomes import CheckLimits, RunBudget
    from dmw.kernel.checks import ReasoningProfile


@final
class CheckDatasets:
    """Thread-safe: an engine may run several checks at once."""

    __slots__ = ("_engine", "_held_vocabularies")

    def __init__(self, engine: RdfEngine) -> None:
        self._engine = engine
        self._held_vocabularies = HeldVocabularyCache()

    @property
    def description(self) -> str:
        return self._engine.description

    @property
    def profiles(self) -> frozenset[ReasoningProfile]:
        return self._engine.profiles

    def open(self, spec: DatasetSpec, limits: CheckLimits, budget: RunBudget) -> CheckGraphs:
        """The run's graphs; `CheckCannotRun` if a source does not parse or passes `limits`."""
        held = self._held_vocabularies.of(
            self._engine, spec.held, spec.derivation_rules, limits, budget
        )
        return CheckGraphs(self._engine.open_run(budget), spec, limits, budget, held=held)
