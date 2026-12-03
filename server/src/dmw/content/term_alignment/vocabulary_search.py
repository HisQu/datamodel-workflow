"""Search the bound reference vocabularies and read one concept with its neighbourhood
(mcp-endpoint.md, Reference vocabularies). Pure, no model.

Matching and ranking are the one term lookup's (`ontology.term_lookup`), as for the
closure's terms. Results come as compact cards within a character budget, so a search never
puts more into an agent's context than the caller allowed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.term_lookup import MatchedField, lexical_entry, ranked_hits
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.term_alignment.vocabulary_index import (
        ReferenceTerm,
        ReferenceTermKind,
        ReferenceText,
        VocabularyIndex,
    )

DEFINITION_EXCERPT_CHARACTERS: Final = 240
CARD_LIST_LIMIT: Final = 5
"""Alternative labels and trigger forms a card shows; the concept read shows all."""
NEIGHBOUR_LIMIT: Final = 50
FULL_TEXT_CHARACTERS: Final = 4000


@dataclass(frozen=True, slots=True)
class ReferenceSearch:
    query: str
    vocabularies: frozenset[str] | None
    """Vocabulary names; `None` searches every bound vocabulary."""
    kinds: frozenset[ReferenceTermKind] | None
    offset: int
    limit: int
    maximum_characters: int
    """The cards' JSON stays within this; the first card is always returned."""


@dataclass(frozen=True, slots=True)
class ReferenceMatch:
    vocabulary: VocabularyIndex
    term: ReferenceTerm
    field: MatchedField
    matched_text: str


@dataclass(frozen=True, slots=True)
class ReferenceSearchPage:
    total_matches: int
    cards: tuple[JsonValue, ...]
    next_offset: int | None
    """Where the next page starts; `None` when this page reaches the last match."""
    cut_by_budget: bool
    """Fewer cards than the limit, because the next would exceed the budget."""


def search_vocabularies(
    indexes: Sequence[VocabularyIndex], search: ReferenceSearch
) -> ReferenceSearchPage:
    searched = [i for i in indexes if search.vocabularies is None or i.name in search.vocabularies]
    entries = (
        lexical_entry(
            term.iri,
            (index, term),
            labels=term.labels,
            alternative_labels=term.alternative_labels,
            trigger_forms=term.trigger_forms,
            definitions=term.definitions,
            deprecated=term.deprecated,
        )
        for index in searched
        for term in index.terms.values()
        if search.kinds is None or term.kind in search.kinds
    )
    # A prefix two vocabularies declare keeps the first vocabulary's namespace.
    prefixes = {name: iri for index in reversed(searched) for name, iri in index.prefixes.items()}
    ranked = [
        ReferenceMatch(hit.term[0], hit.term[1], hit.field, hit.matched.tagged())
        for hit in ranked_hits(entries, search.query, prefixes)
    ]
    window = ranked[search.offset : search.offset + search.limit]
    cards: list[JsonValue] = []
    used = 0
    for match in window:
        card = reference_card(match)
        size = len(compact_json_text(card))
        if cards and used + size > search.maximum_characters:
            break
        cards.append(card)
        used += size
    end = search.offset + len(cards)
    return ReferenceSearchPage(
        total_matches=len(ranked),
        cards=tuple(cards),
        next_offset=end if end < len(ranked) else None,
        cut_by_budget=len(cards) < len(window),
    )


