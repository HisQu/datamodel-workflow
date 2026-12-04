"""Applying a triple patch to an ontology module or shapes graph (mcp-endpoint.md, Tools).

The patch's Turtle is read with the item's own prefixes declared first, so an agent can
write `ex:Abbey a owl:Class .` without repeating them. Both sides are canonicalised like a
stored item (D-9): a removed blank-node structure, given whole, has the same canonical
triples as the stored one and so matches it. A removed triple the item does not hold
fails the patch: it was written against something else. Synchronous.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.project.item_contents import CheckedGraph, OntologyModuleContent, ShapesContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.ports import ParsedTurtle
from dmw.content.rdf.terms import n_triples_line
from dmw.content.rdf.turtle_writer import turtle_text
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.project.edit_operations import PatchRdfItem
    from dmw.content.project.item_contents import RdfGraphContent
    from dmw.content.project.rdf_item_files import RdfItemCodec

_LISTED_MISSING_TRIPLES: Final = 20


def patched_rdf_content(
    stored_file: bytes, patch: PatchRdfItem, codec: RdfItemCodec
) -> RdfGraphContent:
    """The item's content after the patch, ready to be serialised like any upload."""
    stored = codec.parse(stored_file)
    added = _parsed_patch(patch.add_turtle, stored.prefixes, codec, side="add_turtle")
    removed = _parsed_patch(patch.remove_turtle, stored.prefixes, codec, side="remove_turtle")
    removed_graph = canonical_graph(removed.triples, codec.syntax)
    missing = sorted(
        n_triples_line(triple) for triple in removed_graph.triples - stored.graph.triples
    )
    if missing:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The patch removes {len(missing)} triple(s) the item does not hold.",
            details={
                "field": "remove_turtle",
                "missing_triple_count": len(missing),
                "missing_triples": list(missing[:_LISTED_MISSING_TRIPLES]),
            },
        )
    added_graph = canonical_graph(added.triples, codec.syntax)
    result = CanonicalGraph((stored.graph.triples - removed_graph.triples) | added_graph.triples)
    prefixes = {**stored.prefixes, **added.prefixes}
    turtle = turtle_text(result, header_lines=[], prefixes=prefixes)
    if stored.header.kind is ProjectItemKind.SHAPES and stored.header.inference is not None:
        return ShapesContent(
            kind="shapes",
            name=stored.header.name,
            turtle=turtle,
            inference=stored.header.inference,
            graph=stored.header.graph or CheckedGraph.MODEL,
        )
    return OntologyModuleContent(
        kind="ontology_module",
        name=stored.header.name,
        turtle=turtle,
        graph=stored.header.graph or CheckedGraph.MODEL,
    )


def _parsed_patch(
    turtle: str, item_prefixes: Mapping[str, str], codec: RdfItemCodec, *, side: str
) -> ParsedTurtle:
    declarations = "".join(f"@prefix {name}: <{iri}> .\n" for name, iri in item_prefixes.items())
    content = (declarations + turtle).encode()
    if len(content) > codec.limits.maximum_item_bytes:
        message = f"A patch may have at most {codec.limits.maximum_item_bytes} bytes per side."
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            message,
            details={"setting": "content.maximum_item_bytes", "field": side},
        )
    parsed = codec.syntax.parse_turtle(content, maximum_triples=codec.limits.maximum_item_triples)
    declared_by_patch = {
        name: iri for name, iri in parsed.prefixes.items() if item_prefixes.get(name) != iri
    }
    return ParsedTurtle(triples=parsed.triples, prefixes=declared_by_patch)
