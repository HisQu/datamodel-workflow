"""The shared query adapter must recover both RL-visible empty classes."""

from __future__ import annotations

from typing import override

import pyoxigraph
import pytest

from dmw_check_ab.graphdb_rules import with_dmw_rules
from dmw_check_ab.graphdb_server import GraphdbServer


class QueryServer(GraphdbServer):
    def __init__(self, data: str) -> None:
        super().__init__("unused", "/never/read/license")
        self.store = pyoxigraph.Store()
        self.store.load(input=data, format=pyoxigraph.RdfFormat.TURTLE)

    @override
    def query(self, repo: str, query: str) -> bytes:
        solutions = self.store.query(query)
        assert isinstance(solutions, pyoxigraph.QuerySolutions)
        payload = solutions.serialize(format=pyoxigraph.QueryResultsFormat.JSON)
        assert isinstance(payload, bytes)
        return payload


@pytest.mark.parametrize(
    "definition",
    [
        ":C rdfs:subClassOf :A, :B .",
        ":C rdfs:subClassOf [ owl:intersectionOf (:A :B) ] .",
    ],
)
def test_extra_queries_find_empty_class_even_without_instances(definition: str) -> None:
    server = QueryServer(
        """@prefix : <urn:h33:> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        :A owl:disjointWith :B . """
        + definition
    )
    assert with_dmw_rules(server, "fixture") == ("urn:h33:C",)
