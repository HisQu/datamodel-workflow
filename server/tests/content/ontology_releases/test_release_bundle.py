"""Spec: F36 (built provisionally, awaiting acceptance): a release also writes what a reuser
outside DMW needs, laid out by its own publication target: each process question as a plain
SPARQL file, each example graph as Turtle, a catalogue that maps the release's own import IRIs
to its files, relative to the catalogue, and a README that names every import and says which
one the release does not hold. Fictional ontology."""

from __future__ import annotations

from typing import Final

from dmw.content.ontology_releases.release_bundle import (
    ReleaseExample,
    bundle_index_files,
    example_files,
    query_files,
)
from dmw.content.ontology_releases.release_files import (
    PublicationTarget,
    ReleaseArtefact,
    release_files,
)
from dmw.content.ontology_releases.release_header import release_header
from dmw.content.ontology_releases.release_modules import release_parts
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.checks import BooleanAnswer, CompetencyQuestionCheck, InferenceMode

ONTOLOGY: Final = "http://example.invalid/fictional"
SOURCE: Final = f"""
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix ex: <{ONTOLOGY}#> .
<{ONTOLOGY}> a owl:Ontology ; owl:versionIRI <{ONTOLOGY}/2.1.0> ; owl:versionInfo "2.1.0" ;
    owl:imports <http://www.w3.org/ns/prov-o-20130430> ;
    skos:changeNote "2.1.0: a display module."@en .
<{ONTOLOGY}/display> dcterms:isPartOf <{ONTOLOGY}> .
ex:Monk a owl:Class ; rdfs:isDefinedBy <{ONTOLOGY}> .
ex:Card a owl:Class ; rdfs:isDefinedBy <{ONTOLOGY}/display> ; rdfs:subClassOf ex:Monk .
"""
TARGET: Final = PublicationTarget.model_validate(
    {
        "repository": "fictional/site",
        "base_branch": "main",
        "branch": "release",
        "dry_run": True,
        "files": {
            "main": ["onto.ttl", "onto/{version}.ttl"],
            "module": ["onto/{module}.ttl", "onto/{module}/{version}.ttl"],
            "process_shapes": ["onto/{version}/process-shapes.ttl"],
            "example": ["onto/{version}/examples/{name}.ttl"],
            "catalogue": ["onto/{version}/catalog-v001.xml"],
            "readme": ["onto/{version}/README.md"],
        },
    }
)


def _index(target: PublicationTarget = TARGET) -> dict[str, str]:
    triples = OxigraphRdfSyntax().parse_turtle(SOURCE.encode(), maximum_triples=1000).triples
    header = release_header(triples)
    parts = release_parts(triples, header)
    artefacts = {artefact: artefact.value.encode() for artefact in ReleaseArtefact}
    written = {part.name: {ReleaseArtefact.MODULE: b"part"} for part in parts.written_parts}
    named = {ReleaseArtefact.EXAMPLE: example_files([ReleaseExample("A monk", "ex:a ex:b ex:c .")])}
    files = release_files(target, header.version, artefacts, written, named)
    index = bundle_index_files(target, header.version, header, parts, files)
    return {file.path: file.content.decode() for file in index}


def test_the_catalogue_maps_the_releases_own_iris_to_its_files() -> None:
    catalogue = _index()["onto/2.1.0/catalog-v001.xml"]

    # The core's version IRI is what the display module imports; each maps to the versioned
    # file, relative to the catalogue's folder.
    assert f'<uri name="{ONTOLOGY}/core/2.1.0" uri="../core/2.1.0.ttl"/>' in catalogue
    assert f'<uri name="{ONTOLOGY}/display" uri="../display/2.1.0.ttl"/>' in catalogue
    assert f'<uri name="{ONTOLOGY}/2.1.0" uri="../2.1.0.ttl"/>' in catalogue
    assert "prov-o" not in catalogue


def test_each_part_maps_to_its_own_file_whatever_the_folder_names() -> None:
    # A folder named like a part ("display/") must not make the core's IRIs point at it: the
    # file of each part is the one its own template gives.
    files = {**TARGET.files, ReleaseArtefact.MODULE: ("display/{module}.ttl",)}
    target = TARGET.model_copy(update={"files": files})

    catalogue = _index(target)["onto/2.1.0/catalog-v001.xml"]

    assert f'<uri name="{ONTOLOGY}/core/2.1.0" uri="../../display/core.ttl"/>' in catalogue
    assert f'<uri name="{ONTOLOGY}/display" uri="../../display/display.ttl"/>' in catalogue


def test_two_questions_whose_words_give_one_name_each_keep_a_file() -> None:
    questions = [
        CompetencyQuestionCheck(
            check_id=check_id,
            title=title,
            query=f"ASK {{ ?s ?p {number} }}",
            expected=None,
            inference=InferenceMode.NONE,
        )
        for number, (check_id, title) in enumerate((("q1", "Name?"), ("q2", "Name!")))
    ]

    files = query_files(questions)

    assert set(files) == {"name", "name-2"}
    assert files == query_files(list(reversed(questions))), "the same names every time"


def test_the_readme_names_each_import_and_how_to_validate() -> None:
    readme = _index()["onto/2.1.0/README.md"]

    assert "<http://www.w3.org/ns/prov-o-20130430>: not in this release" in readme
    assert f"<{ONTOLOGY}/core/2.1.0>: this release's `../core/2.1.0.ttl`" in readme
    assert "`examples/a-monk.ttl`" in readme
    assert (
        "pyshacl --shacl process-shapes.ttl --ont-graph ../2.1.0.ttl --inference owlrl "
        "examples/a-monk.ttl"
    ) in readme


def test_a_question_is_a_query_file_that_says_what_it_asks() -> None:
    questions = (
        CompetencyQuestionCheck(
            check_id="q1",
            title="Which roles are unbound?",
            query="SELECT ?role WHERE { ?role a ?kind }",
            expected=None,
            inference=InferenceMode.OWL_2_RL,
        ),
        CompetencyQuestionCheck(
            check_id="q2",
            title="Is every tool named?",
            query="ASK { }",
            expected=BooleanAnswer(value=True),
            inference=InferenceMode.NONE,
        ),
        CompetencyQuestionCheck(
            check_id="q3",
            title="Not yet asked",
            query=None,
            expected=None,
            inference=InferenceMode.NONE,
        ),
    )

    files = {name: content.decode() for name, content in query_files(questions).items()}

    assert set(files) == {"which-roles-are-unbound", "is-every-tool-named"}
    unbound = files["which-roles-are-unbound"]
    assert unbound.startswith("# Which roles are unbound?\n# No expected answer")
    assert unbound.endswith("SELECT ?role WHERE { ?role a ?kind }\n")
    assert "No expected answer" not in files["is-every-tool-named"]
