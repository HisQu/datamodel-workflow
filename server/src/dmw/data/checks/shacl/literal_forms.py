"""String literals in the form the run's rdflib graphs hold them.

RDF 1.1 makes `"a"` and `"a"^^xsd:string` one term. Oxigraph and rudof always write the
datatype; rdflib keeps the form it parsed and tells the two apart. So a value from a
native engine would name another term than the reference engine's, and a finding's
involved triple would read as inferred. Each `xsd:string` literal in a native engine's
results is written plain, unless that typed form is in the run's graphs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rdflib import XSD, Literal

if TYPE_CHECKING:
    from collections.abc import Iterable

    from rdflib import Graph


def with_checked_string_literals(results: Graph, checked: Iterable[Graph]) -> Graph:
    graphs = tuple(checked)
    typed = [
        (subject, predicate, object_)
        for subject, predicate, object_ in results
        if isinstance(object_, Literal) and object_.datatype == XSD.string
    ]
    for subject, predicate, object_ in typed:
        if not any((None, None, object_) in graph for graph in graphs):
            results.remove((subject, predicate, object_))
            results.add((subject, predicate, Literal(str(object_))))
    return results
