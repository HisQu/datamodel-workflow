"""Every term DMW's writers emit is declared where DMW reasons on it (audit row D8, fix F03,
package ontology-imports; OWL 2 Structural Specification, section 5.8: an OWL 2 DL ontology
declares each class and property it uses).

The writers' example outputs (`dmw_process_ontology_examples.WRITERS`: the process graph and a
run's provenance) use classes and properties. Each must be declared by DMW's ontologies (the
process ontology and the DMW terms), which the checks reason on, and not only the `dmwp:`
terms that `ontology_core.missing_writer_terms` checks at run time. The W3C vocabularies' own
terms and the per-item classes a graph declares itself need no declaration there.

Today's gaps are in `UNDECLARED`, each with its reason. The list only shrinks: a new
undeclared term fails, and a declared one must leave the list.
"""

from __future__ import annotations

from typing import Final

from rdflib import OWL, RDF, RDFS, Graph, URIRef

from dmw.kernel.released_ontologies import released_ontology
from tests.seed.dmw_process_ontology_examples import WRITERS

_HELD_IMPORTS: Final = (
    "Declared by PROV-O or P-Plan 1.3, which the process ontology imports and DMW does not "
    "hold yet; they wait for the held-imports package, and QP-13 names them as missing."
)
UNDECLARED: Final = {
    "http://purl.org/net/p-plan#Activity": _HELD_IMPORTS,
    "http://purl.org/net/p-plan#correspondsToStep": _HELD_IMPORTS,
    "http://purl.org/net/p-plan#hasInputVar": _HELD_IMPORTS,
    "http://purl.org/net/p-plan#isOutputVarOf": _HELD_IMPORTS,
    "http://purl.org/net/p-plan#isPreceededBy": (
        "P-Plan 1.2's spelling (2013); P-Plan 1.3, the version DMW holds, defines "
        "isPrecededBy and not this one. The writer should write 1.3's term."
    ),
    "http://purl.org/net/p-plan#isStepOfPlan": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#Activity": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#Association": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#Entity": (
        "dmw-terms.ttl 1.0.0 declared it; 1.1.0 states nothing about another vocabulary's "
        "terms, since DMW adds that file to every project's model. " + _HELD_IMPORTS
    ),
    "http://www.w3.org/ns/prov#Person": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#Plan": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#SoftwareAgent": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#actedOnBehalfOf": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#agent": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#endedAtTime": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#generated": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#generatedAtTime": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#hadPlan": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#hadRole": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#qualifiedAssociation": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#startedAtTime": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#used": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#wasAssociatedWith": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#wasDerivedFrom": _HELD_IMPORTS,
    "http://www.w3.org/ns/prov#wasGeneratedBy": _HELD_IMPORTS,
}
DECLARATIONS: Final = (
    OWL.Class,
    OWL.ObjectProperty,
    OWL.DatatypeProperty,
    OWL.AnnotationProperty,
    RDFS.Datatype,
)
W3C: Final = (str(RDF), str(RDFS), str(OWL), "http://www.w3.org/2001/XMLSchema#")


def _declared(graph: Graph) -> set[URIRef]:
    return {
        subject
        for kind in DECLARATIONS
        for subject in graph.subjects(RDF.type, kind)
        if isinstance(subject, URIRef)
    }


def _used(graph: Graph) -> set[URIRef]:
    """The classes and properties `graph` uses, less what it declares itself."""
    used = {predicate for predicate in graph.predicates() if isinstance(predicate, URIRef)}
    used |= {kind for kind in graph.objects(None, RDF.type) if isinstance(kind, URIRef)}
    return {term for term in used - _declared(graph) if not str(term).startswith(W3C)}


def test_every_term_the_writers_emit_is_declared_by_dmws_ontologies() -> None:
    ontologies = Graph()
    for release in ("dmw-process", "dmw-terms"):
        ontologies.parse(data=released_ontology(release).turtle, format="turtle")

    emitted: set[URIRef] = set()
    for write in WRITERS.values():
        emitted |= _used(write())

    assert emitted, "the writers' examples use no term: nothing was checked"
    assert sorted(str(term) for term in emitted - _declared(ontologies)) == sorted(UNDECLARED)
