"""Spec (the orchestrator's brief, package ontology-imports; Johannes, 10 Dec: "in the DMW i
don'T see the used ontologies like prov-o and p-plan? is that a bug?"): DMW fetches no import
(content D-8), so an `owl:imports` target is held only when a module of the version declares
that ontology, by its IRI or its version IRI (OWL 2 Structural Specification, section 3.4). Every
target no module holds is named, per module that imports it; none is skipped silently."""

from __future__ import annotations

import hashlib

from dmw.content.ontology.model_graph import ModuleGraph, missing_imports, model_graph
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.refs import VersionRef

PREFIXES = """
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix ex: <http://example.invalid/> .
"""
HARBOUR = "01a15806-d722-75c5-a78e-28ba8305c95a"
SHIPS = "01a15806-d722-75c5-a78e-28ba8305c95b"


def _module(item_id: str, turtle: str) -> ModuleGraph:
    syntax = OxigraphRdfSyntax()
    content = (PREFIXES + turtle).encode()
    parsed = syntax.parse_turtle(content, maximum_triples=100)
    blob = hashlib.sha1(content, usedforsecurity=False).hexdigest()
    return ModuleGraph(
        reference=VersionRef.parse(f"{item_id}@{blob}"),
        name=item_id,
        prefixes=dict(parsed.prefixes),
        graph=canonical_graph(parsed.triples, syntax),
    )


def _missing(*modules: ModuleGraph) -> dict[str, tuple[str, ...]]:
    return {
        str(reference.item_id): targets
        for reference, targets in missing_imports(model_graph(modules)).items()
    }


def test_an_import_no_module_holds_is_named_with_the_module_that_imports_it() -> None:
    harbour = _module(
        HARBOUR,
        "ex:harbour a owl:Ontology ; owl:imports ex:ships , ex:tides .",
    )

    assert _missing(harbour) == {
        HARBOUR: ("http://example.invalid/ships", "http://example.invalid/tides")
    }


def test_a_module_holds_an_import_by_its_ontology_iri_or_its_version_iri() -> None:
    harbour = _module(
        HARBOUR,
        "ex:harbour a owl:Ontology ; owl:imports ex:ships , <http://example.invalid/tides/2.0> .",
    )
    ships = _module(
        SHIPS,
        "ex:ships a owl:Ontology .\n"
        "ex:tides a owl:Ontology ; owl:versionIRI <http://example.invalid/tides/2.0> .",
    )

    assert _missing(harbour, ships) == {}


def test_a_held_modules_own_imports_are_checked_too() -> None:
    harbour = _module(HARBOUR, "ex:harbour a owl:Ontology ; owl:imports ex:ships .")
    ships = _module(SHIPS, "ex:ships a owl:Ontology ; owl:imports ex:keels .")

    assert _missing(harbour, ships) == {SHIPS: ("http://example.invalid/keels",)}


def test_an_import_matches_exactly_never_by_a_similar_iri() -> None:
    # PROV-O's namespace document is not its ontology IRI: `prov#` vs `prov-o#`.
    harbour = _module(
        HARBOUR, "ex:harbour a owl:Ontology ; owl:imports <http://example.invalid/ships#> ."
    )
    ships = _module(SHIPS, "ex:ships a owl:Ontology .")

    assert _missing(harbour, ships) == {HARBOUR: ("http://example.invalid/ships#",)}


def test_only_an_ontologys_own_version_iri_holds_an_import() -> None:
    # Spec: section 3.4 names an ontology's version IRI; the same predicate on a term holds
    # nothing (Sol review of 10 Dec), as QP-13 reads it.
    harbour = _module(
        HARBOUR,
        "ex:harbour a owl:Ontology ; owl:imports ex:tides . ex:note owl:versionIRI ex:tides .",
    )

    assert _missing(harbour) == {HARBOUR: ("http://example.invalid/tides",)}
