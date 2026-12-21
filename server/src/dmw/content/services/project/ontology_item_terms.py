"""One ontology module's or shapes graph's own terms at its exact version (#287's data-model
viewer): that one graph and nothing it imports, read without a project, as an item version is
read on its own. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.ontology.model_graph import ModuleGraph, model_graph
from dmw.content.project.item_contents import OntologyModuleContent, ShapesContent
from dmw.content.project.item_files import read_item_file

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.ontology.model_graph import OntologyTerm
    from dmw.content.project.rdf_item_files import RdfItemCodec, StoredRdfItem
    from dmw.kernel.refs import VersionRef


@dataclass(frozen=True, slots=True)
class ItemTerms:
    reference: VersionRef
    terms: tuple[OntologyTerm, ...]
    namespaces: Mapping[str, str]
    """Prefix → namespace, as the graph declares them."""


def stored_terms(
    reference: VersionRef, content: bytes | None, rdf: RdfItemCodec
) -> ItemTerms | None:
    """The terms `content`, the stored file `reference` names, declares, its graph parsed once;
    `None` where it is no ontology module or shapes graph of that item. A file that is no item
    file at all, such as an RDF item with a broken header, is damaged stored content: its
    `STORED_CONTENT_INVALID` is raised, never read as a graph without terms."""
    if content is None:
        return None
    stored = read_item_file(content)
    graph = isinstance(stored.content, OntologyModuleContent | ShapesContent)
    if stored.item_id != reference.item_id or not graph:
        return None
    return graph_terms(reference, rdf.parse(content))


def graph_terms(reference: VersionRef, stored: StoredRdfItem) -> ItemTerms:
    """The terms `stored` declares, read as the Data model page reads a module."""
    module = ModuleGraph(
        reference=reference, name=stored.header.name, prefixes=stored.prefixes, graph=stored.graph
    )
    model = model_graph([module])
    return ItemTerms(reference, tuple(model.terms.values()), MappingProxyType(model.prefixes))
