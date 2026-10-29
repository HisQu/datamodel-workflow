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


def test_a_changed_file_is_read_as_the_pre_release_its_record_names() -> None:
    """W-12: between releases the record names the coming release as a pre-release, and
    records cite the exact bytes."""
    entry = released_ontologies._ReleaseEntry(  # noqa: SLF001 - the record's own entry type
        file="kernel/dmw-terms.ttl",
        name="DMW terms",
        version="1.0.0",
        sha256="0" * 64,
        released_from="A fictional release of other bytes.",
        development="1.1.0-dev",
    )

    read = released_ontologies._read("dmw-terms", entry)  # noqa: SLF001 - the one reader

    assert read.version == "1.1.0-dev"
    assert read.citation == f"dmw-terms 1.1.0-dev+{read.sha256[:12]}"
    assert read.sha256 != entry.sha256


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
