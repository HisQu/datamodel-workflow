"""How the ontology slice reads in a prompt: compact term cards grouped by tier, each with
why it is there (content D-19). Pure.

IRIs are written as prefixed names where the model declares a prefix. Definitions are cut at
`DEFINITION_CHARACTERS`; `read_term_cards` gives them whole. The heading states the size in
estimated tokens (four characters a token), so a step sees what the slice costs.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.schema_graph import Direction, Relation
from dmw.content.ontology.slice.model import Tier

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.ontology.model_graph import OntologyTerm
    from dmw.content.ontology.schema_graph import SchemaGraph
    from dmw.content.ontology.slice.model import Reason, SelectedSlice

CHARACTERS_PER_TOKEN: Final = 4
DEFINITION_CHARACTERS: Final = 240
REASONS_SHOWN: Final = 3
TIER_TITLES: Final = {
    Tier.ANCHOR: "Anchors: what the entry names",
    Tier.STRUCTURE: "Structure: their parents and classes",
    Tier.RELATION: "Relations: properties between and around them",
    Tier.STUB: "Named only: ends of the properties above",
}


def estimated_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARACTERS_PER_TOKEN)


class Names:
    """Prefixed names for IRIs, longest namespace first."""

    __slots__ = ("_prefixes",)

    def __init__(self, prefixes: Mapping[str, str]) -> None:
        self._prefixes = sorted(
            ((namespace, name) for name, namespace in prefixes.items() if namespace),
            key=lambda pair: -len(pair[0]),
        )

    def __call__(self, iri: str) -> str:
        for namespace, name in self._prefixes:
            local = iri[len(namespace) :]
            if (
                iri.startswith(namespace)
                and local
                and all(c.isalnum() or c in "_-." for c in local)
            ):
                return f"{name}:{local}"
        return f"<{iri}>"


def card(
    term: OntologyTerm,
    tier: Tier,
    reasons: tuple[Reason, ...],
    names: Names,
    graph: SchemaGraph,
) -> str:
    """One term's card; domain and range come from the schema graph, so the members of a
    union domain or range show too."""
    label = term.labels[0].text if term.labels else names(term.iri)
    head = f"- {label} · {term.kind.value} · {names(term.iri)}"
    if tier is Tier.STUB:
        return head
    lines = [head]
    if reasons:
        lines.append("  why: " + "; ".join(r.detail for r in reasons[:REASONS_SHOWN]))
    other_labels = sorted({lab.text for lab in term.labels[1:] if lab.text != label})
    if other_labels:
        lines.append("  also: " + ", ".join(other_labels[:4]))
    if term.definition:
        text = " ".join(term.definition.split())
        if len(text) > DEFINITION_CHARACTERS:
            text = text[:DEFINITION_CHARACTERS].rstrip() + "…"
        lines.append(f"  def: {text}")
    facts = [
        f"{name} {', '.join(names(i) for i in iris if not _retired(graph, i))}"
        for name, iris in (
            ("parents", term.parents),
            ("domain", _ends(graph, term.iri, Relation.DOMAIN)),
            ("range", _ends(graph, term.iri, Relation.RANGE)),
        )
        if any(not _retired(graph, i) for i in iris)
    ]
    if facts:
        lines.append("  " + "; ".join(facts))
    return "\n".join(lines)


def _retired(graph: SchemaGraph, iri: str) -> bool:
    term = graph.terms.get(iri)
    return term is not None and term.deprecated


def _ends(graph: SchemaGraph, iri: str, relation: Relation) -> tuple[str, ...]:
    edges = graph.edges(iri, relations=frozenset({relation}), direction=Direction.OUTGOING)
    return tuple(sorted({edge.target for edge in edges}))


def slice_text(
    selected: SelectedSlice, names: Names, graph: SchemaGraph, *, version: str | None
) -> str:
    """The prompt text: a heading with the size and version, then the tiers in order."""
    body: list[str] = []
    for tier, title in TIER_TITLES.items():
        members = [entry for entry in selected.terms if entry.tier is tier]
        if members:
            body.extend(["", f"## {title}", ""])
            body.extend(card(e.term, e.tier, e.reasons, names, graph) for e in members)
    if selected.candidates:
        body.extend(["", "## Candidates: named by weaker evidence, not included", ""])
        body.extend(
            f"- {names(c.iri)}: {'; '.join(r.detail for r in c.reasons[:REASONS_SHOWN])}"
            for c in selected.candidates
        )
    if selected.uncovered:
        body.extend(["", "## Not covered", ""])
        body.extend(f"- {item}" for item in selected.uncovered)
    text = "\n".join(body) + "\n"
    heading = (
        f"Ontology slice: {len(selected.terms)} terms, about {estimated_tokens(text)} tokens"
        f"{f', model version {version}' if version else ''} ({selected.status.value})."
    )
    return heading + "\n" + text
