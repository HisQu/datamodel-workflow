"""What the review shows of each new term's alignment (checks.md TA-6). Pure.

For every class or property a change set adds: its SKOS mappings, each with the reference
concept's card when a bound vocabulary declares it, so the review can put both definitions
side by side; its "no reference match" reason and parent-difference note; and the evidence
recorded for each trigger value. Whether two definitions mean the same is the curator's
judgement, so nothing here compares them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.rdf.terms import OWL_NAMESPACE, SKOS_NAMESPACE, Iri, Literal
from dmw.kernel.dmw_terms import ATTESTED_IN, NO_REFERENCE_MATCH, PARENT_DIFFERENCE

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm
    from dmw.content.rdf.terms import RdfTriple, Subject

MAPPING_RELATIONS: Final = ("exactMatch", "closeMatch", "broadMatch", "narrowMatch")
"""The SKOS mapping properties a new term records its candidates with (TA-3), by local name."""
_MAPPING_PREDICATES: Final = {Iri(f"{SKOS_NAMESPACE}{name}"): name for name in MAPPING_RELATIONS}
_ANNOTATED_SOURCE: Final = Iri(f"{OWL_NAMESPACE}annotatedSource")
_ANNOTATED_PROPERTY: Final = Iri(f"{OWL_NAMESPACE}annotatedProperty")
_ANNOTATED_TARGET: Final = Iri(f"{OWL_NAMESPACE}annotatedTarget")


@dataclass(frozen=True, slots=True)
class ReferenceVocabularyModel:
    """A bound vocabulary, parsed: its name and its terms."""

    name: str
    model: ModelGraph


@dataclass(frozen=True, slots=True)
class ReferenceConcept:
    vocabulary: str
    term: OntologyTerm


@dataclass(frozen=True, slots=True)
class TermMapping:
    relation: str
    """`exactMatch`, `closeMatch`, `broadMatch` or `narrowMatch`."""
    target: str
    concept: ReferenceConcept | None
    """`None` if no bound vocabulary declares the target."""


@dataclass(frozen=True, slots=True)
class TriggerEvidence:
    property: str
    form: str
    language: str | None
    attested_in: tuple[str, ...]
    """Segment references; empty if none is recorded."""


@dataclass(frozen=True, slots=True)
class TermAlignment:
    term: OntologyTerm
    mappings: tuple[TermMapping, ...]
    no_reference_match: str | None
    parent_difference: str | None
    triggers: tuple[TriggerEvidence, ...]


def term_alignments(
    head: ModelGraph,
    new_terms: Iterable[str],
    references: Sequence[ReferenceVocabularyModel],
    trigger_properties: Iterable[str],
) -> tuple[TermAlignment, ...]:
    triggers = frozenset(Iri(iri) for iri in trigger_properties)
    by_subject: dict[Subject, list[RdfTriple]] = {}
    for triple in head.triples:
        by_subject.setdefault(triple.subject, []).append(triple)
    evidence = _evidence(head.triples, by_subject)
    return tuple(
        _alignment(head.terms[iri], by_subject.get(Iri(iri), []), references, triggers, evidence)
        for iri in new_terms
        if iri in head.terms
    )


def _alignment(
    term: OntologyTerm,
    triples: Sequence[RdfTriple],
    references: Sequence[ReferenceVocabularyModel],
    trigger_properties: frozenset[Iri],
    evidence: Mapping[tuple[str, Iri, Literal], tuple[str, ...]],
) -> TermAlignment:
    mappings = sorted(
        (
            TermMapping(
                relation=_MAPPING_PREDICATES[triple.predicate],
                target=triple.object.value,
                concept=_concept(triple.object.value, references),
            )
            for triple in triples
            if triple.predicate in _MAPPING_PREDICATES and isinstance(triple.object, Iri)
        ),
        key=lambda mapping: (MAPPING_RELATIONS.index(mapping.relation), mapping.target),
    )
    triggers = sorted(
        (
            TriggerEvidence(
                property=triple.predicate.value,
                form=triple.object.lexical_form,
                language=triple.object.language,
                attested_in=evidence.get((term.iri, triple.predicate, triple.object), ()),
            )
            for triple in triples
            if triple.predicate in trigger_properties and isinstance(triple.object, Literal)
        ),
        key=lambda trigger: (trigger.property, trigger.form, trigger.language or ""),
    )
    return TermAlignment(
        term=term,
        mappings=tuple(mappings),
        no_reference_match=_text(triples, NO_REFERENCE_MATCH.value),
        parent_difference=_text(triples, PARENT_DIFFERENCE.value),
        triggers=tuple(triggers),
    )


def _concept(iri: str, references: Sequence[ReferenceVocabularyModel]) -> ReferenceConcept | None:
    for reference in references:
        term = reference.model.terms.get(iri)
        if term is not None:
            return ReferenceConcept(vocabulary=reference.name, term=term)
    return None


def _evidence(
    triples: Iterable[RdfTriple], by_subject: Mapping[Subject, Sequence[RdfTriple]]
) -> dict[tuple[str, Iri, Literal], tuple[str, ...]]:
    """`dmwt:attestedIn` of each annotated trigger value, by (term, property, value)."""
    found: dict[tuple[str, Iri, Literal], list[str]] = {}
    for triple in triples:
        if triple.predicate != _ANNOTATED_SOURCE or not isinstance(triple.object, Iri):
            continue
        axiom = {item.predicate: item.object for item in by_subject.get(triple.subject, [])}
        annotated_property = axiom.get(_ANNOTATED_PROPERTY)
        annotated_target = axiom.get(_ANNOTATED_TARGET)
        if not isinstance(annotated_property, Iri) or not isinstance(annotated_target, Literal):
            continue
        key = (triple.object.value, annotated_property, annotated_target)
        found.setdefault(key, []).extend(
            item.object.lexical_form
            for item in by_subject.get(triple.subject, [])
            if item.predicate.value == ATTESTED_IN.value and isinstance(item.object, Literal)
        )
    return {key: tuple(sorted(set(values))) for key, values in found.items()}


def _text(triples: Iterable[RdfTriple], predicate: str) -> str | None:
    values = sorted(
        triple.object.lexical_form
        for triple in triples
        if triple.predicate.value == predicate and isinstance(triple.object, Literal)
    )
    return "\n".join(values) or None
