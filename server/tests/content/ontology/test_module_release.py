"""A module's release is what its own file names (Daniel's D-4, issue #247): the
`owl:versionInfo` of the one ontology it declares, so a guideline never has to repeat it."""

from __future__ import annotations

import hashlib

import pytest

from dmw.content.ontology.model_graph import ModuleGraph, module_release
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.refs import VersionRef

PREFIXES = """
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix ex: <http://example.invalid/harbour#> .
"""


def _module(turtle: str) -> ModuleGraph:
    syntax = OxigraphRdfSyntax()
    content = (PREFIXES + turtle).encode()
    parsed = syntax.parse_turtle(content, maximum_triples=100)
    blob = hashlib.sha1(content, usedforsecurity=False).hexdigest()
    return ModuleGraph(
        reference=VersionRef.parse(f"01a15806-d722-75c5-a78e-28ba8305c95a@{blob}"),
        name="Harbour 0.1.0",
        prefixes=dict(parsed.prefixes),
        graph=canonical_graph(parsed.triples, syntax),
    )


def test_the_release_is_the_ontologys_own_version_info_not_the_modules_name() -> None:
    module = _module('<http://example.invalid/harbour> a owl:Ontology ; owl:versionInfo "0.3.1" .')

    assert module_release(module) == "0.3.1"


@pytest.mark.parametrize(
    "turtle",
    [
        pytest.param("ex:Quay a owl:Class .", id="no ontology"),
        pytest.param("<http://example.invalid/harbour> a owl:Ontology .", id="no version"),
        pytest.param(
            '<http://example.invalid/a> a owl:Ontology ; owl:versionInfo "1.0.0" .\n'
            '<http://example.invalid/b> a owl:Ontology ; owl:versionInfo "2.0.0" .',
            id="two ontologies",
        ),
        pytest.param(
            '<http://example.invalid/harbour> a owl:Ontology ; owl:versionInfo "1.0.0", "1.1.0" .',
            id="two versions",
        ),
    ],
)
def test_a_module_that_names_no_single_release_has_none(turtle: str) -> None:
    assert module_release(_module(turtle)) is None
