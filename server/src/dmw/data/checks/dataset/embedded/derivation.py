"""A project's derivation rules on the OWL 2 RL closure (checks.md DR-1): SPARQL CONSTRUCT
queries whose triples the closure takes in, in the request's order, each seeing what the ones
before it gave. The reasoning and the rules repeat until a round adds nothing, as upstream
closure builds do (FCX `src/tools/closure.py`).

- **Read-only:** a rule runs as a query on a store of its own, never as an update, so it
  can only add. An update, or a query of another form, is the rule's problem.
- **Deterministic:** a rule may not make blank nodes (a template's `[]` gives a new one in
  every round, so no round would ever add nothing). The closure's own blank nodes go into the
  store as skolem IRIs and come back as the same blank nodes.
- **Bounded:** at most `MAXIMUM_DERIVATION_ROUNDS` rounds, within the run's limit on inferred
  triples and its time budget.

A rule that cannot run raises `CheckCannotRun` naming the rule, as a closure that cannot be
built does: every check that reads the closure then cannot run, and says why.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pyoxigraph
from rdflib import Graph

from dmw.data.checks.outcomes import CheckCannotRun
from dmw.data.sparql_guard import federation_problem
from dmw.kernel.checks import CannotRunReason

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.data.checks.outcomes import RunBudget
    from dmw.kernel.checks import DerivationRule

MAXIMUM_DERIVATION_ROUNDS: Final = 8
"""Reasoning and rules again, until nothing new: FCX's rules settle in two rounds."""


def rule_triples(
    closure: Graph,
    rules: Sequence[DerivationRule],
    budget: RunBudget,
    *,
    settle: Callable[[int], None] | None = None,
) -> Graph:
    """What `rules` give on `closure`, each rule reading the closure and the rules before it;
    `CheckCannotRun` naming the first rule that cannot run. With `settle`, the rules run
    again in the same store until a pass adds nothing, `settle` checking the store's size
    after each pass that does: for rules that add no new values, such as property chains,
    whose recursion would otherwise take one round of reasoning per step."""
    store = pyoxigraph.Store()
    store.load(closure.skolemize().serialize(format="nt", encoding="utf-8"), _N_TRIPLES)
    given = Graph(bind_namespaces="none")
    while True:
        before = len(store)
        for rule in rules:
            budget.require_time()
            triples = _run(rule, store)
            if not triples:
                continue
            n_triples = pyoxigraph.serialize(triples, format=_N_TRIPLES)
            store.load(n_triples, _N_TRIPLES)
            given.parse(data=n_triples, format="nt")
        if settle is None or len(store) == before:
            return given.de_skolemize()
        settle(len(store))


def no_fixpoint(rounds: int) -> CheckCannotRun:
    return CheckCannotRun(
        CannotRunReason.INFERENCE_TOO_LARGE,
        f"The derivation rules or property chains still add triples after {rounds} rounds of "
        "reasoning and rules; a rule that keeps making new values never settles.",
    )


_N_TRIPLES: Final = pyoxigraph.RdfFormat.N_TRIPLES


def _run(rule: DerivationRule, store: pyoxigraph.Store) -> list[pyoxigraph.Triple]:
    subject = f"The derivation rule {rule.name}"
    problem = federation_problem(rule.construct, subject)
    if problem is not None:
        raise CheckCannotRun(CannotRunReason.INVALID_QUERY, problem)
    try:
        answer = store.query(rule.construct)
    except SyntaxError as error:
        raise CheckCannotRun(
            CannotRunReason.INVALID_QUERY,
            f"{subject} is not a SPARQL CONSTRUCT query: {error}",
        ) from error
    if not isinstance(answer, pyoxigraph.QueryTriples):
        raise CheckCannotRun(
            CannotRunReason.INVALID_QUERY,
            f"{subject} is not a CONSTRUCT query; only CONSTRUCT adds triples.",
        )
    triples = list(answer)
    if any(
        isinstance(term, pyoxigraph.BlankNode)
        for triple in triples
        for term in (triple.subject, triple.object)
    ):
        raise CheckCannotRun(
            CannotRunReason.INVALID_QUERY,
            f"{subject} makes blank nodes; a derived graph must be the same in every run, so "
            "a rule names what it adds with IRIs or values it found.",
        )
    return triples
