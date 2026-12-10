"""Spec (the orchestrator's brief, package held-imports, built provisionally, awaiting
acceptance): a vocabulary a project holds because one of its modules imports it is reasoned on
and never checked. "Held" is decided from what is stored: a module is held when another module
imports its ontology, by its IRI or its version IRI (OWL 2 Structural Specification, section
3.4), and that importer is held itself or is not pinned to the same repository. A project's own
modules, in its one repository or made in DMW, import each other and stay its own."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

from dmw.content.conflicts.term_changes import term_changes
from dmw.content.ontology.model_graph import ModuleGraph, held_modules, model_graph, own_model
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.rdf.terms import RdfTriple

PREFIXES = """
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix ex: <http://example.invalid/> .
"""
HARBOUR = "harbour"
SHIPS = "ships"
TIDES = "tides"
OWN_REPOSITORY = "https://example.invalid/harbour-team/ontologies"
SHIPS_REPOSITORY = "https://example.invalid/ships-team/ships"
HARBOUR_ITEM = "01a15806-d722-75c5-a78e-28ba8305c95a"
SHIPS_ITEM = "01a15806-d722-75c5-a78e-28ba8305c95b"


def _triples(turtle: str) -> tuple[RdfTriple, ...]:
    return (
        OxigraphRdfSyntax().parse_turtle((PREFIXES + turtle).encode(), maximum_triples=100).triples
    )


def _module_graph(name: str, turtle: str) -> ModuleGraph:
    item_id = HARBOUR_ITEM if name == HARBOUR else SHIPS_ITEM
    content = (PREFIXES + turtle).encode()
    syntax = OxigraphRdfSyntax()
    parsed = syntax.parse_turtle(content, maximum_triples=100)
    blob = hashlib.sha1(content, usedforsecurity=False).hexdigest()
    return ModuleGraph(
        reference=VersionRef.parse(f"{item_id}@{blob}"),
        name=name,
        prefixes=dict(parsed.prefixes),
        graph=canonical_graph(parsed.triples, syntax),
    )


def _modules() -> dict[str, tuple[RdfTriple, ...]]:
    return {
        HARBOUR: _triples("ex:harbour a owl:Ontology ; owl:imports ex:ships ."),
        SHIPS: _triples(
            "ex:ships a owl:Ontology ; owl:versionIRI ex:ships-2 ; owl:imports ex:tides ."
        ),
        TIDES: _triples("ex:tides a owl:Ontology ."),
    }


def test_an_import_pinned_to_another_repository_is_held_and_so_is_what_it_imports() -> None:
    held = held_modules(_modules(), {HARBOUR: OWN_REPOSITORY, SHIPS: SHIPS_REPOSITORY})

    # Tides comes from nowhere the pins name, like ships' own repository: ships is held, so
    # what it imports is held with it.
    assert held == {SHIPS, TIDES}


def test_a_module_made_in_dmw_holds_the_pinned_vocabulary_it_imports() -> None:
    assert held_modules(_modules(), {SHIPS: SHIPS_REPOSITORY, TIDES: SHIPS_REPOSITORY}) == {
        SHIPS,
        TIDES,
    }


def test_modules_of_one_repository_or_none_are_the_projects_own() -> None:
    assert held_modules(_modules(), {}) == frozenset()
    same = dict.fromkeys((HARBOUR, SHIPS, TIDES), OWN_REPOSITORY)
    assert held_modules(_modules(), same) == frozenset()


def test_an_import_by_version_iri_holds_the_module_that_names_it() -> None:
    modules = _modules() | {
        HARBOUR: _triples("ex:harbour a owl:Ontology ; owl:imports ex:ships-2 .")
    }

    assert SHIPS in held_modules(modules, {SHIPS: SHIPS_REPOSITORY})


def test_the_conflict_check_compares_the_models_without_what_they_hold() -> None:
    # Spec: package held-imports: a held vocabulary's statements are never the project's
    # change, so adding one changes none of the terms the project's own modules name.
    own = _module_graph(
        HARBOUR, "ex:harbour a owl:Ontology ; owl:imports ex:ships .\nex:Ship a owl:Class ."
    )
    ships = _module_graph(
        SHIPS, "ex:ships a owl:Ontology .\nex:Ship a owl:Class ; owl:disjointWith ex:Harbour ."
    )
    pins = {SHIPS_ITEM: SHIPS_REPOSITORY}

    assert term_changes(model_graph((own,)), own_model(model_graph((own, ships)), pins)) == ()
    assert term_changes(model_graph((own,)), model_graph((own, ships))) != ()
