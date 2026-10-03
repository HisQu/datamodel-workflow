"""Shape inputs share bounded canonical composition across modelling and publication."""

from dataclasses import replace

import pytest
from rdflib import Graph

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.rdf import graphs
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.datamodel.validation.models import RdfInput


def _rdf(path: str, text: str) -> RdfInput:
    content = text.encode("utf-8")
    return RdfInput(path, content, digest(content))


def test_serializer_output_type_is_an_internal_invariant(monkeypatch) -> None:
    monkeypatch.setattr(
        Graph, "serialize", lambda *_args, **_kwargs: b"unexpected output"
    )
    with pytest.raises(IntegrityViolation) as rejected:
        graphs.canonical_rdf_input("canonical.nt", Graph())
    assert rejected.value.code == "integrity_violation"


def test_combined_shapes_are_canonical_and_bounded() -> None:
    first = _rdf(
        "one.ttl",
        "<https://example.test/S1> a <http://www.w3.org/ns/shacl#NodeShape> .",
    )
    second = _rdf(
        "two.ttl",
        "<https://example.test/S2> a <http://www.w3.org/ns/shacl#NodeShape> .",
    )
    combined = graphs.combined_rdf_input(
        "combined.nt", (first, second), max_triples=2, format="nt"
    )
    graph = graphs.parse_rdf(combined, 2)
    assert isinstance(graph, Graph) and len(graph) == 2
    assert (
        combined.content
        == graphs.combined_rdf_input(
            "combined.nt",
            (second, first),
            max_triples=2,
            format="nt",
        ).content
    )
    before = (first, second, combined)
    assert len(graph) > 1
    with pytest.raises(
        ValueError, match=r"^combined RDF source modules exceed triple limit$"
    ):
        graphs.combined_rdf_input("combined.nt", (first, second), max_triples=1)
    assert digest(b"tampered") != first.sha256
    with pytest.raises(InvalidRequest) as rejected:
        graphs.combined_rdf_input(
            "combined.nt", (replace(first, content=b"tampered"),), max_triples=2
        )
    assert rejected.value.code == "rdf.input.content_hash_mismatch"
    assert (first, second, combined) == before
    assert (
        graphs.combined_rdf_input(
            "combined.nt", (first, second), max_triples=2, format="nt"
        )
        == combined
    )
