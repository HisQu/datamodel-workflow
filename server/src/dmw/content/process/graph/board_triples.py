"""A work board in the process ontology (J-XD4 A): the board version is a `dmwp:WorkBoard`
(`item_terms.version_class`), with the item schema its cards have and its ordered columns,
each a `dmwp:BoardColumn` with its status key. Pure, as `item_triples.py`, which calls it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.graph.vocabulary import DMWP
from dmw.kernel.rdf import Literal
from dmw.kernel.rdf_vocabularies import SCHEMA, XSD_INTEGER

if TYPE_CHECKING:
    from dmw.content.process.graph.version_triples import VersionTriples
    from dmw.content.process.work_items.boards import WorkBoard
    from dmw.kernel.rdf import Iri


def work_board(triples: VersionTriples, subject: Iri, board: WorkBoard) -> None:
    triples.add(subject, DMWP.term("itemSchema"), Literal(board.item_schema))
    for position, column in enumerate(board.columns, start=1):
        node = subject.child("columns", column.status)
        triples.types(node, DMWP.term("BoardColumn"))
        triples.add(subject, DMWP.term("hasColumn"), node)
        triples.add(node, DMWP.term("statusKey"), Literal(column.status))
        triples.add(node, SCHEMA["name"], Literal(column.name))
        triples.add(node, SCHEMA["position"], Literal(str(position), XSD_INTEGER))
