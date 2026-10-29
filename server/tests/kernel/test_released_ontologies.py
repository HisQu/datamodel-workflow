"""The released ontologies DMW ships (J-15 a, Sol r1): every reader takes their bytes from the
one release reader, which refuses a file whose SHA-256 differs from its release."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from dmw.content.process.graph.vocabulary import process_vocabulary
from dmw.kernel import released_ontologies
from dmw.kernel.dmw_terms import DMW_TERMS_TURTLE
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.released_ontologies import released_ontology


def test_a_shipped_file_that_is_not_its_release_is_refused() -> None:
    entry = released_ontologies._ReleaseEntry(  # noqa: SLF001 - the record's own entry type
        file="kernel/dmw-terms.ttl",
        name="DMW terms",
        version="1.0.0",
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


def test_a_changed_file_is_read_as_the_pre_release_it_names() -> None:
    """W-12: between releases the file names the coming release, and records cite the exact
    bytes."""
    turtle = _changed_file("1.2.0-dev")

    read = released_ontologies._identify("dmw-terms", _ENTRY, turtle)  # noqa: SLF001

    assert read.version == "1.2.0-dev"
    assert read.citation == f"dmw-terms 1.2.0-dev+{read.sha256[:12]}"
    assert read.sha256 != _ENTRY.sha256


@pytest.mark.parametrize("version", ["1.1.0", "1.1.0-dev", "1.0.9-dev", "2.0.0"])
def test_a_changed_file_that_names_no_later_pre_release_is_refused(version: str) -> None:
    """S2 of W-12's round 3: the file, not the record, says it is a pre-release, and only a
    pre-release of a later version follows the release."""
    with pytest.raises(DmwError) as refused:
        released_ontologies._identify("dmw-terms", _ENTRY, _changed_file(version))  # noqa: SLF001

    assert refused.value.code is ErrorCode.STORED_CONTENT_INVALID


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
