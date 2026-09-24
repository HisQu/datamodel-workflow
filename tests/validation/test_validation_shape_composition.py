"""Shape inputs share bounded canonical composition across modelling and publication."""

from dataclasses import replace

import pytest
from rdflib import Graph

from src.datamodel_workflow.rdf import combined_rdf_input, parse_rdf
from src.datamodel_workflow.validation.identity import digest
from src.datamodel_workflow.validation.models import RdfInput


def _rdf(path: str, text: str) -> RdfInput:
    content = text.encode("utf-8")
    return RdfInput(path, content, digest(content))


def test_combined_shapes_are_canonical_and_bounded() -> None:
    first = _rdf("one.ttl", "<https://example.test/S1> a <http://www.w3.org/ns/shacl#NodeShape> .")
    second = _rdf("two.ttl", "<https://example.test/S2> a <http://www.w3.org/ns/shacl#NodeShape> .")
    combined = combined_rdf_input("combined.nt", (first, second), max_triples=2, format="nt")
    graph = parse_rdf(combined, 2)
    assert isinstance(graph, Graph) and len(graph) == 2
    assert combined.content == combined_rdf_input(
        "combined.nt", (second, first), max_triples=2, format="nt",
    ).content
    with pytest.raises(ValueError, match="combined RDF source modules exceed triple limit"):
        combined_rdf_input("combined.nt", (first, second), max_triples=1)
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        combined_rdf_input("combined.nt", (replace(first, content=b"tampered"),), max_triples=2)
