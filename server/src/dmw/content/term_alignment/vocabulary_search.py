"""Search the bound reference vocabularies and read one concept with its neighbourhood
(mcp-endpoint.md, Reference vocabularies). Pure, no model.

A query matches labels, alternative labels, trigger forms, the IRI's local name and
definitions, in any language: case, accents and spacing are ignored. Matches rank by
field (label first, definition last), then by how the text matches (whole, start, part,
every word), then by label. Results come as compact cards within a character budget, so a
search never puts more into an agent's context than the caller allowed.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.term_alignment.vocabulary_index import local_name
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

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


class MatchedField(StrEnum):
    LABEL = "label"
    ALTERNATIVE_LABEL = "alternative_label"
    TRIGGER_FORM = "trigger_form"
    LOCAL_NAME = "local_name"
    DEFINITION = "definition"


_FIELD_ORDER: Final = tuple(MatchedField)
_WHOLE, _START, _PART, _EVERY_WORD = range(4)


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


def folded(text: str) -> str:
    """Case, accents and runs of whitespace ignored: `Kuriales Amt` matches `kuriales amt`."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(stripped.casefold().split())


def search_vocabularies(
    indexes: Sequence[VocabularyIndex], search: ReferenceSearch
) -> ReferenceSearchPage:
    needle = folded(search.query)
    words = tuple(needle.split())
    ranked: list[tuple[tuple[int, int, str, str], ReferenceMatch]] = []
    for index in indexes:
        if search.vocabularies is not None and index.name not in search.vocabularies:
            continue
        for term in index.terms.values():
            if search.kinds is not None and term.kind not in search.kinds:
                continue
            best = _best_match(term, needle, words)
            if best is None:
                continue
            field, rank, text = best
            key = (_FIELD_ORDER.index(field), rank, folded(term.display_label), term.iri)
            ranked.append((key, ReferenceMatch(index, term, field, text)))
    ranked.sort(key=lambda entry: entry[0])
    window = ranked[search.offset : search.offset + search.limit]
    cards: list[JsonValue] = []
    used = 0
    for _, match in window:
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


def _best_match(
    term: ReferenceTerm, needle: str, words: tuple[str, ...]
) -> tuple[MatchedField, int, str] | None:
    fields: tuple[tuple[MatchedField, Iterable[str]], ...] = (
        (MatchedField.LABEL, (label.tagged() for label in term.labels)),
        (MatchedField.ALTERNATIVE_LABEL, (label.tagged() for label in term.alternative_labels)),
        (MatchedField.TRIGGER_FORM, (form.tagged() for form in term.trigger_forms)),
        (MatchedField.LOCAL_NAME, (local_name(term.iri),)),
        (MatchedField.DEFINITION, (text.text for text in term.definitions)),
    )
    for field, texts in fields:
        best: tuple[int, str] | None = None
        for text in texts:
            rank = _match_rank(_untagged(text, field), needle, words)
            if rank is not None and (best is None or rank < best[0]):
                best = (rank, text)
        if best is not None:
            text = best[1]
            return (
                field,
                best[0],
                _around(text, words) if field is MatchedField.DEFINITION else text,
            )
    return None


def _around(text: str, words: tuple[str, ...]) -> str:
    """The part of a long text around the first query word, so the card shows why it matched."""
    position = text.casefold().find(words[0]) if words else -1
    if position < DEFINITION_EXCERPT_CHARACTERS // 2:
        return text
    start = position - DEFINITION_EXCERPT_CHARACTERS // 3
    return "…" + text[start:]


def _untagged(text: str, field: MatchedField) -> str:
    if field in {MatchedField.LOCAL_NAME, MatchedField.DEFINITION}:
        return folded(text.replace("_", " "))
    head, found, _tail = text.rpartition("@")
    return folded(head if found else text)


def _match_rank(haystack: str, needle: str, words: tuple[str, ...]) -> int | None:
    if haystack == needle:
        return _WHOLE
    if haystack.startswith(needle):
        return _START
    if needle in haystack:
        return _PART
    if len(words) > 1 and all(word in haystack for word in words):
        return _EVERY_WORD
    return None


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
    return card


def _matched(match: ReferenceMatch) -> JsonValue:
    """Which field matched, and its text unless the card's definition excerpt shows it."""
    shown_in_definition = match.field is MatchedField.DEFINITION and not (
        match.matched_text.startswith("…")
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
