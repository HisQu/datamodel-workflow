"""The closure a run's checks read, with a project's derivation rules (checks.md DR-1): the OWL 2 RL
closure, what the engine's own rules add (an engine whose reasoner leaves part of OWL 2 RL out),
then the project's SPARQL CONSTRUCT rules in the request's order, each seeing what the ones before
it gave. Reasoning and rules repeat until a round adds nothing, as upstream closure builds do
(FCX `src/tools/closure.py`).

- **Bookkeeping left out:** `?x rdf:type owl:Thing` and triples about the W3C vocabularies' own
  terms hold for everything and would trip shapes; an input triple stays.
- **Read-only:** a rule runs as a query, never as an update, so it can only add. An update, or a
  query of another form, is the rule's problem.
- **Deterministic:** a rule may not make blank nodes (a template's `[]` gives a new one in every
  round, so no round would ever add nothing). It sees the closure's own blank nodes as skolem
  IRIs (`triple_lines.SKOLEM_PREFIX`), and what it copies of them comes back as those nodes.
- **Bounded:** at most `MAXIMUM_DERIVATION_ROUNDS` rounds, within the run's limit on inferred
  triples and its time budget.

A rule that cannot run raises `CheckCannotRun` naming the rule, as a closure that cannot be built
does: every check that reads the closure then cannot run, and says why.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.data.checks.dataset.ports import RUN_GRAPH_PREFIX, NotConstruct
from dmw.data.checks.dataset.triple_lines import (
    deskolemised,
    is_blank,
    is_bookkeeping,
    skolemised,
    terms,
)
from dmw.data.checks.outcomes import CheckCannotRun
from dmw.data.sparql_guard import federation_problem
from dmw.kernel.checks import CannotRunReason

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.data.checks.dataset.ports import EngineRun, GraphName, TripleLine
    from dmw.data.checks.outcomes import CheckLimits, RunBudget
    from dmw.kernel.checks import DerivationRule

MAXIMUM_DERIVATION_ROUNDS: Final = 8
"""Reasoning and rules again, until nothing new: FCX's rules settle in two rounds."""
_ROUND_GRAPH: Final = f"{RUN_GRAPH_PREFIX}derivation-input"
_RULES_GRAPH: Final = f"{RUN_GRAPH_PREFIX}derivation-rules"


def closure_lines(
    run: EngineRun,
    inputs: Sequence[GraphName],
    rules: Sequence[DerivationRule],
    limits: CheckLimits,
    budget: RunBudget,
) -> tuple[TripleLine, ...]:
    """The closure of what `inputs` hold, with what the engine's rules and `rules` add and
    their consequences. Within a round the engine's rules run until they settle, so a
    recursive property chain over a long path takes one round, not one per step."""

    def require_within_limit(triple_count: int) -> None:
        if triple_count > limits.maximum_inferred_triples:
            raise CheckCannotRun(
                CannotRunReason.INFERENCE_TOO_LARGE,
                f"The OWL 2 RL closure holds more than {limits.maximum_inferred_triples} "
                "triples (data.checks.maximum_inferred_triples).",
            )

    try:
        given = frozenset(run.lines(inputs))
        reasoned_from = inputs
        for _ in range(MAXIMUM_DERIVATION_ROUNDS):
            triples = run.reason(reasoned_from)
            require_within_limit(len(triples))
            closure = tuple(
                triple for triple in triples if triple in given or not is_bookkeeping(triple)
            )
            run.materialise(_RULES_GRAPH, closure)
            added: set[TripleLine] = set()
            if engine_rules := run.engine_rules(_RULES_GRAPH):
                added = _rule_lines(run, closure, engine_rules, budget, settle=require_within_limit)
            if rules:
                added |= _rule_lines(run, (*closure, *added), rules, budget)
            added -= set(closure)
            if not added:
                return closure
            require_within_limit(len(closure) + len(added))
            budget.require_time()
            given = frozenset((*closure, *added))
            run.materialise(_ROUND_GRAPH, given)
            reasoned_from = (_ROUND_GRAPH,)
        raise no_fixpoint(MAXIMUM_DERIVATION_ROUNDS)
    finally:
        run.materialise(_RULES_GRAPH, ())
        run.materialise(_ROUND_GRAPH, ())


def no_fixpoint(rounds: int) -> CheckCannotRun:
    return CheckCannotRun(
        CannotRunReason.INFERENCE_TOO_LARGE,
        f"The derivation rules or property chains still add triples after {rounds} rounds of "
        "reasoning and rules; a rule that keeps making new values never settles.",
    )


def _rule_lines(
    run: EngineRun,
    closure: Sequence[TripleLine],
    rules: Sequence[DerivationRule],
    budget: RunBudget,
    *,
    settle: Callable[[int], None] | None = None,
) -> set[TripleLine]:
    """What `rules` give on `closure`, each rule reading the closure and the rules before it;
    `CheckCannotRun` naming the first rule that cannot run. With `settle`, the rules run
    again until a pass adds nothing, `settle` checking the size after each pass that does:
    for rules that add no new values, such as property chains, whose recursion would otherwise
    take one round of reasoning per step."""
    store = set(skolemised(closure))
    run.materialise(_RULES_GRAPH, store)
    given: set[TripleLine] = set()
    while True:
        before = len(store)
        for rule in rules:
            budget.require_time()
            triples = _run(run, rule)
            new = [triple for triple in triples if triple not in store]
            run.add(_RULES_GRAPH, new)
            store.update(new)
            given.update(triples)
        if settle is None or len(store) == before:
            return {deskolemised(triple) for triple in given}
        settle(len(store))


def _run(run: EngineRun, rule: DerivationRule) -> tuple[TripleLine, ...]:
    subject = f"The derivation rule {rule.name}"
    problem = federation_problem(rule.construct, subject)
    if problem is not None:
        raise CheckCannotRun(CannotRunReason.INVALID_QUERY, problem)
    try:
        triples = run.construct(rule.construct, (_RULES_GRAPH,))
    except NotConstruct as refusal:
        if refusal.syntax is not None:
            message = f"{subject} is not a SPARQL CONSTRUCT query: {refusal.syntax}"
        else:
            message = f"{subject} is not a CONSTRUCT query; only CONSTRUCT adds triples."
        raise CheckCannotRun(CannotRunReason.INVALID_QUERY, message) from None
    if any(is_blank(term) for triple in triples for term in terms(triple)[::2]):
        raise CheckCannotRun(
            CannotRunReason.INVALID_QUERY,
            f"{subject} makes blank nodes; a derived graph must be the same in every run, so "
            "a rule names what it adds with IRIs or values it found.",
        )
    return triples