def reference_card(match: ReferenceMatch) -> JsonValue:
    """The compact card of a search hit: enough to judge it, never its full texts."""
    term = match.term
    vocabulary = match.vocabulary
    card: dict[str, JsonValue] = {
        "iri": term.iri,
        "vocabulary": vocabulary.name,
        "kind": term.kind.value,
        "labels": [label.tagged() for label in term.labels],
        "definition": _excerpt(term.definitions[0].tagged()) if term.definitions else None,
        "parents": [neighbour(vocabulary, iri) for iri in term.parents],
        "matched": _matched(match),
    }
    for key, texts in (
        ("alternative_labels", term.alternative_labels),
        ("trigger_forms", term.trigger_forms),
    ):
        if texts:
            card[key] = _all(texts[:CARD_LIST_LIMIT])
        if len(texts) > CARD_LIST_LIMIT:
            card[f"{key}_total"] = len(texts)
    if term.schemes:
        card["schemes"] = list(term.schemes)
    if term.deprecated:
        card["deprecated"] = True
    if term.replaced_by:
        card["replaced_by"] = list(term.replaced_by)
    return card


def _matched(match: ReferenceMatch) -> JsonValue:
    """Which field matched, and its text unless the card's definition excerpt shows it."""
    definitions = match.term.definitions
    shown_in_definition = (
        match.field is MatchedField.DEFINITION
        and bool(definitions)
        and match.matched_text == definitions[0].tagged()
    )
    if shown_in_definition:
        return {"field": match.field.value}
    return {"field": match.field.value, "text": _excerpt(match.matched_text)}


def neighbour(vocabulary: VocabularyIndex, iri: str) -> JsonValue:
    """A related term as `{iri, label}`; the label is `None` for an IRI the vocabulary does
    not declare (an upper ontology's class, say)."""
    term = vocabulary.terms.get(iri)
    return {"iri": iri, "label": term.display_label if term is not None else None}


def concept_read(vocabulary: VocabularyIndex, term: ReferenceTerm) -> JsonValue:
    """One concept in full, with its neighbourhood: parents, children, siblings, related
    terms and, for a class, the properties that take it as domain or range."""
    siblings = sorted(
        {
            sibling
            for parent in term.parents
            for sibling in vocabulary.children.get(parent, ())
            if sibling != term.iri
        }
    )
    children = vocabulary.children.get(term.iri, ())
    using = [
        other.iri
        for other in vocabulary.terms.values()
        if term.iri in other.domain or term.iri in other.range
    ]
    return {
        "iri": term.iri,
        "vocabulary": vocabulary.name,
        "vocabulary_version": vocabulary.reference,
        "kind": term.kind.value,
        "labels": _all(term.labels),
        "alternative_labels": _all(term.alternative_labels),
        "trigger_forms": _all(term.trigger_forms),
        "definitions": [_excerpt(text.tagged(), FULL_TEXT_CHARACTERS) for text in term.definitions],
        "examples": [_excerpt(text.tagged(), FULL_TEXT_CHARACTERS) for text in term.examples],
        "notes": [
            {"property": note.property, "text": _excerpt(note.text.tagged(), FULL_TEXT_CHARACTERS)}
            for note in term.notes
        ],
        "schemes": list(term.schemes),
        "mappings": [
            {"relation": mapping.relation, "target": mapping.target} for mapping in term.mappings
        ],
        "domain": [neighbour(vocabulary, iri) for iri in term.domain],
        "range": [neighbour(vocabulary, iri) for iri in term.range],
        "parents": [neighbour(vocabulary, iri) for iri in term.parents],
        "children": _neighbours(vocabulary, children),
        "siblings": _neighbours(vocabulary, siblings),
        "related": _neighbours(vocabulary, term.related),
        "properties_using": _neighbours(vocabulary, using),
    }


def _neighbours(vocabulary: VocabularyIndex, iris: Sequence[str]) -> JsonValue:
    """At most `NEIGHBOUR_LIMIT` neighbours, with the total so a cut list says so."""
    return {
        "total": len(iris),
        "terms": [neighbour(vocabulary, iri) for iri in iris[:NEIGHBOUR_LIMIT]],
    }


def _all(texts: Sequence[ReferenceText]) -> list[JsonValue]:
    return [text.tagged() for text in texts]


def _excerpt(text: str, limit: int = DEFINITION_EXCERPT_CHARACTERS) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"
