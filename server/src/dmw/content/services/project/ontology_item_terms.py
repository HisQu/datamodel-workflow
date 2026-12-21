"""One ontology module's or shapes graph's own terms at its exact version (#287's data-model
viewer): the listing the Data model page reads, of that one graph and nothing it imports. An
item page shows an immutable version, which a model version's listing may not hold. Pure.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.ontology.model_graph import (
    ModuleGraph,
    model_graph,
    module_release,
    ontology_header,
)
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.services.project.ontology_results import (
    ModuleOrigin,
    OntologyModuleSummary,
    OntologyTermListing,
)
from dmw.content.term_alignment.upstream_licences import declared_licence

if TYPE_CHECKING:
    from dmw.content.project.rdf_item_files import StoredRdfItem
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


def item_term_listing(
    content_version: CollectionVersionRef, reference: VersionRef, stored: StoredRdfItem
) -> OntologyTermListing:
    """The terms `stored` declares, read as the listing of `content_version`, which its term
    links open on the Data model page."""
    module = ModuleGraph(
        reference=reference,
        name=stored.header.name,
        prefixes=stored.prefixes,
        graph=stored.graph,
    )
    model = model_graph([module])
    summary = OntologyModuleSummary(
        reference=reference,
        name=module.name,
        origin=ModuleOrigin(
            graph=stored.header.graph or CheckedGraph.MODEL, library=None, core=False
        ),
        release=module_release(module),
        header=ontology_header(module),
        licence=declared_licence(module.graph.triples),
    )
    return OntologyTermListing(
        content_version=content_version,
        modules=(summary,),
        terms=tuple(model.terms.values()),
        namespaces=MappingProxyType(model.prefixes),
    )
