"""OWL 2 RL's property chain rule (prp-spo2) as derivation rules.

`reasonable` applies the other OWL 2 RL property rules but leaves prp-spo2 out: from
`P owl:propertyChainAxiom (p1 … pn)` and `x p1 … pn y` it never adds `x P y`. Each chain
the closure declares becomes a CONSTRUCT with a SPARQL property path, run until it settles
in the closure's fixpoint before the project's own rules (`derivation.py`), so what a chain
gives is reasoned on again. A chain step may be a property or its inverse
(`[ owl:inverseOf p ]`); a chain with any other step, a list that is not one, or an IRI a
query cannot write is left out, as a reasoner skips an axiom it cannot read. This module
goes once the pinned `reasonable` applies prp-spo2 itself (checks.md, step 2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rdflib import OWL, URIRef
from rdflib.collection import Collection

from dmw.kernel.checks import DerivationRule
from dmw.kernel.errors import DmwError
from dmw.kernel.rdf import Iri

if TYPE_CHECKING:
    from rdflib import Graph
    from rdflib.term import Node


def chain_rules(closure: Graph) -> tuple[DerivationRule, ...]:
    """One rule per property chain `closure` declares, in a stable order."""
    rules = []
    for chained, head in closure.subject_objects(OWL.propertyChainAxiom):
        try:
            members = list(Collection(closure, head))
        except ValueError:  # a list that loops back on itself
            continue
        steps = [_path_step(closure, member) for member in members]
        if _iri(chained) is None or len(steps) < 2 or None in steps:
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
    if (iri := _iri(step)) is not None:
        return f"<{iri}>"
    inverted = _iri(graph.value(step, OWL.inverseOf))
    return None if inverted is None else f"^<{inverted}>"


def _iri(node: Node | None) -> str | None:
    """`node` as an absolute IRI a query writes between `<` and `>` (`Iri`), or `None`."""
    if not isinstance(node, URIRef):
        return None
    try:
        return Iri(str(node)).value
    except DmwError:
        return None
