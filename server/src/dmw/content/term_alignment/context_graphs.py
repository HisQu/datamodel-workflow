"""The two context graphs of a model check (checks.md TA-2). Pure.

- **Reference vocabularies:** every vocabulary the project binds by role, merged, and the
  properties that hold each one's trigger forms, typed `dmwt:TriggerProperty`.
- **Change context:** the terms declared at a change set's head but not at its base, typed
  `dmwt:NewTerm`, and the project's own trigger properties.

Reviewed shapes name both graphs by their fixed IRIs, so a generic library shape compares a
project's new terms with whatever vocabularies that project binds.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.selectors import OntologyTermKind
from dmw.kernel.checks import ContextGraph, RdfGraphSource
from dmw.kernel.dmw_terms import (
    CHANGE_CONTEXT_GRAPH,
    NEW_TERM,
    REFERENCE_VOCABULARIES_GRAPH,
    TRIGGER_PROPERTY,
)
from dmw.kernel.rdf import Iri, Quad, canonical_n_triples
from dmw.kernel.rdf_vocabularies import RDF_TYPE

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.content.ontology.model_graph import ModelGraph
    from dmw.kernel.refs import VersionRef

ALIGNED_TERM_KINDS: Final = frozenset(
    {
        OntologyTermKind.CLASS,
        OntologyTermKind.OBJECT_PROPERTY,
        OntologyTermKind.DATATYPE_PROPERTY,
    }
)
"""The kinds of new term that record an alignment (TA-3)."""
TRIGGER_PROPERTIES_SOURCE: Final = "trigger properties"
NEW_TERMS_SOURCE: Final = "new terms"


@dataclass(frozen=True, slots=True)
class BoundVocabulary:
    """One reference vocabulary as a check reads it: its Turtle and trigger properties, or
    why it could not be read."""

    name: str
    reference: VersionRef | None
    """The artifact version that holds it; `None` if it does not exist."""
    turtle: str | None
    trigger_properties: tuple[str, ...]
    problem: str | None = None


def reference_vocabularies_graph(vocabularies: Sequence[BoundVocabulary]) -> ContextGraph:
    problems = [
        f"{vocabulary.name}: {vocabulary.problem}"
        for vocabulary in vocabularies
        if vocabulary.problem is not None
    ]
    sources = [
        RdfGraphSource(
            name=f"reference vocabulary {vocabulary.name} ({vocabulary.reference})",
            turtle=vocabulary.turtle.encode(),
        )
        for vocabulary in vocabularies
        if vocabulary.turtle is not None
    ]
    trigger_properties = sorted(
        {iri for vocabulary in vocabularies for iri in vocabulary.trigger_properties}
    )
    if trigger_properties:
        sources.append(_typed(TRIGGER_PROPERTIES_SOURCE, trigger_properties, TRIGGER_PROPERTY))
    return ContextGraph(
        iri=REFERENCE_VOCABULARIES_GRAPH,
        sources=tuple(sources),
        problem="; ".join(problems) or None,
    )


def change_context_graph(
    new_terms: Iterable[str], trigger_properties: Iterable[str]
) -> ContextGraph:
    return ContextGraph(
        iri=CHANGE_CONTEXT_GRAPH,
        sources=(
            _typed(NEW_TERMS_SOURCE, sorted(new_terms), NEW_TERM),
            _typed(TRIGGER_PROPERTIES_SOURCE, sorted(set(trigger_properties)), TRIGGER_PROPERTY),
        ),
    )


def new_terms(base: ModelGraph, head: ModelGraph) -> tuple[str, ...]:
    """The classes and properties declared at the head but not at the base, by IRI."""
    return tuple(
        iri
        for iri, term in head.terms.items()
        if term.kind in ALIGNED_TERM_KINDS and iri not in base.terms
    )


def _typed(name: str, iris: Iterable[str], class_: Iri) -> RdfGraphSource:
    graph = Iri(REFERENCE_VOCABULARIES_GRAPH)
    return RdfGraphSource(
        name=name,
        turtle=canonical_n_triples(Quad(Iri(iri), RDF_TYPE, class_, graph) for iri in iris),
    )
