"""A closed list of values is closed where the process graph is checked (audit F20).

The ontology names each list as a class under `skos:Concept` whose values are its named
individuals, and a property that takes such a value names the class as its range. Under the
OWL 2 RL closure the range makes any IRI a member of the class, so a class constraint closes
nothing; the cardinality shapes name the accepted values with `sh:in` instead. The ontology
stays the one source of the values: each `sh:in` on a property whose range is such a class
names exactly the class's individuals, and each such property the process graph holds has one.
The lists are also concept schemes (audit F21), each holding exactly its class's values.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

from rdflib import Graph, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCAT, OWL, RDF, RDFS, SH, SKOS

from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE

if TYPE_CHECKING:
    from rdflib.term import Node

CARDINALITIES: Final = (
    Path(__file__).resolve().parents[4]
    / "seed"
    / "library"
    / "items"
    / "shapes"
    / "dmw-process-cardinalities.ttl"
)
NOT_IN_THE_PROCESS_GRAPH: Final = frozenset({URIRef(f"{PROCESS_NAMESPACE}checkOutcome")})
"""Written in a merge's provenance graph, which these shapes do not check."""
OTHER_VOCABULARIES_PROPERTIES: Final = {DCAT.theme: URIRef(f"{PROCESS_NAMESPACE}WorkArea")}
"""A Workflow's work area is its `dcat:theme`, whose range DCAT gives, not the ontology."""


def _ontology() -> Graph:
    return Graph().parse(data=DMWP.turtle, format="turtle")


def _closed_lists(ontology: Graph) -> dict[URIRef, frozenset[URIRef]]:
    """Each closed list's class with the individuals the ontology states of it; a subclass that
    only groups some values of another list, as `dmwp:ReviewResponseKind` does, is no list."""
    concepts = set(ontology.transitive_subjects(RDFS.subClassOf, SKOS.Concept)) - {SKOS.Concept}
    return {
        family: frozenset(
            value
            for value in ontology.subjects(RDF.type, family)
            if isinstance(value, URIRef) and (value, RDF.type, OWL.NamedIndividual) in ontology
        )
        for family in concepts
        if isinstance(family, URIRef)
        and not any(parent in concepts for parent in ontology.objects(family, RDFS.subClassOf))
    }


def _accepted_values(shapes: Graph) -> dict[URIRef, list[frozenset[Node]]]:
    """Each property path with each `sh:in` list a property shape gives it, every member
    counted: a literal in the list is a value the shape accepts too."""
    found: dict[URIRef, list[frozenset[Node]]] = {}
    for shape, listed in shapes.subject_objects(SH["in"]):
        path = shapes.value(shape, SH.path)
        if isinstance(path, URIRef):
            values = frozenset(Collection(shapes, listed))
            found.setdefault(path, []).append(values)
    return found


def test_each_closed_list_is_accepted_by_exactly_its_values() -> None:
    ontology = _ontology()
    lists = _closed_lists(ontology)
    accepted = _accepted_values(Graph().parse(CARDINALITIES, format="turtle"))
    problems: list[str] = []
    ranges = [*ontology.subject_objects(RDFS.range), *OTHER_VOCABULARIES_PROPERTIES.items()]
    for prop, family in ranges:
        if not isinstance(family, URIRef) or family not in lists or not isinstance(prop, URIRef):
            continue
        given = accepted.get(prop)
        if given is None:
            if prop not in NOT_IN_THE_PROCESS_GRAPH:
                problems.append(f"{prop}: no sh:in names the values of {family}")
            continue
        values_of_family: frozenset[Node] = lists[family]
        problems.extend(
            f"{prop}: sh:in names {sorted(map(str, values ^ values_of_family))} apart from {family}"
            for values in given
            if values != values_of_family
        )
    assert problems == []


def test_each_closed_list_is_a_concept_scheme_of_exactly_its_values() -> None:
    ontology = _ontology()
    for family, values in _closed_lists(ontology).items():
        schemes = {ontology.value(value, SKOS.inScheme) for value in values}
        assert len(schemes) == 1, family
        (scheme,) = schemes
        assert (scheme, RDF.type, SKOS.ConceptScheme) in ontology
        assert frozenset(ontology.subjects(SKOS.inScheme, scheme)) == values, family
