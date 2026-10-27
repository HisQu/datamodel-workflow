"""Select the ontology slice for one entry (content D-19). Pure.

Evidence names anchors; the boundary adds their parents and the properties between and
around them. One pass, no model call, no tuned weights, over an index built once per model
version.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.ontology.schema_graph import schema_graph
from dmw.content.ontology.slice.boundary import Boundary
from dmw.content.ontology.slice.evidence import gather
from dmw.content.ontology.slice.model import (
    Candidate,
    SelectedSlice,
    SliceStatus,
    SliceTerm,
    Tier,
)
from dmw.content.ontology.slice.render import Names
from dmw.content.ontology.slice.surfaces import surface_index

if TYPE_CHECKING:
    from dmw.content.ontology.model_graph import ModelGraph
    from dmw.content.ontology.schema_graph import SchemaGraph
    from dmw.content.ontology.slice.model import SliceRequest
    from dmw.content.ontology.slice.surfaces import SurfaceIndex, SurfaceProperties

_TIER_ORDER = tuple(Tier)


@dataclass(frozen=True, slots=True)
class SliceIndex:
    """Everything the slice reads that depends only on the model version."""

    graph: SchemaGraph
    surfaces: SurfaceIndex
    names: Names


def slice_index(
    model: ModelGraph, properties: SurfaceProperties, graph: SchemaGraph | None = None
) -> SliceIndex:
    return SliceIndex(
        graph=graph if graph is not None else schema_graph(model),
        surfaces=surface_index(model, properties),
        names=Names(model.prefixes),
    )


def select_ontology_slice(index: SliceIndex, request: SliceRequest) -> SelectedSlice:
    evidence = gather(request, index.graph, index.surfaces)
    anchors = sorted(iri for iri, named in evidence.named.items() if named.anchor)
    boundary = Boundary(index.graph)
    for iri in anchors:
        for reason in evidence.named[iri].reasons:
            boundary.add(iri, Tier.ANCHOR, reason)
    boundary.structure(anchors)
    boundary.relations(anchors)
    boundary.structure(iri for iri, m in boundary.members.items() if m.tier is Tier.RELATION)
    terms = sorted(
        (
            SliceTerm(term=index.graph.terms[iri], tier=m.tier, reasons=tuple(m.reasons))
            for iri, m in boundary.members.items()
        ),
        key=lambda t: (_TIER_ORDER.index(t.tier), t.term.iri),
    )
    included = set(boundary.members)
    return SelectedSlice(
        terms=tuple(terms),
        edges=tuple(
            edge
            for iri in sorted(included)
            for edge in index.graph.outgoing.get(iri, ())
            if edge.target in included
        ),
        candidates=tuple(
            Candidate(iri=iri, reasons=tuple(named.reasons))
            for iri, named in sorted(evidence.named.items())
            if iri not in included
        ),
        uncovered=evidence.uncovered,
        status=SliceStatus.COMPLETE if anchors else SliceStatus.NO_EVIDENCE,
        example_uses=evidence.example_uses,
    )
