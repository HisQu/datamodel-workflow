"""A bound reference vocabulary as an index of its terms (mcp-endpoint.md, Reference
vocabularies). Pure.

What an agent needs to find a reference concept without the whole vocabulary in context:
each term's kind, labels (`rdfs:label`, `skos:prefLabel`), alternative labels
(`skos:altLabel`, `skos:hiddenLabel`, OBO's alternative term), trigger forms (the
vocabulary's trigger properties), definitions, parents (`rdfs:subClassOf`, `rdfs:subPropertyOf`,
`skos:broader`, and the inverse of `skos:narrower`), schemes, related terms, mappings,
examples and notes. OWL class taxonomies and SKOS concept schemes read the same way.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.model_graph import (
    DEFINITION_PREDICATES,
    LABEL_PREDICATES,
    REPLACED_BY_PREDICATES,
    retired,
)
from dmw.content.ontology.term_lookup import ALTERNATIVE_LABEL_PREDICATES, local_name
from dmw.content.rdf.terms import (
    OWL_NAMESPACE,
    RDF_NAMESPACE,
    RDF_TYPE,
    RDFS_NAMESPACE,
    SKOS_NAMESPACE,
    Iri,
    Literal,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.rdf.terms import RdfTriple


class ReferenceTermKind(StrEnum):
    CLASS = "class"
    OBJECT_PROPERTY = "object_property"
    DATATYPE_PROPERTY = "datatype_property"
    ANNOTATION_PROPERTY = "annotation_property"
    CONCEPT = "concept"
    CONCEPT_SCHEME = "concept_scheme"
    INDIVIDUAL = "individual"


def _skos(name: str) -> Iri:
    return Iri(f"{SKOS_NAMESPACE}{name}")


_KIND_OF_TYPE: Final = {
    Iri(f"{OWL_NAMESPACE}Class"): ReferenceTermKind.CLASS,
    Iri(f"{RDFS_NAMESPACE}Class"): ReferenceTermKind.CLASS,
    Iri(f"{OWL_NAMESPACE}ObjectProperty"): ReferenceTermKind.OBJECT_PROPERTY,
    Iri(f"{RDF_NAMESPACE}Property"): ReferenceTermKind.OBJECT_PROPERTY,
    Iri(f"{OWL_NAMESPACE}DatatypeProperty"): ReferenceTermKind.DATATYPE_PROPERTY,
    Iri(f"{OWL_NAMESPACE}AnnotationProperty"): ReferenceTermKind.ANNOTATION_PROPERTY,
    _skos("Concept"): ReferenceTermKind.CONCEPT,
    _skos("ConceptScheme"): ReferenceTermKind.CONCEPT_SCHEME,
    Iri(f"{OWL_NAMESPACE}NamedIndividual"): ReferenceTermKind.INDIVIDUAL,
}
_KIND_PRIORITY: Final = tuple(ReferenceTermKind)
_NOT_A_TERM: Final = frozenset({Iri(f"{OWL_NAMESPACE}Ontology")})
_PARENT_PREDICATES: Final = (
    Iri(f"{RDFS_NAMESPACE}subClassOf"),
    Iri(f"{RDFS_NAMESPACE}subPropertyOf"),
    _skos("broader"),
)
_NARROWER: Final = _skos("narrower")
_SCHEME_PREDICATES: Final = (_skos("inScheme"), _skos("topConceptOf"))
_RELATED: Final = _skos("related")
MAPPING_PREDICATES: Final = tuple(
    _skos(name)
    for name in ("exactMatch", "closeMatch", "broadMatch", "narrowMatch", "relatedMatch")
)
_EXAMPLE: Final = _skos("example")
_NOTE_PREDICATES: Final = tuple(
    _skos(name) for name in ("scopeNote", "editorialNote", "note", "historyNote", "changeNote")
)
_DOMAIN: Final = Iri(f"{RDFS_NAMESPACE}domain")
_RANGE: Final = Iri(f"{RDFS_NAMESPACE}range")


@dataclass(frozen=True, slots=True)
class ReferenceText:
    text: str
    language: str | None

    def tagged(self) -> str:
        """`text@language`, the form cards show."""
        return f"{self.text}@{self.language}" if self.language else self.text


@dataclass(frozen=True, slots=True)
class ReferenceNote:
    property: str
    """The note's property by local name: `scopeNote`, `editorialNote` ..."""
    text: ReferenceText


@dataclass(frozen=True, slots=True)
class ReferenceMapping:
    relation: str
    """`exactMatch`, `closeMatch`, `broadMatch`, `narrowMatch` or `relatedMatch`."""
    target: str


@dataclass(frozen=True, slots=True)
class ReferenceTerm:
    iri: str
    kind: ReferenceTermKind
    labels: tuple[ReferenceText, ...]
    alternative_labels: tuple[ReferenceText, ...]
    trigger_forms: tuple[ReferenceText, ...]
    definitions: tuple[ReferenceText, ...]
    """Definition-like texts, the preferred property first (as model terms read them)."""
    parents: tuple[str, ...]
    schemes: tuple[str, ...]
    related: tuple[str, ...]
    mappings: tuple[ReferenceMapping, ...]
    examples: tuple[ReferenceText, ...]
    notes: tuple[ReferenceNote, ...]
    domain: tuple[str, ...]
    range: tuple[str, ...]
    deprecated: bool
    replaced_by: tuple[str, ...]

    @property
    def display_label(self) -> str:
        """The first label, or the IRI's local name."""
        if self.labels:
            return self.labels[0].text
        return local_name(self.iri)


