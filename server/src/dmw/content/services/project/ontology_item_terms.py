"""One ontology module's or shapes graph's own terms at its exact version (#287's data-model
viewer): that one graph and nothing it imports, read without a project, as an item version is
read on its own. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.ontology.model_graph import ModuleGraph, model_graph

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.ontology.model_graph import OntologyTerm
    from dmw.content.project.rdf_item_files import StoredRdfItem
    from dmw.kernel.refs import VersionRef


@dataclass(frozen=True, slots=True)
class ItemTerms:
    reference: VersionRef
    terms: tuple[OntologyTerm, ...]
    namespaces: Mapping[str, str]
    """Prefix → namespace, as the graph declares them."""


def graph_terms(reference: VersionRef, stored: StoredRdfItem) -> ItemTerms:
    """The terms `stored` declares, read as the Data model page reads a module."""
    module = ModuleGraph(
        reference=reference, name=stored.header.name, prefixes=stored.prefixes, graph=stored.graph
    )
    model = model_graph([module])
    return ItemTerms(reference, tuple(model.terms.values()), MappingProxyType(model.prefixes))
