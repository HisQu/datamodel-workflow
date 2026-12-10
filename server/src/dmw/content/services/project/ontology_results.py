"""What the ontology reads return (`ontology.OntologyService`): term search hits, the term
listing with its modules, term details, cards, usage and slices. Each result names the model
version it was read at.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.conflicts.item_usage import ItemUsage
    from dmw.content.ontology.model_graph import ModelGraph, OntologyHeader, OntologyTerm
    from dmw.content.ontology.reads import SliceContent
    from dmw.content.ontology.slice.model import SelectedSlice
    from dmw.content.ontology.term_cards import TermRelations
    from dmw.content.ontology.term_details import TermDetails
    from dmw.content.ontology.term_lookup import TermHit
    from dmw.content.project.item_contents import CheckedGraph
    from dmw.content.services.process.project_libraries import LibraryVersion
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


@dataclass(frozen=True, slots=True)
class TermSearchResult:
    content_version: CollectionVersionRef
    hits: tuple[TermHit[OntologyTerm], ...]
    """Best first, each with why it matched (`term_lookup`)."""


@dataclass(frozen=True, slots=True)
class ModuleOrigin:
    """Where a module of a view comes from."""

    graph: CheckedGraph
    library: LibraryVersion | None
    """The pinned library it comes from; `None` for the version's own."""
    core: bool
    """Whether it is the closure's core, the DMW process ontology every process check reads
    (its library is the DMW basis); a mere extension of it is not."""


@dataclass(frozen=True, slots=True)
class ViewedModel:
    """One view of a version's pinned closure, as one graph."""

    model: ModelGraph
    origins: Mapping[VersionRef, ModuleOrigin]


@dataclass(frozen=True, slots=True)
class OntologyModuleSummary:
    reference: VersionRef
    name: str
    origin: ModuleOrigin
    release: str | None
    """The release the module names for itself (`model_graph.module_release`)."""
    missing_imports: tuple[str, ...] = ()
    """Its `owl:imports` targets no module of the view holds (`model_graph.missing_imports`)."""
    header: OntologyHeader | None = None
    """What its one ontology says of itself (`model_graph.ontology_header`)."""
    licence: str | None = None
    """The licence its header declares, by name (`upstream_licences.declared_licence`)."""


@dataclass(frozen=True, slots=True)
class OntologyTermListing:
    content_version: CollectionVersionRef
    modules: tuple[OntologyModuleSummary, ...]
    """The modules read, in listing order."""
    terms: tuple[OntologyTerm, ...]
    namespaces: Mapping[str, str]
    """Prefix → namespace, as the modules read declare them (`ModelGraph.prefixes`), a namespace
    with no term yet too: which addresses are the model's own (Johannes, 4 Nov: "we should not
    assume things that aren't there yet")."""

    @property
    def modules_read(self) -> tuple[VersionRef, ...]:
        return tuple(module.reference for module in self.modules)


@dataclass(frozen=True, slots=True)
class OntologyTermDetails:
    content_version: CollectionVersionRef
    details: TermDetails
    usage: tuple[ItemUsage, ...]
    """The items at the version that use the term, other than the modules declaring it."""


@dataclass(frozen=True, slots=True)
class TermCards:
    """Cards of the requested terms the model version declares (processes.md P-11)."""

    content_version: CollectionVersionRef
    modules_read: tuple[VersionRef, ...]
    cards: tuple[JsonValue, ...]
    unknown_iris: tuple[str, ...]
    """Requested IRIs the version declares no term for."""


@dataclass(frozen=True, slots=True)
class TermUsage:
    """How one term is used: properties, subclasses and the items that name it."""

    content_version: CollectionVersionRef
    relations: TermRelations
    usage: tuple[ItemUsage, ...]


@dataclass(frozen=True, slots=True)
class OntologySlice:
    content_version: CollectionVersionRef
    modules_read: tuple[VersionRef, ...]
    depth: int
    content: SliceContent


@dataclass(frozen=True, slots=True)
class EntrySlice:
    """The ontology slice for one entry (D-19), with the version it was read at."""

    content_version: CollectionVersionRef
    modules_read: tuple[VersionRef, ...]
    selected: SelectedSlice
    text: str
    """The slice as a prompt reads it (`render.slice_text`)."""
