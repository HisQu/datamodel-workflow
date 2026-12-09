"""OWL 2 RL's property chain rule (prp-spo2) as derivation rules.

`reasonable` applies the other OWL 2 RL property rules but leaves prp-spo2 out: from
`P owl:propertyChainAxiom (p1 … pn)` and `x p1 … pn y` it never adds `x P y`. Each chain
the closure declares becomes a CONSTRUCT with a SPARQL property path, run in the closure's
fixpoint with the project's own rules (`derivation.py`), so what a chain gives is reasoned
on again. A chain step may be a property or its inverse (`[ owl:inverseOf p ]`); a chain
with any other step is left out, as a reasoner skips an axiom it cannot read.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rdflib import OWL, URIRef
from rdflib.collection import Collection

from dmw.kernel.checks import DerivationRule

if TYPE_CHECKING:
    from rdflib import Graph
    from rdflib.term import Node


def chain_rules(closure: Graph) -> tuple[DerivationRule, ...]:
    """One rule per property chain `closure` declares, in a stable order."""
    rules = []
    for chained, head in closure.subject_objects(OWL.propertyChainAxiom):
        steps = [_path_step(closure, step) for step in Collection(closure, head)]
        if not isinstance(chained, URIRef) or len(steps) < 2 or None in steps:
            continue
        path = "/".join(step for step in steps if step is not None)
        rules.append(
            DerivationRule(
                name=f"the property chain of <{chained}> (OWL 2 RL prp-spo2)",
                construct=f"CONSTRUCT {{ ?x <{chained}> ?y }} WHERE {{ ?x {path} ?y }}",
            )
        )
    return tuple(sorted(rules, key=lambda rule: rule.construct))


def _path_step(graph: Graph, step: Node) -> str | None:
    if isinstance(step, URIRef):
        return f"<{step}>"
    inverted = graph.value(step, OWL.inverseOf)
    return f"^<{inverted}>" if isinstance(inverted, URIRef) else None
