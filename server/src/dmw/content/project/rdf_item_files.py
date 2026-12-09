"""The file formats `dmw-ontology-module/1` and `dmw-shapes/1`: canonical Turtle (D-9).

    # dmw-shapes/1
    # item_id: 0192f0c1-…
    # name: Fictional label shapes
    # inference: none
    # graph: process
    # recorded_shapes: https://example.org/shapes#StatusIsDerived

    @prefix … .

    <the graph in canonical Turtle>

`graph` is written only for shapes of the process graph (process-governance.md PG-3) and
modules of the DMW process ontology (ADR-0029 V-c), and `recorded_shapes` only for shapes that
name node shapes judging the recorded graph (checks.md DR-3), so files written before them
keep their bytes. The header is the item's own: an upstream file bound to the item fills its
Turtle only, and the pin hashes that file alone. The header is comments, so the file is plain
Turtle for any tool. Identical graphs give identical bytes however they were written, and
writing a stored item again gives the same bytes. Synchronous: parsing and canonicalisation
are CPU work for a worker thread.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.project.item_contents import CheckedGraph, ShapesContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.turtle_writer import turtle_text
from dmw.kernel.checks import InferenceMode
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.project.item_contents import RdfGraphContent
    from dmw.content.rdf.canonical_graphs import CanonicalGraph
    from dmw.content.rdf.ports import RdfSyntax

RDF_ITEM_FORMATS: Final[Mapping[ProjectItemKind, str]] = MappingProxyType(
    {
        ProjectItemKind.ONTOLOGY_MODULE: "dmw-ontology-module/1",
        ProjectItemKind.SHAPES: "dmw-shapes/1",
    }
)
_KIND_OF_FORMAT: Final = {file_format: kind for kind, file_format in RDF_ITEM_FORMATS.items()}
_RECORDED_SHAPES: Final = "recorded_shapes"
_HEADER_LINE: Final = re.compile(
    r"# (?:(?P<key>[a-z_]+): (?P<value>.*)|(?P<format>dmw-[a-z-]+/\d+))"
)


@dataclass(frozen=True, slots=True)
class RdfItemLimits:
    maximum_item_bytes: int
    maximum_item_triples: int


@dataclass(frozen=True, slots=True)
class RdfItemHeader:
    kind: ProjectItemKind
    item_id: ItemId
    name: str
    inference: InferenceMode | None
    """Shapes only: what their checks see."""
    graph: CheckedGraph | None = None
    """The graph shapes check, or a module extends; `None` is the model."""
    recorded_shapes: tuple[str, ...] = ()
    """Shapes only: node shapes that judge the recorded graph (checks.md DR-3)."""


@dataclass(frozen=True, slots=True)
class StoredRdfItem:
    header: RdfItemHeader
    prefixes: Mapping[str, str]
    graph: CanonicalGraph


@dataclass(frozen=True, slots=True)
class SerialisedRdfItem:
    content: bytes
    triple_count: int


@dataclass(frozen=True, slots=True)
class RdfItemCodec:
    """Writes and reads RDF item files through the `RdfSyntax` port, within the limits."""

    syntax: RdfSyntax
    limits: RdfItemLimits

    def serialise(self, item_id: ItemId, content: RdfGraphContent) -> SerialisedRdfItem:
        """The canonical file for an upload; `RDF_SYNTAX_INVALID` or
        `CONTENT_LIMIT_EXCEEDED` if it cannot be stored."""
        turtle = content.turtle.encode()
        if len(turtle) > self.limits.maximum_item_bytes:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"An RDF item may have at most {self.limits.maximum_item_bytes} bytes.",
                details={"setting": "content.maximum_item_bytes"},
            )
        parsed = self.syntax.parse_turtle(turtle, maximum_triples=self.limits.maximum_item_triples)
        graph = canonical_graph(parsed.triples, self.syntax)
        header = RdfItemHeader(
            kind=content.item_kind,
            item_id=item_id,
            name=content.name,
            inference=content.inference if isinstance(content, ShapesContent) else None,
            graph=CheckedGraph.PROCESS if content.graph is CheckedGraph.PROCESS else None,
            recorded_shapes=content.recorded_shapes if isinstance(content, ShapesContent) else (),
        )
        text = turtle_text(graph, header_lines=_header_lines(header), prefixes=parsed.prefixes)
        return SerialisedRdfItem(content=text.encode(), triple_count=len(graph.triples))

    def canonical_turtle(self, turtle: str) -> str:
        """An RDF snippet in canonical Turtle without a header (a few-shot example's
        output, reviews.md R-6), within the item limits."""
        encoded = turtle.encode()
        if len(encoded) > self.limits.maximum_item_bytes:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"An RDF item may have at most {self.limits.maximum_item_bytes} bytes.",
                details={"setting": "content.maximum_item_bytes"},
            )
        parsed = self.syntax.parse_turtle(encoded, maximum_triples=self.limits.maximum_item_triples)
        graph = canonical_graph(parsed.triples, self.syntax)
        return turtle_text(graph, header_lines=(), prefixes=parsed.prefixes)

    def graph_of_turtle(self, turtle: str) -> CanonicalGraph:
        """The canonical graph of stored canonical Turtle; `STORED_CONTENT_INVALID` if it
        does not parse."""
        try:
            parsed = self.syntax.parse_turtle(
                turtle.encode(), maximum_triples=self.limits.maximum_item_triples
            )
        except DmwError as error:
            if error.code is not ErrorCode.RDF_SYNTAX_INVALID:
                raise
            message = "Stored Turtle does not parse."
            raise _stored_invalid(message, cause=error) from error
        return canonical_graph(parsed.triples, self.syntax)

    def parse(self, content: bytes) -> StoredRdfItem:
        """A stored file; `STORED_CONTENT_INVALID` if it is not one."""
        header = read_rdf_item_header(content)
        try:
            parsed = self.syntax.parse_turtle(
                content, maximum_triples=self.limits.maximum_item_triples
            )
        except DmwError as error:
            if error.code is not ErrorCode.RDF_SYNTAX_INVALID:
                raise
            message = "A stored RDF item does not parse."
            raise _stored_invalid(message, cause=error) from error
        return StoredRdfItem(
            header=header,
            prefixes=parsed.prefixes,
            graph=canonical_graph(parsed.triples, self.syntax),
        )


def rdf_item_body(content: bytes) -> bytes:
    """The stored item's Turtle without DMW's item header: what a file outside DMW holds,
    such as a published release. The header's comment lines come first and end at the first
    line that is not one."""
    lines = content.splitlines(keepends=True)
    header = 0
    while header < len(lines) and _HEADER_LINE.fullmatch(
        lines[header].decode(errors="replace").rstrip("\r\n")
    ):
        header += 1
    return b"".join(lines[header:])


def read_rdf_item_header(content: bytes) -> RdfItemHeader:
    """The header alone, without parsing the graph: cheap enough for listings."""
    fields: dict[str, str] = {}
    file_format: str | None = None
    for line in content.decode(errors="replace").splitlines():
        match = _HEADER_LINE.fullmatch(line)
        if match is None:
            break
        if match.group("format") is not None:
            file_format = match.group("format")
        else:
            fields[match.group("key")] = match.group("value")
    kind = _KIND_OF_FORMAT.get(file_format or "")
    expected_keys = {"item_id", "name"} | (
        {"inference"} if kind is ProjectItemKind.SHAPES else set()
    )
    if kind is not None and "graph" in fields:
        expected_keys.add("graph")
    if kind is ProjectItemKind.SHAPES and _RECORDED_SHAPES in fields:
        expected_keys.add(_RECORDED_SHAPES)
    if kind is None or set(fields) != expected_keys:
        message = "A stored RDF item has no valid header."
        raise _stored_invalid(message)
    try:
        item_id = ItemId.parse(fields["item_id"])
        inference = InferenceMode(fields["inference"]) if "inference" in fields else None
        graph = CheckedGraph(fields["graph"]) if "graph" in fields else None
    except (DmwError, ValueError) as error:
        message = "A stored RDF item's header is invalid."
        raise _stored_invalid(message, cause=error) from error
    return RdfItemHeader(
        kind=kind,
        item_id=item_id,
        name=fields["name"],
        inference=inference,
        graph=graph,
        recorded_shapes=tuple(fields.get(_RECORDED_SHAPES, "").split()),
    )


def _header_lines(header: RdfItemHeader) -> list[str]:
    lines = [RDF_ITEM_FORMATS[header.kind], f"item_id: {header.item_id}", f"name: {header.name}"]
    if header.inference is not None:
        lines.append(f"inference: {header.inference.value}")
    if header.graph is not None:
        lines.append(f"graph: {header.graph.value}")
    if header.recorded_shapes:
        lines.append(f"{_RECORDED_SHAPES}: {' '.join(header.recorded_shapes)}")
    return lines


def _stored_invalid(message: str, *, cause: BaseException | None = None) -> DmwError:
    return DmwError(ErrorCode.STORED_CONTENT_INVALID, message, cause=cause)
