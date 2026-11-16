"""DMW's typed view of a search query, read from the search language (content.md D-16).

The language is `query_language/` (`parse_regest_search_query`, carried over from v1, CO-12); its
own tests are the language's cases. This module reads the parser's tree into the typed
query every engine and the hit locator take:

- Bare words must all occur; `AND` between them says the same. A bare word matches every
  word it starts (`PartialWord`): `fried` finds Friedrich.
- `OR` separates alternatives; `AND` binds tighter, so `a b OR c` is `(a AND b) OR c`.
- `"…"` is a phrase of whole words, standing together in one segment.
- `word~1` and `word~2` match the whole word with up to one or two edits; `~` alone means
  two. `"several words"~n` makes each word fuzzy.

A query matches a document when one alternative matches it: each of the alternative's
terms occurs somewhere in the document, in any segments (document-level AND, as in v1).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from dmw.content.search.query_language import parse_regest_search_query


@dataclass(frozen=True, slots=True)
class PhraseTerm:
    """A word, or several words that stand together in this order in one segment."""

    text: str


@dataclass(frozen=True, slots=True)
class PartialWord:
    """A bare word (his tree's `text` node): it matches every word it starts, `fried` finds
    Friedrich."""

    word: str


@dataclass(frozen=True, slots=True)
class FuzzyTerm:
    """A word matched with up to `maximum_edits` insertions, deletions, substitutions or
    transpositions."""

    word: str
    maximum_edits: int


type SearchTerm = PhraseTerm | PartialWord | FuzzyTerm


@dataclass(frozen=True, slots=True)
class AllTerms:
    """One alternative: every term occurs in the document."""

    terms: tuple[SearchTerm, ...]


@dataclass(frozen=True, slots=True)
class SearchQuery:
    """Alternatives, any of which matches (OR of ANDs). Never empty."""

    alternatives: tuple[AllTerms, ...]

    @property
    def terms(self) -> tuple[SearchTerm, ...]:
        return tuple(term for alternative in self.alternatives for term in alternative.terms)

    @property
    def is_fuzzy(self) -> bool:
        return any(isinstance(term, FuzzyTerm) for term in self.terms)


type V1Node = dict[str, object]
"""A node of his parser's tree: `type` is `text`, `phrase`, `fuzzy`, `and` or `or`."""

_LEAF_TYPES: Final = frozenset({"text", "phrase", "fuzzy"})


def parse_search_query(text: str) -> SearchQuery | None:
    """The query `text` states, or `None` if it states no term."""
    # His parser is annotated `-> dict` but gives `None` for a query with no term.
    tree: V1Node | None = parse_regest_search_query(text)
    if tree is None:
        return None
    kept = tuple(
        AllTerms(terms)
        for alternative in _children(tree, "or")
        if (terms := tuple(term for leaf in _children(alternative, "and") if (term := _term(leaf))))
    )
    return SearchQuery(kept) if kept else None


def _children(node: V1Node, kind: str) -> list[V1Node]:
    """A node's children if it is of `kind`, else the node alone."""
    if node["type"] != kind:
        return [node]
    children = node["children"]
    if not isinstance(children, list):
        message = f"An {kind!r} node without children: {node!r}"
        raise TypeError(message)
    return children


def _term(leaf: V1Node) -> SearchTerm | None:
    """A leaf as a typed term. Two leaves his parser makes and MongoDB Search can't run are
    read as v2 read them before (proposed to him): a fuzzy word with no edits (`word~0`) is
    the whole word, and an empty phrase or fuzzy word (`""`, `~2`) is no term."""
    kind, value = leaf["type"], str(leaf["value"])
    if kind not in _LEAF_TYPES:
        message = f"Not a leaf of the search language: {kind!r}"
        raise ValueError(message)
    if not value.strip():
        return None
    match kind:
        case "text":
            return PartialWord(value)
        case "fuzzy" if (edits := int(str(leaf["distance"]))) > 0:
            return FuzzyTerm(value, edits)
        case _:
            return PhraseTerm(value)


def to_v1_tree(query: SearchQuery) -> V1Node:
    """The typed query as his tree again, for his mapping: one alternative stands alone, one
    term needs no `and`."""
    groups: list[V1Node] = []
    for alternative in query.alternatives:
        leaves = [_leaf(term) for term in alternative.terms]
        groups.append(leaves[0] if len(leaves) == 1 else {"type": "and", "children": leaves})
    return groups[0] if len(groups) == 1 else {"type": "or", "children": groups}


def _leaf(term: SearchTerm) -> V1Node:
    match term:
        case PartialWord(word=word):
            return {"type": "text", "value": word}
        case FuzzyTerm(word=word, maximum_edits=edits):
            return {"type": "fuzzy", "value": word, "distance": edits}
        case PhraseTerm(text=text):
            return {"type": "phrase", "value": text}
