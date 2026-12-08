"""The one term lookup (mcp-endpoint.md, Tools; FR-MODEL-1). Pure.

Every surface that finds a term by text uses it: the Data model page's term search, the
agents' term search over the pinned closure, and the search of bound reference
vocabularies. A query matches a term's exact IRI or CURIE, its labels (`rdfs:label`,
`skos:prefLabel`), alternative labels, trigger forms (a project's abbreviations), the IRI's
local name and its definitions, in every language; case, accents and spacing are ignored.

Hits rank by how the text matches first (exact IRI, whole, start, part, every word), then
by field (label, alternative label, trigger form, local name), so a whole abbreviation
beats a label that merely contains the query (orchestrator, 3 Dec). A definition matches
only where the query starts a word, and ranks after every name match. Last come terms that
share only some of a longer query's words across their names and definitions, most shared
words first: "SHACL constraints" finds the shapes graph whose definition names SHACL. There
a query word counts only if it has at least `MINIMUM_SHARED_WORD_LENGTH` characters and at
most half the searched terms hold it, so "the", "die" or "et" never make a term a hit, in
any language and with no word list. Within each match quality, a retired term follows a
live one that matches as well. Each hit says which field and text matched, so a reader can
tell why.

Entries come from any source that names a term's forms: the closure (`closure_entries`)
and a bound vocabulary today; a reviewed term mapping can add its own later.
"""

from __future__ import annotations

import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from typing import TYPE_CHECKING, Final, Protocol

from dmw.content.ontology.model_graph import DEFINITION_PREDICATES
from dmw.content.rdf.terms import SKOS_NAMESPACE, Iri, Literal

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm

ALTERNATIVE_LABEL_PREDICATES: Final = (
    Iri(f"{SKOS_NAMESPACE}altLabel"),
    Iri(f"{SKOS_NAMESPACE}hiddenLabel"),
    Iri("http://purl.obolibrary.org/obo/IAO_0000118"),
)
"""`skos:altLabel`, `skos:hiddenLabel` and OBO's alternative term."""
DEFINITION_LEAD_CHARACTERS: Final = 30
"""How much of a long definition a hit keeps before the matched word."""
MINIMUM_SHARED_WORD_LENGTH: Final = 3
"""The shortest query word that counts towards a term sharing some of the query's words;
shorter ones occur inside a great many names."""


class MatchedField(StrEnum):
    IRI = "iri"
    LABEL = "label"
    ALTERNATIVE_LABEL = "alternative_label"
    TRIGGER_FORM = "trigger_form"
    LOCAL_NAME = "local_name"
    DEFINITION = "definition"


class MatchQuality(IntEnum):
    EXACT_IRI = 0
    WHOLE = 1
    START = 2
    PART = 3
    EVERY_WORD = 4
    SOME_WORDS = 5


_FIELD_ORDER: Final = tuple(MatchedField)


class LanguageText(Protocol):
    @property
    def text(self) -> str: ...
    @property
    def language(self) -> str | None: ...


@dataclass(frozen=True, slots=True)
class MatchedText:
    text: str
    """As the source writes it; a long definition only around the query."""
    language: str | None

    def tagged(self) -> str:
        return f"{self.text}@{self.language}" if self.language else self.text


@dataclass(frozen=True, slots=True)
class LexicalEntry[T]:
    """One term's searchable forms, and the term a hit returns."""

    iri: str
    term: T
    display_label: str
    forms: tuple[tuple[MatchedField, MatchedText, str], ...]
    """Each form with its field and its folded text, best field first."""
    deprecated: bool


@dataclass(frozen=True, slots=True)
class TermHit[T]:
    term: T
    field: MatchedField
    quality: MatchQuality
    matched: MatchedText


def lexical_entry[T](  # noqa: PLR0913 - one argument per field of forms
    iri: str,
    term: T,
    *,
    labels: Iterable[LanguageText],
    alternative_labels: Iterable[LanguageText],
    trigger_forms: Iterable[LanguageText],
    definitions: Iterable[LanguageText],
    deprecated: bool = False,
) -> LexicalEntry[T]:
    label_list = tuple(labels)
    fields = (
        (MatchedField.LABEL, label_list),
        (MatchedField.ALTERNATIVE_LABEL, alternative_labels),
        (MatchedField.TRIGGER_FORM, trigger_forms),
        (MatchedField.LOCAL_NAME, (MatchedText(local_name(iri), None),)),
        (MatchedField.DEFINITION, definitions),
    )
    forms = tuple(
        (field, MatchedText(text.text, text.language), folded(text.text))
        for field, texts in fields
        for text in texts
    )
    return LexicalEntry(
        iri=iri,
        term=term,
        display_label=label_list[0].text if label_list else local_name(iri),
        forms=forms,
        deprecated=deprecated,
    )


