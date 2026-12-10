"""What the Data model page shows of a module (F29): its ontology header, and each term's
definition in every language, so the page can choose the reader's own."""

from __future__ import annotations

import hashlib

from dmw.content.ontology.model_graph import (
    ModuleGraph,
    OntologyHeader,
    TermLabel,
    model_graph,
    ontology_header,
)
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.refs import VersionRef

PREFIXES = """
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix ex: <http://example.invalid/harbour#> .
"""


def _module(turtle: str) -> ModuleGraph:
    syntax = OxigraphRdfSyntax()
    content = (PREFIXES + turtle).encode()
    parsed = syntax.parse_turtle(content, maximum_triples=100)
    blob = hashlib.sha1(content, usedforsecurity=False).hexdigest()
    return ModuleGraph(
        reference=VersionRef.parse(f"01a15806-d722-75c5-a78e-28ba8305c95a@{blob}"),
        name="Harbour",
        prefixes=dict(parsed.prefixes),
        graph=canonical_graph(parsed.triples, syntax),
    )


def test_the_header_is_what_the_modules_one_ontology_says_of_itself() -> None:
    module = _module("""
<http://example.invalid/harbour> a owl:Ontology ;
    owl:versionIRI <http://example.invalid/harbour/0.2.0> ;
    dcterms:title "Harbour"@en, "Hafen"@de ;
    rdfs:label "harbour module" ;
    dcterms:description "Quays and ships."@en ;
    owl:imports <http://example.invalid/ships>, <http://example.invalid/basis> .
""")

    assert ontology_header(module) == OntologyHeader(
        iri="http://example.invalid/harbour",
        version_iri="http://example.invalid/harbour/0.2.0",
        # dcterms:title wins over rdfs:label, in every language it gives.
        titles=(TermLabel("Hafen", "de"), TermLabel("Harbour", "en")),
        descriptions=(TermLabel("Quays and ships.", "en"),),
        imports=("http://example.invalid/basis", "http://example.invalid/ships"),
    )


def test_a_module_without_one_ontology_has_no_header() -> None:
    assert ontology_header(_module("ex:Quay a owl:Class .")) is None


def test_a_term_card_keeps_its_definition_in_every_language() -> None:
    module = _module("""
ex:Quay a owl:Class ;
    skos:definition "A place to moor."@en, "Ein Anlegeplatz."@de ;
    rdfs:comment "Not the definition." .
""")

    term = model_graph((module,)).terms["http://example.invalid/harbour#Quay"]

    assert term.definitions == (
        TermLabel("Ein Anlegeplatz.", "de"),
        TermLabel("A place to moor.", "en"),
    )
    # Agents read one: English (or untagged) first, as before.
    assert term.definition == "A place to moor."
