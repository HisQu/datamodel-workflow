"""Held vocabularies, parsed and reasoned on once (package held-imports, built provisionally,
awaiting acceptance).

A vocabulary a model holds because one of its modules imports it (`CheckRequest.held`) is the
same pinned file in run after run, so its parsed graph and its OWL 2 RL closure are kept, by
the SHA-256 of its sources' bytes and of the run's derivation rules, which it is reasoned on
with, for the few most recent sets. Each run reasons on the kept
graph itself (`CheckGraphs`), so what it entails alone is told apart from what the checked
graphs add, blank nodes included. Only rdflib's pure-Python objects are kept: the native
objects that build them are released when each is built, on the engine thread
(`native_threads.py`).
"""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from typing import TYPE_CHECKING, Final

from dmw.data.checks.dataset.embedded.check_graphs import CheckGraphs, HeldVocabularies

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.checks.outcomes import CheckLimits, RunBudget
    from dmw.kernel.checks import DerivationRule, RdfGraphSource

KEPT_SETS: Final = 4
"""Sets of held vocabularies kept: a project's few versions and its libraries'."""


class HeldVocabularyCache:
    """Thread-safe: an engine may run several checks at once."""

    def __init__(self, capacity: int = KEPT_SETS) -> None:
        self._capacity = capacity
        self._kept: OrderedDict[tuple[str, ...], HeldVocabularies] = OrderedDict()
        self._lock = threading.Lock()

    def of(
        self,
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
        )
        with self._lock:
            kept = self._kept.get(key)
            if kept is not None:
                self._kept.move_to_end(key)
                return kept
        with CheckGraphs(sources, limits, budget, derivation_rules=rules) as graphs:
            held = HeldVocabularies(
                graph=graphs.asserted,
                closure=frozenset(graphs.closure()),
                subjects=frozenset(graphs.asserted.subjects(unique=True)),
            )
        with self._lock:
            self._kept[key] = held
            while len(self._kept) > self._capacity:
                self._kept.popitem(last=False)
        return held
