"""The configured store validates selected data with exact, versioned shape bytes."""

from collections.abc import Iterator
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
import pytest
from rdflib import Graph, Literal, RDF, SH

pytestmark = pytest.mark.integration

DATA = b"""@prefix ex: <urn:dmw:store-test:> .
ex:record a ex:Record ; ex:label "Example" ; ex:evidence [ ex:quote "Example" ] .
"""
SHAPES = b"""@prefix ex: <urn:dmw:store-test:> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
ex:RecordShape a sh:NodeShape ; sh:targetClass ex:Record ;
    sh:property [ sh:path ex:label ; sh:minCount 1 ; sh:datatype xsd:string ] .
"""


@pytest.fixture
def store(request: pytest.FixtureRequest) -> Iterator[httpx.Client]:
    endpoint = request.config.getoption("--fuseki-endpoint")
    if not endpoint:
        pytest.skip("requires --fuseki-endpoint pointing to a disposable local dataset")
    parsed = urlsplit(endpoint)
    assert parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "::1"}
    assert not parsed.username and not parsed.query and not parsed.fragment
    with httpx.Client(
        base_url=endpoint.rstrip("/") + "/", timeout=20, trust_env=False
    ) as client:
        yield client


def _replace(store: httpx.Client, name: str, data: bytes) -> None:
    response = store.put(
        "data",
        params={"graph": name},
        content=data,
        headers={"Content-Type": "text/turtle"},
    )
    response.raise_for_status()


def _validate(store: httpx.Client, name: str, shapes: bytes) -> Graph:
    response = store.post(
        "shacl",
        params={"graph": name},
        content=shapes,
        headers={"Content-Type": "text/turtle", "Accept": "text/turtle"},
    )
    response.raise_for_status()
    return Graph().parse(data=response.content, format="turtle")


def test_named_graph_replay_and_versioned_shapes(store: httpx.Client) -> None:
    root = f"urn:dmw:store-test:{uuid4().hex}"
    data_graph, shapes_v1, shapes_v2 = (
        root + suffix for suffix in (":data", ":shapes:1", ":shapes:2")
    )
    newer_shapes = SHAPES.replace(b"ex:label", b"ex:identifier")
    try:
        _replace(store, data_graph, DATA)
        _replace(store, data_graph, DATA)
        stored = store.get(
            "data", params={"graph": data_graph}, headers={"Accept": "text/turtle"}
        )
        stored.raise_for_status()
        assert len(Graph().parse(data=stored.content, format="turtle")) == 4

        _replace(store, shapes_v1, SHAPES)
        _replace(store, shapes_v2, newer_shapes)
        for shape_graph, expected in ((shapes_v1, True), (shapes_v2, False)):
            selected = store.get(
                "data", params={"graph": shape_graph}, headers={"Accept": "text/turtle"}
            )
            selected.raise_for_status()
            report = _validate(store, data_graph, selected.content)
            assert (None, SH.conforms, Literal(expected)) in report
            if not expected:
                assert (None, RDF.type, SH.ValidationResult) in report

        # The endpoint reports violations; ordinary writes do not enforce these shapes.
        _replace(store, data_graph, DATA.replace(b'ex:label "Example" ; ', b""))
        assert (None, SH.conforms, Literal(False)) in _validate(
            store, data_graph, SHAPES
        )
        _replace(store, data_graph, DATA)
        assert (None, SH.conforms, Literal(True)) in _validate(
            store, data_graph, SHAPES
        )
    finally:
        for name in (data_graph, shapes_v1, shapes_v2):
            response = store.delete("data", params={"graph": name})
            assert response.status_code in {200, 204, 404}


def test_sparql_constraint_reports_the_failing_focus_node(store: httpx.Client) -> None:
    name = f"urn:dmw:store-test:{uuid4().hex}:data"
    shapes = b'''@prefix ex: <urn:dmw:store-test:> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
ex:RecordShape a sh:NodeShape ; sh:targetClass ex:Record ;
    sh:sparql [ sh:message "Expected the fixture label" ;
        sh:select """SELECT $this WHERE {
            $this <urn:dmw:store-test:label> ?label .
            FILTER(STR(?label) != "Example")
        }""" ] .
'''
    try:
        _replace(store, name, DATA)
        assert (None, SH.conforms, Literal(True)) in _validate(store, name, shapes)
        _replace(store, name, DATA.replace(b'"Example"', b'"Different"'))
        report = _validate(store, name, shapes)
        assert (None, SH.conforms, Literal(False)) in report
        assert any(
            str(node) == "urn:dmw:store-test:record"
            for node in report.objects(None, SH.focusNode)
        )
    finally:
        response = store.delete("data", params={"graph": name})
        assert response.status_code in {200, 204, 404}
