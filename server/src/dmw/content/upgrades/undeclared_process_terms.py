"""Terms in the DMW process ontology's namespace that the running release does not declare
(V15, V21): what an item file names, read the way each part of it is used.

An item's structured fields and prose are read as text, where a term is a full IRI or a
`dmwp:` name, as prose writes it. RDF items are parsed. A query (a SHACL-SPARQL literal, a
competency question's `sparql`) is scanned for its terms (`sparql_term_tokens`): its IRIs
and the prefixed names its own and its graph's `sh:declare` prefixes resolve, never its
strings or comments; and a `dmwp:` name it does not declare, whose meaning no scan settles.
A term the ontology declares is never a finding, whatever it means (`dmwp:Deprecated` is a
lifecycle state, and `owl:deprecated` on a retired item is a fact about the item). Pure and
synchronous: RDF parsing is CPU work for a worker thread.

Upgrades use it to tell what still needs a new version, and their tests to show that
nothing current names an old term; it outlives any one upgrade.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.vocabulary import (
    DMWP,
    PROCESS_NAMESPACE,
    PROCESS_VOCABULARY_PREFIX,
)
from dmw.content.project.item_contents import (
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
)
from dmw.content.project.item_files import read_item_file
from dmw.content.rdf.sparql_terms import sparql_term_tokens
from dmw.content.rdf.terms import SHACL_NAMESPACE, Iri, Literal

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from pydantic import JsonValue

    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.rdf.terms import RdfTriple

_LOCAL_NAME: Final = r"[A-Za-z][A-Za-z0-9]*"
_FULL_IRI: Final = re.compile(re.escape(PROCESS_NAMESPACE) + f"({_LOCAL_NAME})")
_LOCAL: Final = re.compile(_LOCAL_NAME)
_PROSE_TERM: Final = re.compile(
    rf"(?<![\w.:-]){re.escape(PROCESS_VOCABULARY_PREFIX)}:({_LOCAL_NAME})(?![\w-])"
)
SPARQL_PREDICATES: Final = frozenset(
    f"{SHACL_NAMESPACE}{name}" for name in ("select", "ask", "construct", "update")
)
"""The SHACL-SPARQL properties whose literals are queries."""
SPARQL_FIELD: Final = "sparql"
"""A competency question's query."""
_SHACL_PREFIX: Final = f"{SHACL_NAMESPACE}prefix"
_SHACL_NAMESPACE: Final = f"{SHACL_NAMESPACE}namespace"


def terms_in_text(text: str) -> set[str]:
    """Local names of the process terms prose names: full IRIs and `dmwp:` names."""
    return set(_FULL_IRI.findall(text)) | set(_PROSE_TERM.findall(text))


def terms_in_query(query: str, declared: Mapping[str, str]) -> set[str]:
    """Local names of the process terms a query names (`sparql_term_tokens`, with the
    prefixes its graph declares for it), and of each `dmwp:` name it does not declare."""
    names: set[str] = set()
    for term in sparql_term_tokens(query, declared).terms:
        if term.iri is not None:
            if is_process_term(term.iri):
                names.add(term.iri.removeprefix(PROCESS_NAMESPACE))
        elif term.prefix == PROCESS_VOCABULARY_PREFIX and _LOCAL.fullmatch(term.local):
            names.add(term.local)
    return names


def shacl_declared_prefixes(triples: Iterable[RdfTriple]) -> dict[str, str]:
    """The prefixes the graph declares for its SPARQL (`sh:declare [sh:prefix; sh:namespace]`)."""
    prefix_of: dict[object, str] = {}
    namespace_of: dict[object, str] = {}
    for triple in triples:
        if not isinstance(triple.object, Literal):
            continue
        if triple.predicate.value == _SHACL_PREFIX:
            prefix_of[triple.subject] = triple.object.lexical_form
        elif triple.predicate.value == _SHACL_NAMESPACE:
            namespace_of[triple.subject] = triple.object.lexical_form
    return {
        prefix: namespace_of[node] for node, prefix in prefix_of.items() if node in namespace_of
    }


def is_process_term(iri: str) -> bool:
    return iri.startswith(PROCESS_NAMESPACE) and _FULL_IRI.fullmatch(iri) is not None


def terms_in_triples(triples: tuple[RdfTriple, ...]) -> set[str]:
    """Local names of the process terms a graph names: its IRIs, its literals' datatypes,
    its queries and its prose."""
    declared = shacl_declared_prefixes(triples)
    names: set[str] = set()
    for triple in triples:
        for term in (triple.subject, triple.predicate, triple.object):
            if isinstance(term, Iri) and is_process_term(term.value):
                names.add(term.value.removeprefix(PROCESS_NAMESPACE))
            elif isinstance(term, Literal):
                if is_process_term(term.datatype.value):
                    names.add(term.datatype.value.removeprefix(PROCESS_NAMESPACE))
                text = term.lexical_form
                if triple.predicate.value in SPARQL_PREDICATES:
                    names |= terms_in_query(text, declared)
                else:
                    names |= terms_in_text(text)
    return names


def terms_in_json(value: JsonValue, key: str = "") -> set[str]:
    """Local names of the process terms a definition's or question's fields name."""
    if isinstance(value, dict):
        return {name for child, item in value.items() for name in terms_in_json(item, child)}
    if isinstance(value, list):
        return {name for item in value for name in terms_in_json(item, key)}
    if isinstance(value, str):
        return terms_in_query(value, {}) if key == SPARQL_FIELD else terms_in_text(value)
    return set()


@dataclass(frozen=True, slots=True)
class ItemTerms:
    """The process terms one item file names, by local name."""

    named: frozenset[str]

    @property
    def undeclared(self) -> frozenset[str]:
        return self.named - DMWP.declared


def item_terms(content: bytes, codec: ItemFileCodec) -> ItemTerms:
    """The process terms an item file names; `STORED_CONTENT_INVALID` if it is no item."""
    item = read_item_file(content).content
    if isinstance(item, OntologyModuleContent | ShapesContent):
        triples = codec.rdf.parse(content).graph.sorted_triples()
        return ItemTerms(frozenset(terms_in_triples(tuple(triples))))
    fields = item.model_dump(mode="json", by_alias=True)
    if isinstance(item, FewShotExampleContent):
        fields.pop("output_turtle", None)
        parsed = codec.rdf.syntax.parse_turtle(
            item.output_turtle.encode(), maximum_triples=codec.rdf.limits.maximum_item_triples
        )
        return ItemTerms(frozenset(terms_in_json(fields) | terms_in_triples(parsed.triples)))
    return ItemTerms(frozenset(terms_in_json(fields)))


def undeclared_process_terms(content: bytes, codec: ItemFileCodec) -> frozenset[str]:
    """The terms in the process namespace an item file names that the running release does
    not declare, by local name."""
    return item_terms(content, codec).undeclared
