"""String literals in the form the run's rdflib graphs hold them.

RDF 1.1 makes `"a"` and `"a"^^xsd:string` one term. rudof always writes the datatype,
pySHACL on Oxigraph (from 0.40.2) never; rdflib keeps the form it parsed and tells the two
apart. So a value from a native engine could name another term than the reference engine's,
and a finding's involved triple would read as inferred. Each string literal in a native
engine's results keeps its form if the run's graphs hold it, takes the other form if they
hold only that, and is written plain otherwise.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rdflib import XSD, Literal

if TYPE_CHECKING:
    from collections.abc import Iterable

    from rdflib import Graph


def with_checked_string_literals(results: Graph, checked: Iterable[Graph]) -> Graph:
    graphs = tuple(checked)

    def held(term: Literal) -> bool:
        return any((None, None, term) in graph for graph in graphs)

    strings = [
        (subject, predicate, object_)
        for subject, predicate, object_ in results
        if isinstance(object_, Literal)
        and object_.language is None
        and object_.datatype in {None, XSD.string}
    ]
    for subject, predicate, object_ in strings:
        if held(object_):
            continue
        typed = object_.datatype is not None
        other = Literal(str(object_)) if typed else Literal(str(object_), datatype=XSD.string)
        if typed or held(other):
            results.remove((subject, predicate, object_))
            results.add((subject, predicate, other))
    return results
