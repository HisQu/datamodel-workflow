"""The side-by-side view of a new term and its possible duplicate, field by field
(curation-ui.md CU-6). Pure.

Every predicate of either term but `rdf:type` is a field. Where both hold the same values
there is nothing to choose, so the field's action is `skip`, as in v1
(`ontologyMergeDecisionState.ts`); elsewhere it is the configured default.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.candidates.model import FieldAction
from dmw.content.rdf.terms import RDF_TYPE, BlankNode, Iri, Literal

if TYPE_CHECKING:
    from dmw.content.candidates.resolution import FieldDefaults
    from dmw.content.ontology.model_graph import ModelGraph
    from dmw.content.rdf.terms import Term


@dataclass(frozen=True, slots=True)
class FieldValue:
    text: str
    """A literal's lexical form, an IRI, or `[…]` for a blank-node structure."""
    language: str | None
    is_iri: bool


@dataclass(frozen=True, slots=True)
class FieldComparison:
    predicate: str
    term_values: tuple[FieldValue, ...]
    target_values: tuple[FieldValue, ...]
    differs: bool
    default_action: FieldAction


def compare_fields(
    model: ModelGraph, term: str, target: str, defaults: FieldDefaults
) -> tuple[FieldComparison, ...]:
    values: dict[str, defaultdict[str, set[FieldValue]]] = {
        term: defaultdict(set),
        target: defaultdict(set),
    }
    for triple in model.triples:
        subject = triple.subject
        if isinstance(subject, Iri) and subject.value in values and triple.predicate != RDF_TYPE:
            values[subject.value][triple.predicate.value].add(_value(triple.object))
    comparisons = []
    for predicate in sorted(values[term].keys() | values[target].keys()):
        own = values[term].get(predicate, set())
        other = values[target].get(predicate, set())
        differs = bool(own - other)
        comparisons.append(
            FieldComparison(
                predicate=predicate,
                term_values=_sorted(own),
                target_values=_sorted(other),
                differs=differs,
                default_action=defaults.of(predicate) if differs else FieldAction.SKIP,
            )
        )
    return tuple(comparisons)


def _value(term: Term) -> FieldValue:
    match term:
        case Literal(lexical_form=text, language=language):
            return FieldValue(text=text, language=language, is_iri=False)
        case Iri(value=value):
            return FieldValue(text=value, language=None, is_iri=True)
        case BlankNode():
            return FieldValue(text="[…]", language=None, is_iri=False)


def _sorted(values: set[FieldValue]) -> tuple[FieldValue, ...]:
    return tuple(sorted(values, key=lambda value: (value.language or "", value.text)))