@dataclass(frozen=True, slots=True)
class VocabularyIndex:
    """One bound vocabulary's terms, by IRI in a fixed order (kind, then IRI)."""

    name: str
    reference: str
    """The version of the artifact that holds the vocabulary."""
    terms: Mapping[str, ReferenceTerm]
    children: Mapping[str, tuple[str, ...]]
    """Direct children by parent IRI, sorted."""
    triple_count: int
    prefixes: Mapping[str, str]
    """As the vocabulary declares them, so a search finds a term by its CURIE."""


def vocabulary_index(
    name: str,
    reference: str,
    triples: Iterable[RdfTriple],
    trigger_properties: Iterable[str],
    *,
    prefixes: Mapping[str, str],
) -> VocabularyIndex:
    """The index of a parsed vocabulary. A subject typed with a kind above, or with any type
    outside the W3C vocabularies, is a term; the ontology header is none."""
    triggers = tuple(Iri(iri) for iri in dict.fromkeys(trigger_properties))
    triple_list = tuple(triples)
    objects: defaultdict[str, defaultdict[Iri, list[Iri | Literal]]] = defaultdict(
        lambda: defaultdict(list)
    )
    kinds: dict[str, ReferenceTermKind] = {}
    narrower_of: defaultdict[str, set[str]] = defaultdict(set)
    for triple in triple_list:
        if not isinstance(triple.subject, Iri) or not isinstance(triple.object, Iri | Literal):
            continue
        subject = triple.subject.value
        objects[subject][triple.predicate].append(triple.object)
        if triple.predicate == _NARROWER and isinstance(triple.object, Iri):
            narrower_of[triple.object.value].add(subject)
        if triple.predicate == RDF_TYPE and isinstance(triple.object, Iri):
            kind = _kind(triple.object)
            known = kinds.get(subject)
            if kind is not None and (
                known is None or _KIND_PRIORITY.index(kind) < _KIND_PRIORITY.index(known)
            ):
                kinds[subject] = kind
    terms = {
        iri: _term(iri, kind, objects[iri], triggers, narrower_of.get(iri, set()))
        for iri, kind in sorted(
            kinds.items(), key=lambda item: (_KIND_PRIORITY.index(item[1]), item[0])
        )
    }
    children: defaultdict[str, set[str]] = defaultdict(set)
    for term in terms.values():
        for parent in term.parents:
            children[parent].add(term.iri)
    return VocabularyIndex(
        name=name,
        reference=reference,
        terms=terms,
        children={parent: tuple(sorted(found)) for parent, found in children.items()},
        triple_count=len(triple_list),
        prefixes=prefixes,
    )


def _kind(type_iri: Iri) -> ReferenceTermKind | None:
    if type_iri in _NOT_A_TERM:
        return None
    kind = _KIND_OF_TYPE.get(type_iri)
    if kind is not None:
        return kind
    if type_iri.is_w3c_vocabulary_term() or type_iri.value.startswith(SKOS_NAMESPACE):
        return None
    return ReferenceTermKind.INDIVIDUAL


def _term(
    iri: str,
    kind: ReferenceTermKind,
    objects: Mapping[Iri, list[Iri | Literal]],
    triggers: tuple[Iri, ...],
    narrower_of: set[str],
) -> ReferenceTerm:
    return ReferenceTerm(
        iri=iri,
        kind=kind,
        labels=_texts(objects, LABEL_PREDICATES),
        alternative_labels=_texts(objects, ALTERNATIVE_LABEL_PREDICATES),
        trigger_forms=_texts(objects, triggers),
        definitions=tuple(
            text for predicate in DEFINITION_PREDICATES for text in _texts(objects, (predicate,))
        ),
        parents=tuple(sorted({*_iris(objects, _PARENT_PREDICATES), *narrower_of} - {iri})),
        schemes=_iris(objects, _SCHEME_PREDICATES),
        related=_iris(objects, (_RELATED,)),
        mappings=tuple(
            ReferenceMapping(relation=local_name(predicate.value), target=target)
            for predicate in MAPPING_PREDICATES
            for target in _iris(objects, (predicate,))
        ),
        examples=_texts(objects, (_EXAMPLE,)),
        notes=tuple(
            ReferenceNote(property=local_name(predicate.value), text=text)
            for predicate in _NOTE_PREDICATES
            for text in _texts(objects, (predicate,))
        ),
        domain=_iris(objects, (_DOMAIN,)),
        range=_iris(objects, (_RANGE,)),
        deprecated=retired(objects),
        replaced_by=_iris(objects, REPLACED_BY_PREDICATES),
    )


def _texts(
    objects: Mapping[Iri, list[Iri | Literal]], predicates: Iterable[Iri]
) -> tuple[ReferenceText, ...]:
    found = {
        ReferenceText(text=value.lexical_form, language=value.language)
        for predicate in predicates
        for value in objects.get(predicate, [])
        if isinstance(value, Literal)
    }
    return tuple(
        sorted(found, key=lambda text: (text.language is not None, text.language or "", text.text))
    )


def _iris(objects: Mapping[Iri, list[Iri | Literal]], predicates: Iterable[Iri]) -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                value.value
                for predicate in predicates
                for value in objects.get(predicate, [])
                if isinstance(value, Iri)
            }
        )
    )
