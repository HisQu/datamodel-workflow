"""The ontology slice's second stage: the boundary around the anchors (content D-19). Pure.

- **Structure:** every named parent of every anchor, up to (not including) `owl:Thing`,
  and the classes of its individuals, with their parents: where the modeller places terms.
- **Relations:** every property whose domain or range is one of those classes, and the
  domain and range of every property anchor. A property's end outside the slice is listed by
  name only (a stub).

haiu's schema closure (Martin Kuric, MIT) is this stage's ancestor. It capped the properties
of each class at a few, in alphabetical order, and lost needed ones there (its run 249's
misses); this takes them all, which the evaluation showed costs less than it gains.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.schema_graph import Direction, Relation
from dmw.content.ontology.slice.model import Reason, Signal, Tier
from dmw.content.process.selectors import OntologyTermKind

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.ontology.schema_graph import SchemaGraph

PROPERTY_KINDS: Final = frozenset(
    {OntologyTermKind.OBJECT_PROPERTY, OntologyTermKind.DATATYPE_PROPERTY}
)
_TYPE: Final = frozenset({Relation.INSTANCE_OF})
_REASONS_KEPT: Final = 8


@dataclass(slots=True)
class Member:
    tier: Tier
    reasons: list[Reason] = field(default_factory=list)


@dataclass(slots=True)
class Boundary:
    graph: SchemaGraph
    members: dict[str, Member] = field(default_factory=dict)

    def add(self, iri: str, tier: Tier, reason: Reason) -> None:
        term = self.graph.terms.get(iri)
        if term is None or term.deprecated:
            return  # undeclared (prov:Entity) or retired: never offered
        member = self.members.setdefault(iri, Member(tier))
        if member.tier is Tier.STUB:
            member.tier = tier
        if reason not in member.reasons and len(member.reasons) < _REASONS_KEPT:
            member.reasons.append(reason)

    def structure(self, terms: Iterable[str]) -> None:
        for iri in list(terms):
            name = self.label(iri)
            classes = [
                e.target
                for e in self.graph.edges(iri, relations=_TYPE, direction=Direction.OUTGOING)
            ]
            for cls in classes:
                reason = Reason(Signal.ANCESTOR, f"class of {name}", source=iri)
                self.add(cls, Tier.STRUCTURE, reason)
            for start in (iri, *classes):
                for parent in self.graph.ancestors(start):
                    reason = Reason(Signal.ANCESTOR, f"parent of {name}", source=iri)
                    self.add(parent, Tier.STRUCTURE, reason)

    def relations(self, anchors: Iterable[str]) -> None:
        """Every property with its domain or range among the slice's classes (an anchor, a
        parent, an individual's class), and the ends of every property anchor."""
        inside = {i for i in self.members if self.kind(i) not in PROPERTY_KINDS}
        for prop in sorted(i for i, t in self.graph.terms.items() if t.kind in PROPERTY_KINDS):
            ends = (self.ends(prop, Relation.DOMAIN) | self.ends(prop, Relation.RANGE)) & inside
            if ends:
                self.property(prop, f"a property of {', '.join(sorted(map(self.label, ends)))}")
        for iri in sorted(anchors):
            if self.kind(iri) in PROPERTY_KINDS:
                self.property(iri, None)

    def property(self, prop: str, why: str | None) -> None:
        if why is not None:
            self.add(prop, Tier.RELATION, Reason(Signal.PROPERTY, why))
        name = self.label(prop)
        for relation in (Relation.DOMAIN, Relation.RANGE):
            for end in self.ends(prop, relation):
                if end in self.graph.terms:
                    reason = Reason(Signal.ENDPOINT, f"{relation.value} of {name}", source=prop)
                    self.add(end, Tier.STUB, reason)

    def ends(self, prop: str, relation: Relation) -> set[str]:
        """Its own domains or ranges, or else those of its nearest parent property that has
        any (an inherited domain or range)."""
        only = frozenset({relation})
        for start in (prop, *self.graph.ancestors(prop)):
            found = {
                e.target
                for e in self.graph.edges(start, relations=only, direction=Direction.OUTGOING)
            }
            if found:
                return found
        return set()

    def kind(self, iri: str) -> OntologyTermKind | None:
        term = self.graph.terms.get(iri)
        return term.kind if term is not None else None

    def label(self, iri: str) -> str:
        term = self.graph.terms.get(iri)
        if term is not None and term.labels:
            return term.labels[0].text
        return iri.rsplit("/", 1)[-1].rsplit("#", 1)[-1]
