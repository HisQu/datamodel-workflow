"""The ontology slice's first stage: what the entry's evidence names (content D-19). Pure.

A term is an *anchor* when strong evidence names it: a reviewed annotation's label (or a
caller's hint), an annotation quote inside that label's subtree, an exact form in the text
that at most `AMBIGUOUS_OWNERS` terms share, or a term at least half of the similar accepted
examples use. Weaker evidence (a form more terms share, a term fewer similar examples use)
makes a *candidate*: listed, not included. A term marked `owl:deprecated` is never named.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.slice.model import Reason, Signal
from dmw.content.ontology.slice.surfaces import TextUnit

if TYPE_CHECKING:
    from dmw.content.ontology.schema_graph import SchemaGraph
    from dmw.content.ontology.slice.model import ExampleEvidence, SliceRequest
    from dmw.content.ontology.slice.surfaces import SurfaceIndex

AMBIGUOUS_OWNERS: Final = 2
"""An exact form shared by more terms than this anchors none of them."""
SIMILAR_SHARE: Final = 0.5
"""A term used by at least this share of the similar examples is an anchor."""


@dataclass(slots=True)
class Named:
    anchor: bool = False
    reasons: list[Reason] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Evidence:
    named: dict[str, Named]
    uncovered: tuple[str, ...]
    example_uses: tuple[ExampleEvidence, ...]


def gather(request: SliceRequest, graph: SchemaGraph, surfaces: SurfaceIndex) -> Evidence:
    named: dict[str, Named] = {}

    def name(iri: str, reason: Reason, *, anchor: bool) -> None:
        term = graph.terms.get(iri)
        if term is None or term.deprecated:
            return
        entry = named.setdefault(iri, Named())
        entry.anchor = entry.anchor or anchor
        if reason not in entry.reasons:
            entry.reasons.append(reason)

    uncovered: list[str] = []
    for annotation in request.annotations:
        quoted = f'"{annotation.quote}" ({annotation.label})'
        found = annotation.term in graph.terms
        if annotation.term is not None and found:
            name(
                annotation.term,
                Reason(Signal.ANNOTATION, quoted, source=annotation.segment),
                anchor=True,
            )
        quote = TextUnit(text=annotation.quote, segment=annotation.segment, expanded=False)
        label_term = annotation.term
        inside = (
            None
            if label_term is None
            else (lambda iri, top=label_term: iri == top or top in graph.ancestors(iri))
        )
        for match in surfaces.match([quote], inside):
            found = True
            reason = Reason(
                Signal.ANNOTATION_QUOTE, f"{quoted} as {match.surface!r}", source=annotation.segment
            )
            name(match.iri, reason, anchor=match.owners <= AMBIGUOUS_OWNERS)
        if not found:
            uncovered.append(f"annotation {quoted} names no term")
    for match in surfaces.match(request.units):
        unit = request.units[match.unit]
        reading = "expanded text" if unit.expanded else "text"
        detail = f"{reading} {match.matched!r} as {match.form.value} {match.surface!r}"
        reason = Reason(Signal.LEXICAL, detail, match.unit, match.start, match.end, unit.segment)
        name(match.iri, reason, anchor=match.owners <= AMBIGUOUS_OWNERS)
    similar = request.similar_examples
    for iri, count in Counter(iri for e in similar for iri in e.terms).items():
        user = next(e for e in similar if iri in e.terms)
        detail = f"used by {count} of {len(similar)} similar examples"
        reason = Reason(Signal.SIMILAR_EXAMPLE, detail, source=user.reference)
        name(iri, reason, anchor=count / len(similar) >= SIMILAR_SHARE)
    for iri in request.hints:
        name(iri, Reason(Signal.ANNOTATION, "asked for"), anchor=True)
    return Evidence(named=named, uncovered=tuple(uncovered), example_uses=similar)
