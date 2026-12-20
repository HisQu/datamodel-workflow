"""Held vocabularies, loaded and reasoned on once (package held-imports, built provisionally,
awaiting acceptance).

A vocabulary a model holds because one of its modules imports it (`CheckRequest.held`) is the
same pinned file in run after run, so its triples and its closure are kept, by the SHA-256 of its
sources' bytes, of the run's derivation rules, which it is reasoned on with, and of the limits its
building was checked against, for the few most recent sets. Each run's store holds the kept
lines with their labels (`EngineRun.materialise`), so what they entail alone is told apart from
what the checked graphs add, blank nodes included.
"""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.data.checks.dataset.check_graphs import CheckGraphs
from dmw.data.checks.dataset.ports import DatasetSpec
from dmw.data.checks.dataset.triple_lines import subject_of

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.checks.dataset.ports import RdfEngine, TripleLine
    from dmw.data.checks.outcomes import CheckLimits, RunBudget
    from dmw.kernel.checks import DerivationRule, RdfGraphSource

KEPT_SETS: Final = 4
"""Sets of held vocabularies kept: a project's few versions and its libraries'."""


@dataclass(frozen=True, slots=True)
class HeldVocabularies:
    """Held vocabularies as their lines and what they hold and entail alone, in the labels of
    the run that read them; every run that holds them keeps those labels."""

    lines: tuple[TripleLine, ...]
    closure: frozenset[TripleLine]
    subjects: frozenset[str]
    """The nodes they state something about."""


class HeldVocabularyCache:
    """Thread-safe: an engine may run several checks at once."""

    def __init__(self, capacity: int = KEPT_SETS) -> None:
        self._capacity = capacity
        self._kept: OrderedDict[tuple[str, ...], HeldVocabularies] = OrderedDict()
        self._lock = threading.Lock()

    def of(
        self,
        engine: RdfEngine,
        sources: Sequence[RdfGraphSource],
        rules: Sequence[DerivationRule],
        limits: CheckLimits,
        budget: RunBudget,
    ) -> HeldVocabularies | None:
        """The held vocabularies of `sources`, kept or built now, their closure with `rules`
        (what the rules derive from them alone is theirs too); `None` for none. Raises
        `CheckCannotRun` as a run would for a source that does not parse or a closure beyond
        the limits."""
        if not sources:
            return None
        key = (
            *(hashlib.sha256(source.turtle).hexdigest() for source in sources),
            "rules",
            *(hashlib.sha256(rule.construct.encode()).hexdigest() for rule in rules),
            "limits",
            str(limits.maximum_input_triples),
            str(limits.maximum_inferred_triples),
        )
        with self._lock:
            kept = self._kept.get(key)
            if kept is not None:
                self._kept.move_to_end(key)
                return kept
        spec = DatasetSpec(tuple(sources), derivation_rules=tuple(rules))
        with CheckGraphs(engine.open_run(budget), spec, limits, budget, held=None) as graphs:
            lines = tuple(graphs.asserted_lines())
            held = HeldVocabularies(
                lines=lines,
                closure=frozenset(graphs.closure()),
                subjects=frozenset(subject_of(line) for line in lines),
            )
        with self._lock:
            self._kept[key] = held
            while len(self._kept) > self._capacity:
                self._kept.popitem(last=False)
        return held
