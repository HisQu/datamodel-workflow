"""Spec: S2 review (the orchestrator, 21 Dec): an item version's terms are read from its stored
file with the graph parsed once; a module with a damaged header is damaged stored content, never
read as a graph without terms. Pure; fictional terms only."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.project.item_contents import OntologyModuleContent
from dmw.content.project.rdf_item_files import RdfItemCodec, RdfItemLimits
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.services.project.ontology_item_terms import stored_terms
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

CODEC: Final = RdfItemCodec(
    syntax=OxigraphRdfSyntax(),
    limits=RdfItemLimits(maximum_item_bytes=1_000_000, maximum_item_triples=10_000),
)
TURTLE: Final = (
    "@prefix e: <https://example.invalid/birds#> .\n"
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "e:Wren a owl:Class .\n"
)


def _module(item_id: ItemId) -> tuple[VersionRef, bytes]:
    content = OntologyModuleContent(kind="ontology_module", name="Fictional birds", turtle=TURTLE)
    stored = CODEC.serialise(item_id, content).content
    return VersionRef.parse(f"{item_id}@{'b' * 40}"), stored


def test_a_module_lists_its_terms_and_another_items_file_lists_none() -> None:
    reference, stored = _module(ItemId.generate())
    read = stored_terms(reference, stored, CODEC)
    assert read is not None
    assert [term.iri for term in read.terms] == ["https://example.invalid/birds#Wren"]
    other, _ = _module(ItemId.generate())
    assert stored_terms(other, stored, CODEC) is None


def test_a_module_with_a_damaged_header_is_damaged_stored_content() -> None:
    reference, stored = _module(ItemId.generate())
    damaged = stored.replace(b"# name: ", b"# nome: ", 1)
    with pytest.raises(DmwError) as raised:
        stored_terms(reference, damaged, CODEC)
    assert raised.value.code is ErrorCode.STORED_CONTENT_INVALID