def closure_entries(
    model: ModelGraph, trigger_properties: Iterable[str]
) -> tuple[LexicalEntry[OntologyTerm], ...]:
    """The closure's terms with their forms; trigger forms are the values of the project's
    trigger properties (its `term_properties` role `trigger`)."""
    alternative = set(ALTERNATIVE_LABEL_PREDICATES)
    triggers = {Iri(iri) for iri in trigger_properties}
    definitions = set(DEFINITION_PREDICATES)
    texts: defaultdict[tuple[str, MatchedField], set[MatchedText]] = defaultdict(set)
    for triple in model.triples:
        if not isinstance(triple.subject, Iri) or not isinstance(triple.object, Literal):
            continue
        if triple.subject.value not in model.terms:
            continue
        text = MatchedText(triple.object.lexical_form, triple.object.language)
        key = triple.subject.value
        if triple.predicate in triggers:  # a trigger property may also be an alternative label
            texts[key, MatchedField.TRIGGER_FORM].add(text)
        elif triple.predicate in alternative:
            texts[key, MatchedField.ALTERNATIVE_LABEL].add(text)
        elif triple.predicate in definitions:
            texts[key, MatchedField.DEFINITION].add(text)

    def sorted_texts(iri: str, field: MatchedField) -> list[MatchedText]:
        found = texts.get((iri, field), set())
        return sorted(found, key=lambda t: (t.language is not None, t.language or "", t.text))

    return tuple(
        lexical_entry(
            iri,
            term,
            labels=term.labels,
            alternative_labels=sorted_texts(iri, MatchedField.ALTERNATIVE_LABEL),
            trigger_forms=sorted_texts(iri, MatchedField.TRIGGER_FORM),
            definitions=sorted_texts(iri, MatchedField.DEFINITION),
            deprecated=term.deprecated,
        )
        for iri, term in model.terms.items()
    )


def ranked_hits[T](
    entries: Iterable[LexicalEntry[T]], query: str, prefixes: Mapping[str, str]
) -> list[TermHit[T]]:
    """Every entry the query matches, best first (see the module text)."""
    exact = {query.strip(), resolve_iri(query, prefixes)}
    needle = folded(query)
    words = tuple(needle.split())
    countable = tuple(w for w in dict.fromkeys(words) if len(w) >= MINIMUM_SHARED_WORD_LENGTH)
    ranked: list[tuple[_RankKey, TermHit[T]]] = []
    partial: list[tuple[LexicalEntry[T], _HeldWords]] = []
    searched = 0
    for entry in entries:
        searched += 1
        hit = (
            TermHit(
                entry.term, MatchedField.IRI, MatchQuality.EXACT_IRI, MatchedText(entry.iri, None)
            )
            if entry.iri in exact
            else _best_form(entry, needle, words)
        )
        if hit is not None:
            ranked.append((_rank_key(entry, hit), hit))
        elif len(words) > 1 and (held := _held_words(entry, countable)):
            partial.append((entry, held))
    holders = Counter(word for _, held in partial for word in {w for _, _, f in held for w in f})
    common = {word for word, count in holders.items() if 2 * count > searched}
    for entry, held in partial:
        some = _some_words(entry, held, common)
        if some is not None:
            hit, shared = some
            ranked.append((_rank_key(entry, hit, shared), hit))
    ranked.sort(key=lambda pair: pair[0])
    return [hit for _, hit in ranked]


type _RankKey = tuple[bool, int, bool, int, int, bool, str, str]


def _rank_key[T](entry: LexicalEntry[T], hit: TermHit[T], shared: int = 0) -> _RankKey:
    """Partial hits last, most shared words first; then match quality, field, retired, label."""
    return (
        hit.quality is MatchQuality.SOME_WORDS,
        -shared,
        hit.field is MatchedField.DEFINITION,
        hit.quality,
        _FIELD_ORDER.index(hit.field),
        entry.deprecated,
        folded(entry.display_label),
        entry.iri,
    )


def resolve_iri(text: str, prefixes: Mapping[str, str]) -> str:
    """A CURIE such as `rgo:Canonry` written out with the closure's prefixes; any other text
    as it is, trimmed; an IRI in Turtle's angle brackets is never read as a CURIE."""
    stripped = text.strip()
    if stripped.startswith("<") and stripped.endswith(">"):
        return stripped[1:-1]
    prefix, found, name = stripped.partition(":")
    if found and not name.startswith("//") and prefix in prefixes:
        return prefixes[prefix] + name
    return stripped


