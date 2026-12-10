"""What an `ontology_terms` selector reads at a model version: the modules it names, the
terms they hold, and the term properties artifact it names (processes.md P-6). The one
owner of those reads: the selector's value rendering takes its terms from here, and a
maintained item's build digest its references (ADR-0044), so the two never differ.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from dmw.content.process.selectors import OntologyTermsSelector
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.project.ontology import OntologyService
    from dmw.content.services.project.ontology_results import OntologyTermListing
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


@dataclass(frozen=True, slots=True)
class TermCardReads:
    modules: tuple[ItemId, ...]
    """The modules the selector names; empty for all of them."""
    listing: OntologyTermListing
    properties: VersionRef | None
    """The term properties artifact the selector names (`annotation_properties_from`)."""

    @property
    def references(self) -> tuple[VersionRef, ...]:
        """Every item version read: the modules the listing holds, then the properties."""
        modules = tuple(module.reference for module in self.listing.modules)
        return modules if self.properties is None else (*modules, self.properties)


async def term_card_reads(
    process_items: ProcessItemService,
    ontology: OntologyService,
    version: CollectionVersionRef,
    selector: OntologyTermsSelector,
) -> TermCardReads:
    modules = tuple(
        [
            (
                await process_items.resolve_item(version, module, ProjectItemKind.ONTOLOGY_MODULE)
            ).item_id
            for module in selector.modules
        ]
    )
    listing = await ontology.terms(
        version, term_kinds=frozenset(selector.term_kinds), modules=modules or None
    )
    properties = (
        None
        if selector.annotation_properties_from is None
        else await process_items.resolve_item(
            version, selector.annotation_properties_from, ProjectItemKind.ARTIFACT
        )
    )
    return TermCardReads(modules=modules, listing=listing, properties=properties)
