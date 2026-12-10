"""Every term DMW's writers emit is declared where DMW reasons on it (audit row D8, fix F03,
package ontology-imports; OWL 2 Structural Specification, section 5.8: an OWL 2 DL ontology
declares each class and property it uses).

The writers' example outputs (`dmw_process_ontology_examples.WRITERS`: the process graph and a
run's provenance) use classes and properties. Each must be declared by DMW's ontologies (the
process ontology and the DMW terms) or by the vocabularies the process ontology imports and
the project "DMW process ontology" holds (PROV-O, P-Plan 1.3 and SKOS; package held-imports), which
the checks reason on, and not only the `dmwp:` terms that `ontology_core.missing_writer_terms`
checks at run time. The W3C vocabularies' own
terms and the per-item classes a graph declares itself need no declaration there.

Today's gaps are in `UNDECLARED`, each with its reason. The list only shrinks: a new
undeclared term fails, and a declared one must leave the list.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from rdflib import OWL, RDF, RDFS, Graph, URIRef

from dmw.kernel.released_ontologies import released_ontology
from tests.seed.dmw_process_ontology_examples import WRITERS

HELD_MODULES: Final = (
    Path(__file__).resolve().parents[4]
    / "seed"
    / "dmw-process-ontology"
    / "items"
    / "ontology-modules"
)
"""PROV-O, P-Plan 1.3 and SKOS, as the project holds them."""
UNDECLARED: Final[dict[str, str]] = {}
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
    held = sorted(HELD_MODULES.glob("*.ttl"))
    assert [path.name for path in held] == ["p-plan.ttl", "prov-o.ttl", "skos.ttl"]
    for path in held:
        ontologies.parse(path, format="turtle")

    emitted: set[URIRef] = set()
    for write in WRITERS.values():
        emitted |= _used(write())

    assert emitted, "the writers' examples use no term: nothing was checked"
    assert sorted(str(term) for term in emitted - _declared(ontologies)) == sorted(UNDECLARED)
