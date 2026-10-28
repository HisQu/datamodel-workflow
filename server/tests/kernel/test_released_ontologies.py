"""The released ontologies DMW ships (J-15 a, Sol r1): every reader takes their bytes from the
one release reader, which refuses a file whose SHA-256 differs from its release."""

from __future__ import annotations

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


def test_the_servers_own_readers_read_the_releases() -> None:
    assert released_ontology("dmw-terms").turtle == DMW_TERMS_TURTLE
    assert process_vocabulary().turtle == released_ontology("dmw-process").turtle
