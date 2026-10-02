"""Frozen RDF selections preserve full connected axioms and exact module scope."""

from dataclasses import replace

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDFS

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.knowledge.selection import frozen_ontology
from datamodel_workflow.rdf.graphs import RdfInput, RdfParseError
from datamodel_workflow.runtime.bounded_execution import run_bounded
from tests.support.knowledge import AXIOM_TBOX, EX


def source(path, text):
    return RdfInput(path, text.encode(), utf8_sha256(text))


def test_nested_restrictions_lists_and_reified_axioms_are_exact_and_stable():
    module = source(
        "core.ttl",
        AXIOM_TBOX
        + f'\n<{EX.Petition}> <{RDFS.comment}> """Exact\nmultiline ?? literal"""@en .',
    )
    index = run_bounded(
        frozen_ontology, ((module,), 1000), seconds=5, label="test axiom index"
    )
    selected = index.select(iris=(str(EX.Petition),), max_characters=12_000)
    graph = Graph().parse(data=selected.content, format="nt")
    assert list(graph.objects(None, OWL.minCardinality))
    assert list(graph.objects(None, OWL.intersectionOf))
    assert list(graph.objects(None, OWL.annotatedSource)) == [EX.Petition]
    assert "Reviewed axiom" in selected.content
    assert (
        str(next(graph.objects(EX.Petition, RDFS.comment)))
        == "Exact\nmultiline ?? literal"
    )
    assert "Unrelated neighboring named definition" not in selected.content
    assert len(graph) == selected.total_triples and selected.omitted_triples == 0
    assert selected == frozen_ontology((module,), 1000).select(
        iris=(str(EX.Petition),), max_characters=12_000
    )
    short = index.select(iris=(str(EX.Petition),), max_characters=600)
    assert short.omitted_triples > 0
    assert (
        len(Graph().parse(data=short.content, format="nt")) + short.omitted_triples
        == short.total_triples
    )


def test_modules_do_not_merge_same_blank_labels_and_cycles_are_bounded():
    first = source(
        "first.ttl",
        f"<{EX.Petition}> <{RDFS.subClassOf}> _:same . _:same <{OWL.onProperty}> <{EX.one}> ; <{OWL.someValuesFrom}> _:same .",
    )
    second = source(
        "second.ttl",
        f"<{EX.Document}> <{RDFS.subClassOf}> _:same . _:same <{OWL.onProperty}> <{EX.two}> .",
    )
    index = frozen_ontology((first, second), 100)
    selected = index.select(iris=(str(EX.Petition),), max_characters=12_000)
    assert str(EX.one) in selected.content and str(EX.two) not in selected.content
    assert selected.paths == ("first.ttl",)
    assert index.select(paths=("second.ttl",), max_characters=12_000).total_triples == 2
    assert index == frozen_ontology((second, first), 100)
    with pytest.raises(InvalidRequest) as unknown:
        index.select(iris=(str(EX.Unknown),), max_characters=12_000)
    assert unknown.value.code == "knowledge.subset.unknown_term"
    with pytest.raises(RdfParseError):
        frozen_ontology((first, second), 2)
    with pytest.raises(InvalidRequest) as mismatch:
        frozen_ontology((replace(first, content=b"changed"),), 100)
    assert mismatch.value.code == "rdf.input.content_hash_mismatch"


@pytest.mark.parametrize(
    "prefix,expected",
    [
        ("", "https://example.test/pinned/Person"),
        ("@base <https://explicit.test/> .", "https://explicit.test/Person"),
    ],
)
def test_relative_iris_resolve_against_pinned_identity_or_authored_base(
    prefix, expected
):
    module = source("core.ttl", prefix + f"<Person> a <{OWL.Class}> .")
    index = frozen_ontology(
        (module,), 10, bases={"core.ttl": "https://example.test/pinned/ontology"}
    )
    graph = Graph().parse(data=index.select(max_characters=12_000).content, format="nt")
    assert (URIRef(expected), None, None) in graph
