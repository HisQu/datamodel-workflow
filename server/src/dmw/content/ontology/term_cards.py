"""Term cards as values, and how a term is used in the model (processes.md P-6, P-11).

A card is what an agent or a tool needs of a term: its kind, labels, definition, parents,
domain and range, the module that declares it, what replaces a retired one, and the values
of the annotation properties a step or a call names. Usage says which properties take the
term as domain or range and which terms are its subclasses. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.ontology.term_lookup import resolve_iri
from dmw.content.rdf.terms import Iri, Literal

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from pydantic import JsonValue

    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm


@dataclass(frozen=True, slots=True)
class TermRelations:
    """How the model's terms refer to one term."""

    iri: str
    domain_of: tuple[str, ...]
    """Properties whose domain is the term."""
    range_of: tuple[str, ...]
    """Properties whose range is the term."""
    subclasses: tuple[str, ...]
    """Terms whose direct parent is the term."""


def term_card_values(
    model: ModelGraph, terms: Iterable[OntologyTerm], annotation_properties: Sequence[str]
) -> list[JsonValue]:
    """One card per term, in the given order, with the named annotation properties (IRIs or
    CURIEs resolved against the model's prefixes)."""
    wanted = tuple(
        dict.fromkeys(resolve_iri(prop, model.prefixes) for prop in annotation_properties)
    )
    annotations = _annotations(model, wanted)
    return [
        {
            "iri": term.iri,
            "kind": term.kind.value,
            "labels": [{"text": label.text, "language": label.language} for label in term.labels],
            "definition": term.definition,
            "parents": list(term.parents),
            "domain": list(term.domain),
            "range": list(term.range),
            "module": str(term.module),
            "annotations": {prop: annotations.get((term.iri, prop), []) for prop in wanted},
            **({"deprecated": True} if term.deprecated else {}),
            **({"replaced_by": list(term.replaced_by)} if term.replaced_by else {}),
        }
        for term in terms
    ]


def term_relations(model: ModelGraph, iri: str) -> TermRelations:
    terms = model.terms.values()
    return TermRelations(
        iri=iri,
        domain_of=tuple(sorted(term.iri for term in terms if iri in term.domain)),
        range_of=tuple(sorted(term.iri for term in terms if iri in term.range)),
        subclasses=tuple(sorted(term.iri for term in terms if iri in term.parents)),
    )


def _annotations(
    model: ModelGraph, properties: Sequence[str]
) -> dict[tuple[str, str], list[JsonValue]]:
    if not properties:
        return {}
    wanted = {Iri(prop) for prop in properties}
    values: dict[tuple[str, str], list[JsonValue]] = {}
    triples = (triple for module in model.modules for triple in module.graph.sorted_triples())
    for triple in triples:
        if triple.predicate not in wanted or not isinstance(triple.subject, Iri):
            continue
        value: JsonValue
        if isinstance(triple.object, Literal):
            value = {"text": triple.object.lexical_form, "language": triple.object.language}
        elif isinstance(triple.object, Iri):
            value = {"iri": triple.object.value}
        else:
            continue
        found = values.setdefault((triple.subject.value, triple.predicate.value), [])
        if value not in found:
            found.append(value)
    return values