def folded(text: str) -> str:
    """Case, accents, underscores and runs of whitespace ignored: `Kuriales_Amt` matches
    `kuriales amt`."""
    decomposed = unicodedata.normalize("NFKD", text.replace("_", " "))
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(stripped.casefold().split())


def local_name(iri: str) -> str:
    for separator in ("#", "/", ":"):
        head, found, tail = iri.rpartition(separator)
        if found and tail and head:
            return tail
    return iri


def _best_form[T](entry: LexicalEntry[T], needle: str, words: tuple[str, ...]) -> TermHit[T] | None:
    best: tuple[tuple[bool, MatchQuality, int], MatchedField, MatchedText] | None = None
    for field, text, haystack in entry.forms:
        quality = (
            _in_words(haystack, needle, words)
            if field is MatchedField.DEFINITION
            else _quality(haystack, needle, words)
        )
        if quality is None:
            continue
        order = (field is MatchedField.DEFINITION, quality, _FIELD_ORDER.index(field))
        if best is None or order < best[0]:
            best = (order, field, text)
    if best is None:
        return None
    (_, quality, _), field, text = best
    if field is MatchedField.DEFINITION:
        text = MatchedText(_around(text.text, words), text.language)
    return TermHit(entry.term, field, quality, text)


type _HeldWords = tuple[tuple[MatchedField, MatchedText, tuple[str, ...]], ...]
"""Each form of a term that holds some query words, with those words."""


def _held_words[T](entry: LexicalEntry[T], words: tuple[str, ...]) -> _HeldWords:
    """The query words each form holds; in a definition only where a word starts."""
    held = []
    for field, text, haystack in entry.forms:
        holds = _starts_word if field is MatchedField.DEFINITION else str.__contains__
        found = tuple(word for word in words if holds(haystack, word))
        if found:
            held.append((field, text, found))
    return tuple(held)


def _some_words[T](
    entry: LexicalEntry[T], held: _HeldWords, common: set[str]
) -> tuple[TermHit[T], int] | None:
    """A term sharing some of the query's words, not counting those most terms hold, and how
    many it shares across its forms; the hit shows the form that holds the most of them."""
    shared: set[str] = set()
    best: tuple[tuple[int, int], MatchedField, MatchedText, tuple[str, ...]] | None = None
    for field, text, held_words in held:
        found = tuple(word for word in held_words if word not in common)
        if not found:
            continue
        shared.update(found)
        order = (-len(found), _FIELD_ORDER.index(field))
        if best is None or order < best[0]:
            best = (order, field, text, found)
    if best is None:
        return None
    _, field, text, found = best
    if field is MatchedField.DEFINITION:
        text = MatchedText(_around(text.text, found), text.language)
    return TermHit(entry.term, field, MatchQuality.SOME_WORDS, text), len(shared)


def _quality(haystack: str, needle: str, words: tuple[str, ...]) -> MatchQuality | None:
    if haystack == needle:
        return MatchQuality.WHOLE
    if haystack.startswith(needle):
        return MatchQuality.START
    if needle in haystack:
        return MatchQuality.PART
    if len(words) > 1 and all(word in haystack for word in words):
        return MatchQuality.EVERY_WORD
    return None


def _in_words(haystack: str, needle: str, words: tuple[str, ...]) -> MatchQuality | None:
    """A definition matches only where the query starts a word: `mon` finds "monastery",
    not "common"."""
    if haystack.startswith(needle):
        return MatchQuality.WHOLE if haystack == needle else MatchQuality.START
    if _starts_word(haystack, needle):
        return MatchQuality.PART
    if len(words) > 1 and all(_starts_word(haystack, word) for word in words):
        return MatchQuality.EVERY_WORD
    return None


def _starts_word(haystack: str, needle: str) -> bool:
    start = haystack.find(needle)
    while start != -1:
        if start == 0 or not haystack[start - 1].isalnum():
            return True
        start = haystack.find(needle, start + 1)
    return False


def _around(text: str, words: tuple[str, ...]) -> str:
    """A long text from a word shortly before the first query word, so even a short excerpt
    shows why it matched."""
    position = text.casefold().find(words[0]) if words else -1
    if position <= DEFINITION_LEAD_CHARACTERS:
        return text
    start = text.rfind(" ", 0, position - DEFINITION_LEAD_CHARACTERS) + 1
    return text if start == 0 else "…" + text[start:]
