"""The schema links permitted alongside asserted instance data."""

from __future__ import annotations

from rdflib import Graph, URIRef
from rdflib.namespace import RDFS


def named_subclass_links(tbox: Graph) -> Graph:
    """Keep explicit named-class hierarchy without ontology-side instance facts."""
    links = Graph()
    for child, parent in tbox.subject_objects(RDFS.subClassOf):
        if isinstance(child, URIRef) and isinstance(parent, URIRef):
            links.add((child, RDFS.subClassOf, parent))
    return links
