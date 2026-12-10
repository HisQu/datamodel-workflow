"""Spec (the orchestrator's brief, package held-imports, built provisionally, awaiting
acceptance): a vocabulary a project holds because one of its modules imports it is reasoned on
and never checked. "Held" is decided from what is stored: a module is held when another module
imports its ontology, by its IRI or its version IRI (OWL 2 Structural Specification, section
3.4), and that importer is held itself or is not pinned to the same repository. A project's own
modules, in its one repository or made in DMW, import each other and stay its own."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.ontology.model_graph import held_modules
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax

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


def _triples(turtle: str) -> tuple[RdfTriple, ...]:
    return (
        OxigraphRdfSyntax().parse_turtle((PREFIXES + turtle).encode(), maximum_triples=100).triples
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
