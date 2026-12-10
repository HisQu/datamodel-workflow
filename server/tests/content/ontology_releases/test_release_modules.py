"""Spec: an ontology may keep terms in a module on top of it, in its namespace and its edit
file (package ontology-modules; built provisionally, awaiting acceptance). A release's main artefact
holds every statement under the ontology's header; it also writes the core, under a copy of
that header, without any statement that names a module term, and each module with one ontology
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
    skos:changeNote "2.1.0: a display module."@en ;
    ex:lists ex:Monk .
<{ONTOLOGY}/display> dcterms:isPartOf <{ONTOLOGY}> ; rdfs:label "Display module"@en .
ex:Monk a owl:Class ; rdfs:label "Monk"@en ; rdfs:isDefinedBy <{ONTOLOGY}> ;
    ex:shownAs "monk" .
ex:Abbot a owl:Class ; rdfs:isDefinedBy <{ONTOLOGY}> ; rdfs:subClassOf ex:Monk .
ex:Card a owl:Class ; rdfs:isDefinedBy <{ONTOLOGY}/display> ; rdfs:subClassOf
    [ a owl:Restriction ; owl:onProperty ex:shows ; owl:someValuesFrom ex:Monk ] .
ex:shows a owl:ObjectProperty ; rdfs:isDefinedBy <{ONTOLOGY}> .
ex:lists a owl:AnnotationProperty ; rdfs:isDefinedBy <{ONTOLOGY}> .
ex:shownAs a owl:AnnotationProperty ; rdfs:isDefinedBy <{ONTOLOGY}/display> .
"""
OWL: Final = "http://www.w3.org/2002/07/owl#"
CHANGE_NOTE: Final = Iri("http://www.w3.org/2004/02/skos/core#changeNote")
DISPLAY_TERMS: Final = {
    Iri(f"{ONTOLOGY}#Card"),
    Iri(f"{ONTOLOGY}#shownAs"),
    Iri(f"{ONTOLOGY}/display"),
}


def _triples(source: str) -> tuple[RdfTriple, ...]:
    return OxigraphRdfSyntax().parse_turtle(source.encode(), maximum_triples=100_000).triples


def _parts(source: str) -> tuple[tuple[RdfTriple, ...], ReleaseParts]:
    triples = _triples(source)
    return triples, release_parts(triples, release_header(triples))


def _names(triple: RdfTriple) -> set[object]:
    return {triple.subject, triple.predicate, triple.object}


def _headers(triples: tuple[RdfTriple, ...]) -> list[object]:
    return [t.subject for t in triples if t.object == Iri(f"{OWL}Ontology")]


def _body(triples: tuple[RdfTriple, ...], *headers: str) -> list[str]:
    return sorted(repr(t) for t in triples if t.subject not in {Iri(h) for h in headers})


def test_main_holds_all_the_core_no_module_term_and_the_module_imports_the_core() -> None:
    source, parts = _parts(SOURCE)
    assert parts.core is not None
    core, (display,) = parts.core, parts.modules

    assert parts.main == source
    assert (core.name, core.version_iri) == ("core", f"{ONTOLOGY}/core/2.1.0")
    assert (display.name, display.version_iri) == ("display", f"{ONTOLOGY}/display/2.1.0")
    assert [t for t in core.triples if _names(t) & DISPLAY_TERMS] == []
    imports = RdfTriple(Iri(display.iri), Iri(f"{OWL}imports"), Iri(core.version_iri))
    assert imports in display.triples
    assert _headers(parts.main) == [Iri(ONTOLOGY)]
    assert _headers(core.triples) == [Iri(core.iri)]
    assert _headers(display.triples) == [Iri(display.iri)]
    # The core carries the ontology's own metadata under its own name.
    assert any(t.subject == Iri(core.iri) and t.predicate == CHANGE_NOTE for t in core.triples)
    # What the ontology states in one of its own core terms is content, not header: the core
    # keeps the ontology's IRI on it, as the main artefact does (dmwp:literalType).
    lists = Iri(f"{ONTOLOGY}#lists")
    assert [t.subject for t in core.triples if t.predicate == lists] == [Iri(ONTOLOGY)]
    # Beside the headers, every statement is written once, in the core or in the module. The
    # core's statement annotated by a module term goes with the module; a blank node stays
    # with what names it, so the restriction travels whole.
    written = sorted([*_body(core.triples, core.iri, ONTOLOGY), *_body(display.triples[4:])])
    assert written == _body(source, ONTOLOGY)


def test_an_ontology_without_modules_has_no_parts() -> None:
    # Without its description as a part of the ontology, the display IRI is no module.
    source, parts = _parts(SOURCE.replace(f"<{ONTOLOGY}/display> dcterms:isPartOf", "#"))

    assert (parts.core, parts.modules, parts.written_parts) == (None, (), ())
    assert parts.main == source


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
        (SOURCE.replace(f"{ONTOLOGY}/display", f"{ONTOLOGY}/core"), "name of the ontology's core"),
    ],
    ids=["defined twice", "two modules", "module outside", "module named core"],
)
def test_an_ambiguous_part_is_refused(changed: str, problem: str) -> None:
    with pytest.raises(DmwError, match=problem):
        _parts(changed)


def test_a_reused_term_is_declared_where_it_is_needed() -> None:
    # F34: a reused term's declaration goes to the one module whose statements alone name
    # it; one the core names, or nothing names (the instance data's vocabulary), stays in the
    # core.
    reused = """
<http://example.invalid/other#Shown> a <http://www.w3.org/2002/07/owl#Class> .
<http://example.invalid/other#Named> a <http://www.w3.org/2002/07/owl#Class> .
<http://example.invalid/other#unused> a <http://www.w3.org/2002/07/owl#DatatypeProperty> .
"""
    extended = SOURCE.replace(
        "ex:Abbot a owl:Class ;",
        "ex:Abbot a owl:Class ; rdfs:seeAlso <http://example.invalid/other#Named> ;",
    ).replace(
        "ex:shownAs a owl:AnnotationProperty ;",
        "ex:shownAs a owl:AnnotationProperty ; rdfs:range <http://example.invalid/other#Shown> ;",
    )
    _, parts = _parts(extended + reused)
    assert parts.core is not None
    (display,) = parts.modules

    def declared(triples: tuple[RdfTriple, ...]) -> set[str]:
        return {
            t.subject.value
            for t in triples
            if isinstance(t.subject, Iri)
            and t.subject.value.startswith("http://example.invalid/other#")
        }

    assert declared(display.triples) == {"http://example.invalid/other#Shown"}
    assert declared(parts.core.triples) == {
        "http://example.invalid/other#Named",
        "http://example.invalid/other#unused",
    }
