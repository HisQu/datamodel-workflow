"""The released ontologies DMW ships (J-15 a, Sol r1): every reader takes their bytes from the
one release reader, which refuses a file whose SHA-256 differs from its release."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from dmw.content.process.graph.vocabulary import process_vocabulary
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import Literal
from dmw.kernel import released_ontologies
from dmw.kernel.dmw_terms import DMW_TERMS_TURTLE
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.released_ontologies import released_ontologies as all_released
from dmw.kernel.released_ontologies import released_ontology


def test_a_shipped_file_that_is_not_its_release_is_refused() -> None:
    """Whatever the shipped file says, it names no pre-release after a release this late."""
    entry = released_ontologies._ReleaseEntry(  # noqa: SLF001 - the record's own entry type
        file="kernel/dmw-terms.ttl",
        name="DMW terms",
        version="99.0.0",
        sha256="0" * 64,
        released_from="A fictional release of other bytes.",
    )

    with pytest.raises(DmwError) as refused:
        released_ontologies._read("dmw-terms", entry)  # noqa: SLF001 - the one reader

    assert refused.value.code is ErrorCode.STORED_CONTENT_INVALID


_ENTRY = released_ontologies._ReleaseEntry(  # noqa: SLF001 - the record's own entry type
    file="kernel/dmw-terms.ttl",
    name="DMW terms",
    version="1.1.0",
    sha256="0" * 64,
    released_from="A fictional release of other bytes.",
)


def _changed_file(version: str) -> bytes:
    return f'<https://w3id.org/hisqu/dmw/terms> owl:versionInfo "{version}" .\n'.encode()


@pytest.mark.parametrize("version", ["1.2.0-dev", "1.2.0-rc.1", "2.0.0-0.alpha"])
def test_a_changed_file_is_read_as_the_pre_release_it_names(version: str) -> None:
    """W-12: between releases the file names the coming release, and records cite the exact
    bytes."""
    turtle = _changed_file(version)

    read = released_ontologies._identify("dmw-terms", _ENTRY, turtle)  # noqa: SLF001

    assert read.version == version
    assert read.citation == f"dmw-terms {version}+{read.sha256[:12]}"
    assert read.sha256 != _ENTRY.sha256


@pytest.mark.parametrize(
    "version",
    ["1.1.0", "1.1.0-dev", "1.0.9-dev", "2.0.0", "1.2.0-..", "1.2.0-01", "01.2.0-dev"],
)
def test_a_changed_file_that_names_no_later_pre_release_is_refused(version: str) -> None:
    """W-12: the file, not the record, says it is a pre-release; only a SemVer pre-release
    of a later version follows the release."""
    with pytest.raises(DmwError) as refused:
        released_ontologies._identify("dmw-terms", _ENTRY, _changed_file(version))  # noqa: SLF001

    assert refused.value.code is ErrorCode.STORED_CONTENT_INVALID


def test_a_second_version_statement_in_the_full_iri_spelling_is_refused() -> None:
    owl_version_info = "<http://www.w3.org/2002/07/owl#versionInfo>"
    turtle = _changed_file("1.2.0-dev") + (
        f'<https://w3id.org/hisqu/dmw/terms> {owl_version_info} "1.1.0" .\n'.encode()
    )

    with pytest.raises(DmwError) as refused:
        released_ontologies._identify("dmw-terms", _ENTRY, turtle)  # noqa: SLF001

    assert refused.value.code is ErrorCode.STORED_CONTENT_INVALID


def test_each_shipped_file_names_one_version_the_one_read() -> None:
    """The release reader reads a file's version by text, as the kernel parses no Turtle;
    parsed as RDF, every shipped file states exactly that one version, in whatever spelling."""
    version_info = "http://www.w3.org/2002/07/owl#versionInfo"
    for release in all_released():
        triples = OxigraphRdfSyntax().parse_turtle(release.turtle, maximum_triples=10_000).triples
        stated = [
            triple.object.lexical_form
            for triple in triples
            if triple.predicate.value == version_info and isinstance(triple.object, Literal)
        ]
        assert stated == [release.version], release.release


SOURCE = Path(__file__).resolve().parents[2] / "src" / "dmw"
READER = SOURCE / "kernel" / "released_ontologies.py"
FILE_READ = re.compile(r"read_bytes\(|read_text\(|\bopen\(")
SHIPPED_FILE = re.compile(r"dmw-terms\.ttl|dmw-process\.ttl|VOCABULARY_FILE")


def test_no_server_source_reads_a_shipped_ontology_but_the_one_reader() -> None:
    """Sol r2: a reader beside it would take bytes whose digest nobody checked."""
    direct = [
        f"{path.relative_to(SOURCE)}:{number}"
        for path in SOURCE.rglob("*.py")
        if path != READER
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if FILE_READ.search(line) and SHIPPED_FILE.search(line)
    ]

    assert direct == []
    assert released_ontology("dmw-terms").turtle == DMW_TERMS_TURTLE
    assert process_vocabulary().turtle == released_ontology("dmw-process").turtle
