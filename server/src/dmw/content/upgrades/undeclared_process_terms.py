"""Terms in the DMW process ontology's namespace that the running release does not declare
(V15, V21): what an item file names, read the way each part of it is used.

An item's structured fields and prose are read as text; RDF items are parsed, and their
SPARQL literals are read with the prefixes the query and the graph's `sh:declare` bind.
Competency questions' `sparql` likewise. A term the ontology declares is never a finding,
whatever it means (`dmwp:Deprecated` is a lifecycle state, and `owl:deprecated` on a retired
item is a fact about the item). Pure and synchronous: RDF parsing is CPU work for a worker
thread.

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
from dmw.content.rdf.terms import SHACL_NAMESPACE, Iri, Literal

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from pydantic import JsonValue

    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.rdf.terms import RdfTriple

_LOCAL_NAME: Final = r"[A-Za-z][A-Za-z0-9]*"
_FULL_IRI: Final = re.compile(re.escape(PROCESS_NAMESPACE) + f"({_LOCAL_NAME})")
_QUERY_PREFIX: Final = re.compile(r"(?i)\bPREFIX\s+([A-Za-z][\w.-]*)?:\s*<([^>]*)>")
SPARQL_PREDICATES: Final = frozenset(
    f"{SHACL_NAMESPACE}{name}" for name in ("select", "ask", "construct", "update")
)
"""The SHACL-SPARQL properties whose literals are queries."""
SPARQL_FIELD: Final = "sparql"
"""A competency question's query."""
_SHACL_PREFIX: Final = f"{SHACL_NAMESPACE}prefix"
_SHACL_NAMESPACE: Final = f"{SHACL_NAMESPACE}namespace"


def prefixed_term(prefix: str) -> re.Pattern[str]:
    """`<prefix>:<local name>` as a whole token."""
    return re.compile(rf"(?<![\w.:-]){re.escape(prefix)}:({_LOCAL_NAME})(?![\w-])")


def query_prefixes(query: str, declared: Mapping[str, str]) -> dict[str, str]:
    """The prefixes a query uses: what the graph declares for it (`sh:declare`), then its
    own `PREFIX` lines, which win."""
    prefixes = dict(declared)
    prefixes.update({name or "": namespace for name, namespace in _QUERY_PREFIX.findall(query)})
    return prefixes


def process_prefixes(prefixes: Mapping[str, str]) -> frozenset[str]:
    """The prefixes bound to the process namespace; `dmwp` always, as prose writes it."""
    return frozenset(
        {PROCESS_VOCABULARY_PREFIX}
        | {name for name, namespace in prefixes.items() if namespace == PROCESS_NAMESPACE}
    )


def terms_in_text(text: str, prefixes: Iterable[str]) -> set[str]:
    """Local names of the process terms a text names, in full or with one of `prefixes`."""
    names = set(_FULL_IRI.findall(text))
    for prefix in prefixes:
        names.update(prefixed_term(prefix).findall(text))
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
                    names |= terms_in_text(text, process_prefixes(query_prefixes(text, declared)))
                else:
                    names |= terms_in_text(text, process_prefixes({}))
    return names


def terms_in_json(value: JsonValue, key: str = "") -> set[str]:
    """Local names of the process terms a definition's or question's fields name."""
    if isinstance(value, dict):
        return {name for child, item in value.items() for name in terms_in_json(item, child)}
    if isinstance(value, list):
        return {name for item in value for name in terms_in_json(item, key)}
    if isinstance(value, str):
        prefixes = query_prefixes(value, {}) if key == SPARQL_FIELD else {}
        return terms_in_text(value, process_prefixes(prefixes))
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
