"""Which shapes rudof runs (checks.md, SHACL engines): only node shapes whose property
shapes use the constraints the differential test holds identical, each with one message;
every other shape stays with pySHACL, with the reason."""

from __future__ import annotations

from typing import Final

from rdflib import Graph, URIRef

from dmw.data.checks.shacl.shape_routing import route_shapes, shapes_subgraph, without_shapes

EX: Final = "http://example.invalid/routing#"
SHAPES: Final = f"""
@prefix ex: <{EX}> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:Plain a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:property [ sh:path ex:name ; sh:minCount 1 ; sh:datatype xsd:string ;
                  sh:severity sh:Warning ; sh:message "A person has a name." ] .
ex:Sparql a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:sparql [ sh:select "SELECT $this WHERE {{ $this ex:p ?o }}" ] .
ex:ClassValue a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:property [ sh:path ex:knows ; sh:class ex:Person ; sh:message "Knows persons." ] .
ex:Unworded a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:property [ sh:path ex:age ; sh:maxCount 1 ] .
ex:Inverse a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:property [ sh:path [ sh:inversePath ex:knows ] ; sh:minCount 1 ; sh:message "Known." ] .
ex:Referenced a sh:NodeShape ; sh:targetNode ex:gerold .
ex:User a sh:NodeShape ; sh:targetClass ex:Group ; sh:node ex:Referenced .
"""


def _shapes() -> Graph:
    graph = Graph()
    graph.parse(data=SHAPES, format="turtle")
    return graph


def test_only_plain_core_shapes_go_to_rudof_and_every_other_shape_says_why() -> None:
    routing = route_shapes(_shapes())

    assert routing.rudof == (URIRef(f"{EX}Plain"),)
    assert {str(routed.shape).removeprefix(EX): routed.reason for routed in routing.pyshacl} == {
        "ClassValue": "sh:class in a property shape",
        "Inverse": "a property path other than one IRI",
        "Referenced": "a shape another shape refers to",
        "Sparql": "SHACL-SPARQL",
        "Unworded": "a property shape without exactly one sh:message",
        "User": "sh:node",
    }


def test_the_two_shape_graphs_split_the_shapes_without_losing_one() -> None:
    shapes = _shapes()
    rudof = route_shapes(shapes).rudof

    for_rudof = shapes_subgraph(shapes, rudof)
    rest = without_shapes(shapes, rudof)

    assert len(for_rudof) + len(rest) == len(shapes)
    assert set(for_rudof.subjects()) & set(rest.subjects()) == set()
    assert route_shapes(rest).rudof == ()
