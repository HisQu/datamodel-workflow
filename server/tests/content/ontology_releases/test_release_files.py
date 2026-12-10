"""Spec: V14 and Johannes's decisions of 28 Oct, evening: an ontology release follows the
OBO Foundry's conventions as ODK builds them (base, full, main), is named by the module's own
owl:versionInfo with a change note for that version, and goes where the project's publication
target says, never to a path the target does not name; each module on top of the core goes to
the target's module paths, and a release with modules never leaves them out unseen
(package ontology-modules, built provisionally, awaiting acceptance). Fictional
ontology; the DMW process ontology seed's own target is read as shipped."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.ontology_releases.release_files import (
    PublicationTarget,
    ReleaseArtefact,
    release_files,
)
from dmw.content.ontology_releases.release_header import ReleaseHeader, release_header
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.errors import DmwError

MODULE: Final = b"""
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
<https://example.org/fictional> a owl:Ontology ;
    owl:versionIRI <https://example.org/fictional/2.1.0> ;
    owl:versionInfo "2.1.0" ;
    dcterms:title "Fictional ontology"@en , "Erfundene Ontologie"@de ;
    skos:changeNote "2.1.0: a new class."@en , "2.1.0: eine neue Klasse."@de ,
        "2.0.0: the first release."@en .
"""


def _header(turtle: bytes) -> ReleaseHeader:
    return release_header(OxigraphRdfSyntax().parse_turtle(turtle, maximum_triples=1000).triples)


def _all_artefacts() -> dict[ReleaseArtefact, bytes]:
    return {artefact: artefact.value.encode() for artefact in ReleaseArtefact}


def test_the_module_names_its_release_and_the_notes_of_that_version() -> None:
    header = _header(MODULE)

    assert header.version == "2.1.0"
    assert header.version_iri == "https://example.org/fictional/2.1.0"
    assert header.title == "Fictional ontology"
    assert header.change_notes == (
        ("de", "2.1.0: eine neue Klasse."),
        ("en", "2.1.0: a new class."),
    )


@pytest.mark.parametrize(
    ("replaced", "problem"),
    [
        (((b'    owl:versionInfo "2.1.0" ;\n', b""),), "owl:versionInfo"),
        (
            ((b"    owl:versionIRI <https://example.org/fictional/2.1.0> ;\n", b""),),
            "owl:versionIRI",
        ),
        (
            ((b"2.1.0: a new class.", b"x"), (b"2.1.0: eine", b"eine")),
            r"no skos:changeNote for version 2.1.0",
        ),
    ],
    ids=["versionInfo", "versionIRI", "changeNote"],
)
def test_a_module_without_its_version_is_not_released(
    replaced: tuple[tuple[bytes, bytes], ...], problem: str
) -> None:
    module = MODULE
    for old, new in replaced:
        module = module.replace(old, new)
    with pytest.raises(DmwError, match=problem):
        _header(module)


def test_a_target_that_names_one_path_twice_is_refused() -> None:
    target = PublicationTarget(
        repository="fictional/site",
        base_branch="main",
        branch="release-{version}",
        dry_run=True,
        files={
            ReleaseArtefact.BASE: ("out/{version}.ttl",),
            ReleaseArtefact.FULL: ("out/{version}.ttl",),
        },
    )

    with pytest.raises(ValueError, match="not one distinct file name"):
        release_files(target, "1.0.0", _all_artefacts(), {})


def test_an_index_file_may_not_take_another_files_path() -> None:
    # The catalogue and the README are written later, from the other files; their paths are
    # still claimed with the others, so the bundle never holds two files at one path.
    target = _target({"main": ["out/{version}.ttl"], "readme": ["out/{version}.ttl"]})

    with pytest.raises(ValueError, match="not one distinct file name"):
        release_files(target, "1.0.0", _all_artefacts(), {})


def _target(files: dict[str, list[str]]) -> PublicationTarget:
    return PublicationTarget.model_validate(
        {
            "repository": "fictional/site",
            "base_branch": "main",
            "branch": "release",
            "dry_run": True,
            "files": files,
        }
    )


def test_each_module_goes_to_the_module_paths_by_its_name() -> None:
    target = _target(
        {"main": ["onto.ttl"], "module": ["onto/{module}.ttl", "onto/{module}/{version}.ttl"]}
    )
    modules = {name: {ReleaseArtefact.MODULE: name.encode()} for name in ("display", "platform")}

    files = release_files(target, "2.1.0", _all_artefacts(), modules)

    assert {file.path: file.content for file in files} == {
        "onto.ttl": b"main",
        "onto/display.ttl": b"display",
        "onto/display/2.1.0.ttl": b"display",
        "onto/platform.ttl": b"platform",
        "onto/platform/2.1.0.ttl": b"platform",
    }


def test_module_paths_write_nothing_for_an_ontology_without_modules() -> None:
    # One target may serve several ontologies; DMW's library release found it (9 Dec gate).
    target = _target({"main": ["onto.ttl"], "module": ["onto/{module}.ttl"]})

    files = release_files(target, "2.1.0", _all_artefacts(), {})

    assert [file.path for file in files] == ["onto.ttl"]


def test_a_release_with_modules_needs_module_paths() -> None:
    parts = {name: {ReleaseArtefact.MODULE: name.encode()} for name in ("core", "platform")}

    with pytest.raises(ValueError, match=r"parts \(core, platform\); the target names no module"):
        release_files(_target({"main": ["onto.ttl"]}), "2.1.0", _all_artefacts(), parts)


def test_a_target_never_writes_outside_its_paths() -> None:
    with pytest.raises(ValueError, match="files"):
        PublicationTarget.model_validate(
            {
                "repository": "fictional/site",
                "base_branch": "main",
                "branch": "release",
                "dry_run": True,
                "files": {"base": ["../escape.ttl"]},
            }
        )


def test_each_query_and_example_goes_to_its_paths_by_its_name() -> None:
    # F36: a reuser's files, laid out by the same target as the ontology.
    target = _target(
        {
            "main": ["onto.ttl"],
            "query": ["onto/{version}/queries/{name}.rq"],
            "example": ["onto/{version}/examples/{name}.ttl"],
            "catalogue": ["onto/{version}/catalog-v001.xml"],
        }
    )
    named = {
        ReleaseArtefact.QUERY: {"unbound-roles": b"SELECT", "tool-users": b"ASK"},
        ReleaseArtefact.EXAMPLE: {"a-workflow": b"ex:a ex:b ex:c ."},
    }

    files = release_files(target, "2.1.0", _all_artefacts(), {}, named)

    assert {file.path: file.content for file in files} == {
        "onto.ttl": b"main",
        "onto/2.1.0/queries/tool-users.rq": b"ASK",
        "onto/2.1.0/queries/unbound-roles.rq": b"SELECT",
        "onto/2.1.0/examples/a-workflow.ttl": b"ex:a ex:b ex:c .",
    }
