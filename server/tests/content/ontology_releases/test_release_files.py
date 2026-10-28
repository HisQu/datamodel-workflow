"""Spec: V14 and Johannes's decisions of 28 Oct, evening: an ontology release follows the
OBO Foundry's conventions as ODK builds them (base, full, main = full), is named by the
module's own owl:versionInfo with a change note for that version, and goes where the
project's publication target says, never to a path the target does not name. Fictional
ontology; the DMW process ontology seed's own target is read as shipped."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import pytest

from dmw.content.ontology_releases.release_files import (
    PublicationTarget,
    ReleaseArtefact,
    release_branch,
    release_files,
)
from dmw.content.ontology_releases.release_header import ReleaseHeader, release_header
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.errors import DmwError

SEED_TARGET: Final = (
    Path(__file__).resolve().parents[3]
    / "seed"
    / "dmw-process-ontology"
    / "items"
    / "artifacts"
    / "dmw-process-ontology-publication.json"
)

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
    ("removed", "problem"),
    [
        (b'    owl:versionInfo "2.1.0" ;\n', "owl:versionInfo"),
        (b"    owl:versionIRI <https://example.org/fictional/2.1.0> ;\n", "owl:versionIRI"),
    ],
)
def test_a_module_without_its_version_is_not_released(removed: bytes, problem: str) -> None:
    with pytest.raises(DmwError, match=problem):
        _header(MODULE.replace(removed, b""))


def test_a_release_needs_a_change_note_for_its_version() -> None:
    with pytest.raises(DmwError, match=r"no skos:changeNote for version 2.1.0"):
        _header(MODULE.replace(b"2.1.0: a new class.", b"x").replace(b"2.1.0: eine", b"eine"))


def test_the_seed_target_lays_out_pr_23_with_the_full_artefact_as_main() -> None:
    target = PublicationTarget.model_validate(
        json.loads(SEED_TARGET.read_text(encoding="utf-8"))["content"]
    )
    artefacts = _all_artefacts()
    artefacts[ReleaseArtefact.MAIN] = artefacts[ReleaseArtefact.FULL]

    files = {file.path: file for file in release_files(target, "1.1.0", artefacts)}

    assert target.repository == "HisQu/hisqu.github.io"
    assert target.dry_run
    assert release_branch(target, "1.1.0") == "dmw-release/process-1.1.0"
    assert files["public/dmw/process.ttl"].content == artefacts[ReleaseArtefact.FULL]
    assert files["public/dmw/process/1.1.0.ttl"].content == artefacts[ReleaseArtefact.FULL]
    assert files["public/dmw/process/1.1.0-base.ttl"].artefact is ReleaseArtefact.BASE
    assert files["public/dmw/process/index.html"].content == b"documentation"
    assert all(path.startswith("public/dmw/") for path in files)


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
        release_files(target, "1.0.0", _all_artefacts())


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
