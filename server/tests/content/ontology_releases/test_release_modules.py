"""Spec: an ontology may keep terms in a module on top of it, in its namespace and its edit
file (package ontology-modules; built provisionally, awaiting acceptance). A release writes the
core without any statement that names a module term, and each module with one ontology
header that imports the core's version; nothing is lost or written twice, and a term that two
parts define is refused. Fictional ontology."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.ontology_releases.release_header import release_header
from dmw.content.ontology_releases.release_modules import ReleaseParts, release_parts
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import Iri, RdfTriple
from dmw.kernel.errors import DmwError

ONTOLOGY: Final = "http://example.invalid/fictional"
SOURCE: Final = f"""
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix ex: <{ONTOLOGY}#> .
<{ONTOLOGY}> a owl:Ontology ;
    owl:versionIRI <{ONTOLOGY}/2.1.0> ;
    owl:versionInfo "2.1.0" ;
    skos:changeNote "2.1.0: a display module."@en .
<{ONTOLOGY}/display> dcterms:isPartOf <{ONTOLOGY}> ; rdfs:label "Display module"@en .
ex:Monk a owl:Class ; rdfs:label "Monk"@en ; rdfs:isDefinedBy <{ONTOLOGY}> ;
    ex:shownAs "monk" .
ex:Abbot a owl:Class ; rdfs:isDefinedBy <{ONTOLOGY}> ; rdfs:subClassOf ex:Monk .
ex:Card a owl:Class ; rdfs:isDefinedBy <{ONTOLOGY}/display> ; rdfs:subClassOf
    [ a owl:Restriction ; owl:onProperty ex:shows ; owl:someValuesFrom ex:Monk ] .
ex:shows a owl:ObjectProperty ; rdfs:isDefinedBy <{ONTOLOGY}> .
ex:shownAs a owl:AnnotationProperty ; rdfs:isDefinedBy <{ONTOLOGY}/display> .
"""
DISPLAY_TERMS: Final = {
    Iri(f"{ONTOLOGY}#Card"),
    Iri(f"{ONTOLOGY}#shownAs"),
    Iri(f"{ONTOLOGY}/display"),
}


def _triples(source: str) -> tuple[RdfTriple, ...]:
    return OxigraphRdfSyntax().parse_turtle(source.encode(), maximum_triples=1000).triples


def _parts(source: str) -> tuple[tuple[RdfTriple, ...], ReleaseParts]:
    triples = _triples(source)
    return triples, release_parts(triples, release_header(triples))


def _names(triple: RdfTriple) -> set[object]:
    return {triple.subject, triple.predicate, triple.object}


def test_the_core_names_no_module_term_and_the_module_imports_the_cores_version() -> None:
    source, parts = _parts(SOURCE)
    (display,) = parts.modules
    owl = "http://www.w3.org/2002/07/owl#"
    module = Iri(display.iri)

    assert (display.name, display.version_iri) == ("display", f"{ONTOLOGY}/display/2.1.0")
    assert [t for t in parts.core if _names(t) & DISPLAY_TERMS] == []
    assert RdfTriple(module, Iri(f"{owl}imports"), Iri(f"{ONTOLOGY}/2.1.0")) in display.triples
    for part in (parts.core, display.triples):
        assert sum(1 for t in part if t.object == Iri(f"{owl}Ontology")) == 1
    # The core's statement annotated by a module term goes with the module; a blank node
    # stays with what names it, so the restriction travels whole.
    written = [*parts.core, *display.triples[4:]]
    assert sorted(map(repr, written)) == sorted(map(repr, source))


def test_an_ontology_without_modules_is_all_core() -> None:
    # Without its description as a part of the ontology, the display IRI is no module.
    source, parts = _parts(SOURCE.replace(f"<{ONTOLOGY}/display> dcterms:isPartOf", "#"))

    assert parts.modules == ()
    assert parts.core == source


@pytest.mark.parametrize(
    ("changed", "problem"),
    [
        (
            SOURCE.replace(
                "ex:Monk a owl:Class ;", f"ex:Monk rdfs:isDefinedBy <{ONTOLOGY}/display> ;"
            ),
            "isDefinedBy 2 parts",
        ),
        (
            SOURCE
            + f"<{ONTOLOGY}/other> <http://purl.org/dc/terms/isPartOf> <{ONTOLOGY}> .\n"
            + f"<{ONTOLOGY}#Seal> a <http://www.w3.org/2002/07/owl#Class> ; "
            + f"<http://www.w3.org/2000/01/rdf-schema#isDefinedBy> <{ONTOLOGY}/other> ; "
            + f'<{ONTOLOGY}#shownAs> "seal" .\n',
            "names terms of 2 modules",
        ),
        (
            SOURCE.replace(f"<{ONTOLOGY}/display> dcterms", "<http://example.invalid/x> dcterms"),
            "not one file name under",
        ),
    ],
    ids=["defined twice", "two modules", "module outside"],
)
def test_an_ambiguous_part_is_refused(changed: str, problem: str) -> None:
    with pytest.raises(DmwError, match=problem):
        _parts(changed)
