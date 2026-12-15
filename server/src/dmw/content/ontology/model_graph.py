"""A model version's ontology modules as one graph, and the terms declared in it.

Read for the ontology reads agents and selectors need (mcp-endpoint.md, Tools; W-4):
term search, term cards and slices. Pure over canonical graphs (content D-9).

A term is an IRI typed as a class, a property or an individual in any module. Its labels
(`rdfs:label`, `skos:prefLabel`), definition (`skos:definition`, IAO's definition, then
`rdfs:comment`), parents, domains and ranges are gathered from every module, because
axioms about a term may live in another module than its declaration.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.selectors import OntologyTermKind
from dmw.content.rdf.terms import (
    OWL_NAMESPACE,
    RDF_NAMESPACE,
    RDF_TYPE,
    RDFS_NAMESPACE,
    SKOS_NAMESPACE,
    Iri,
    Literal,
    RdfTriple,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.rdf.canonical_graphs import CanonicalGraph
    from dmw.content.rdf.terms import Subject
    from dmw.kernel.refs import VersionRef

RDFS_LABEL: Final = Iri(f"{RDFS_NAMESPACE}label")
RDFS_COMMENT: Final = Iri(f"{RDFS_NAMESPACE}comment")
RDFS_SUBCLASS_OF: Final = Iri(f"{RDFS_NAMESPACE}subClassOf")
RDFS_SUBPROPERTY_OF: Final = Iri(f"{RDFS_NAMESPACE}subPropertyOf")
RDFS_DOMAIN: Final = Iri(f"{RDFS_NAMESPACE}domain")
RDFS_RANGE: Final = Iri(f"{RDFS_NAMESPACE}range")
LABEL_PREDICATES: Final = (RDFS_LABEL, Iri(f"{SKOS_NAMESPACE}prefLabel"))
ALTERNATIVE_LABEL_PREDICATES: Final = (
    Iri(f"{SKOS_NAMESPACE}altLabel"),
    Iri(f"{SKOS_NAMESPACE}hiddenLabel"),
    Iri("http://purl.obolibrary.org/obo/IAO_0000118"),
)
"""`skos:altLabel`, `skos:hiddenLabel` and OBO's alternative term."""
DEFINITION_PREDICATES: Final = (
    Iri(f"{SKOS_NAMESPACE}definition"),
    Iri("http://purl.obolibrary.org/obo/IAO_0000115"),
    RDFS_COMMENT,
)
"""What a term means, in words: people and agents read it as the term's meaning. Many
ontologies use `rdfs:comment` as their only definition."""
NOTE_PREDICATES: Final = tuple(
    Iri(f"{SKOS_NAMESPACE}{name}")
    for name in ("scopeNote", "editorialNote", "note", "historyNote", "changeNote")
)
"""SKOS's notes; `skos:definition` and `skos:example` are notes in SKOS too, but each has its
own place here."""
SKOS_EXAMPLE: Final = Iri(f"{SKOS_NAMESPACE}example")
WORDING_PREDICATES: Final = frozenset(
    {
        *LABEL_PREDICATES,
        *ALTERNATIVE_LABEL_PREDICATES,
        *NOTE_PREDICATES,
        SKOS_EXAMPLE,
        Iri("http://purl.org/dc/terms/description"),
    }
)
"""Annotations that name or explain a term without saying what it means: labels, notes,
examples and descriptions. A change to them changes no use of the term."""
ANNOTATION_PREDICATES: Final = WORDING_PREDICATES | frozenset(DEFINITION_PREDICATES)
"""Every annotation of a term: its wording and its definitions (ADR-0028-D2's editorial
statements)."""
PARENT_PREDICATES: Final = frozenset({RDFS_SUBCLASS_OF, RDFS_SUBPROPERTY_OF})
OWL_DEPRECATED: Final = Iri(f"{OWL_NAMESPACE}deprecated")
REPLACED_BY_PREDICATES: Final = (
    Iri("http://purl.org/dc/terms/isReplacedBy"),
    Iri("http://purl.obolibrary.org/obo/IAO_0100001"),
)
"""`dcterms:isReplacedBy` and OBO's "term replaced by"."""
OWL_ONTOLOGY: Final = Iri(f"{OWL_NAMESPACE}Ontology")
OWL_VERSION_INFO: Final = Iri(f"{OWL_NAMESPACE}versionInfo")
OWL_VERSION_IRI: Final = Iri(f"{OWL_NAMESPACE}versionIRI")
OWL_IMPORTS: Final = Iri(f"{OWL_NAMESPACE}imports")
_DCTERMS: Final = "http://purl.org/dc/terms/"
_DC: Final = "http://purl.org/dc/elements/1.1/"
HEADER_TITLE_PREDICATES: Final = (Iri(f"{_DCTERMS}title"), Iri(f"{_DC}title"), RDFS_LABEL)
HEADER_DESCRIPTION_PREDICATES: Final = (
    Iri(f"{_DCTERMS}description"),
    Iri(f"{_DC}description"),
    RDFS_COMMENT,
)
_KIND_OF_TYPE: Final = {
    Iri(f"{OWL_NAMESPACE}Class"): OntologyTermKind.CLASS,
    Iri(f"{RDFS_NAMESPACE}Class"): OntologyTermKind.CLASS,
    Iri(f"{OWL_NAMESPACE}ObjectProperty"): OntologyTermKind.OBJECT_PROPERTY,
    Iri(f"{RDF_NAMESPACE}Property"): OntologyTermKind.OBJECT_PROPERTY,
    Iri(f"{OWL_NAMESPACE}DatatypeProperty"): OntologyTermKind.DATATYPE_PROPERTY,
    Iri(f"{OWL_NAMESPACE}AnnotationProperty"): OntologyTermKind.ANNOTATION_PROPERTY,
    Iri(f"{OWL_NAMESPACE}NamedIndividual"): OntologyTermKind.INDIVIDUAL,
}
_KIND_PRIORITY: Final = tuple(OntologyTermKind)


@dataclass(frozen=True, slots=True)
class TermLabel:
    text: str
    language: str | None


@dataclass(frozen=True, slots=True)
class OntologyTerm:
    """A term card: what an agent needs to use a term without reading its module."""

    iri: str
    kind: OntologyTermKind
    labels: tuple[TermLabel, ...]
    definitions: tuple[TermLabel, ...]
    """Its definition in every language, from the first definition predicate that has one."""
    parents: tuple[str, ...]
    domain: tuple[str, ...]
    range: tuple[str, ...]
    module: VersionRef
    """The first module (in listing order) that declares the term."""
    deprecated: bool = False
    """`owl:deprecated true` in some module: retired, kept for what still uses it."""
    replaced_by: tuple[str, ...] = ()
    """The terms that replace it, as its modules name them."""

    @property
    def definition(self) -> str | None:
        """The definition an agent reads: untagged or English first, else the first language."""
        ranked = sorted(self.definitions, key=lambda value: value.language not in {None, "en"})
        return ranked[0].text if ranked else None


@dataclass(frozen=True, slots=True)
class OntologyHeader:
    """What a module's one `owl:Ontology` says of itself (F29): its names and what it imports."""

    iri: str
    version_iri: str | None
    titles: tuple[TermLabel, ...]
    """Every language of the first title predicate that has one (`dcterms:title`, then
    `dc:title`, then `rdfs:label`)."""
    descriptions: tuple[TermLabel, ...]
    """As `titles`, for `dcterms:description`, `dc:description`, then `rdfs:comment`."""
    imports: tuple[str, ...]
    """Its `owl:imports` targets, in IRI order."""


@dataclass(frozen=True, slots=True)
class ModuleGraph:
    reference: VersionRef
    name: str
    prefixes: Mapping[str, str]
    graph: CanonicalGraph


@dataclass(frozen=True, slots=True)
class ModelGraph:
    """Every ontology module of one model version, its triples, and its terms."""

    modules: tuple[ModuleGraph, ...]
    triples: frozenset[RdfTriple]
    terms: Mapping[str, OntologyTerm]
    """By IRI, in a fixed order: by kind, then IRI."""

    @property
    def prefixes(self) -> dict[str, str]:
        """Every module's prefixes; a name declared twice keeps its first module's IRI."""
        merged: dict[str, str] = {}
        for module in self.modules:
            for name, iri in module.prefixes.items():
                merged.setdefault(name, iri)
        return merged


def model_graph(modules: Iterable[ModuleGraph]) -> ModelGraph:
    module_list = tuple(modules)
    triples = frozenset().union(*(module.graph.triples for module in module_list))
    declared: dict[str, tuple[OntologyTermKind, VersionRef]] = {}
    for module in module_list:
        for triple in module.graph.sorted_triples():
            kind = _declared_kind(triple)
            if kind is None or not isinstance(triple.subject, Iri):
                continue
            iri = triple.subject.value
            known = declared.get(iri)
            if known is None or _KIND_PRIORITY.index(kind) < _KIND_PRIORITY.index(known[0]):
                declared[iri] = (kind, known[1] if known is not None else module.reference)
    by_subject = _objects_by_subject(triples)
    terms = {
        iri: _term_card(iri, kind, module, by_subject[Iri(iri)])
        for iri, (kind, module) in sorted(
            declared.items(), key=lambda item: (_KIND_PRIORITY.index(item[1][0]), item[0])
        )
    }
    return ModelGraph(modules=module_list, triples=triples, terms=terms)


def declared_iris(module: ModuleGraph) -> frozenset[str]:
    """The IRIs one module types as a class, a property or an individual."""
    return frozenset(
        triple.subject.value
        for triple in module.graph.triples
        if isinstance(triple.subject, Iri) and _declared_kind(triple) is not None
    )


def ontology_headers(triples: Iterable[RdfTriple]) -> frozenset[Subject]:
    """The subjects typed `owl:Ontology`: a module's own header, whose version is its release,
    not a term."""
    return frozenset(
        triple.subject
        for triple in triples
        if triple.predicate == RDF_TYPE and triple.object == OWL_ONTOLOGY
    )


def missing_imports(model: ModelGraph) -> dict[VersionRef, tuple[str, ...]]:
    """Per module, the `owl:imports` targets no module of `model` holds, in IRI order; a module
    that misses none is left out. A module holds an ontology when it declares it as an
    `owl:Ontology` by its IRI or its `owl:versionIRI`, the two names an import may use (OWL 2
    Structural Specification, section 3.4), compared exactly. DMW fetches no import (content
    D-8), so a target the project does not hold as a module is missing, which the Data model
    page says; the DMW library's quality profile warns of it in every review (QP-13)."""
    held = ontology_names(model.triples)
    missing: dict[VersionRef, tuple[str, ...]] = {}
    for module in model.modules:
        targets = sorted(imported_iris(module.graph.triples) - held)
        if targets:
            missing[module.reference] = tuple(targets)
    return missing


def held_modules(
    modules: Mapping[str, Iterable[RdfTriple]], repositories: Mapping[str, str]
) -> frozenset[str]:
    """The modules, by item ID, that a data model holds because another of its modules imports
    them (package held-imports, built provisionally, awaiting acceptance): their checks reason
    on them and never check them. A module is held when another module imports its ontology,
    by its IRI or its version IRI as `missing_imports` matches, and that importer is held
    itself or is not pinned to the same repository (`repositories`: each pinned module's; a
    module made in DMW has none). A project's own modules, in its one repository or in none,
    import each other and stay its own. Pure."""
    names: dict[str, set[str]] = defaultdict(set)
    imports: dict[str, frozenset[str]] = {}
    for module, triples in modules.items():
        listed = tuple(triples)
        for name in ontology_names(listed):
            names[name].add(module)
        imports[module] = imported_iris(listed)
    held: set[str] = set()
    grew = True
    while grew:
        grew = False
        for importer, targets in imports.items():
            for module in {module for target in targets for module in names.get(target, ())}:
                if module == importer or module in held:
                    continue
                if importer in held or repositories.get(importer) != repositories.get(module):
                    held.add(module)
                    grew = True
    return frozenset(held)


def own_model(model: ModelGraph, repositories: Mapping[str, str]) -> ModelGraph:
    """`model` without the modules it holds (`held_modules`): what the project's own change
    can change. Pure."""
    if not repositories:
        return model
    held = held_modules(
        {str(module.reference.item_id): module.graph.triples for module in model.modules},
        repositories,
    )
    if not held:
        return model
    return model_graph(m for m in model.modules if str(m.reference.item_id) not in held)


def ontology_names(triples: Iterable[RdfTriple]) -> frozenset[str]:
    """The IRIs and version IRIs of the ontologies `triples` declare: the names an
    `owl:imports` may use (OWL 2 Structural Specification, section 3.4)."""
    listed = tuple(triples)
    headers = ontology_headers(listed)
    return frozenset(
        {header.value for header in headers if isinstance(header, Iri)}
        | {
            triple.object.value
            for triple in listed
            if triple.predicate == OWL_VERSION_IRI
            and triple.subject in headers
            and isinstance(triple.object, Iri)
        }
    )


def imported_iris(triples: Iterable[RdfTriple]) -> frozenset[str]:
    """The `owl:imports` targets `triples` name."""
    return frozenset(
        triple.object.value
        for triple in triples
        if triple.predicate == OWL_IMPORTS and isinstance(triple.object, Iri)
    )


def ontology_header(module: ModuleGraph) -> OntologyHeader | None:
    """The header of the one ontology the module declares; `None` where it declares none or
    several, as for `module_release`."""
    headers = ontology_headers(module.graph.triples)
    if len(headers) != 1:
        return None
    (subject,) = headers
    if not isinstance(subject, Iri):
        return None
    objects = _objects_by_subject(module.graph.triples)[subject]
    version_iris = _iris(objects, OWL_VERSION_IRI)
    return OntologyHeader(
        iri=subject.value,
        version_iri=version_iris[0] if len(version_iris) == 1 else None,
        titles=_first_texts(objects, HEADER_TITLE_PREDICATES),
        descriptions=_first_texts(objects, HEADER_DESCRIPTION_PREDICATES),
        imports=_iris(objects, OWL_IMPORTS),
    )


def module_release(module: ModuleGraph) -> str | None:
    """The release the module names for itself: the `owl:versionInfo` of the one ontology it
    declares, such as `0.8.1`; `None` where it declares no ontology, several, or no single
    version. Its owner writes it, so it holds for the pinned file (Daniel's D-4)."""
    return declared_release(module.graph.triples)


def declared_release(triples: Iterable[RdfTriple]) -> str | None:
    """`module_release` of a module's triples."""
    return header_value(triples, frozenset({OWL_VERSION_INFO}))


def header_value(triples: Iterable[RdfTriple], predicates: frozenset[Iri]) -> str | None:
    """The one value the one ontology the triples declare gives for `predicates`: a literal's
    lexical form or an IRI; `None` where they declare no ontology, several, or no single
    value."""
    stated = tuple(triples)
    ontologies = ontology_headers(stated)
    if len(ontologies) != 1:
        return None
    values = {
        triple.object.lexical_form if isinstance(triple.object, Literal) else triple.object.value
        for triple in stated
        if triple.subject in ontologies
        and triple.predicate in predicates
        and isinstance(triple.object, Literal | Iri)
    }
    return next(iter(values)) if len(values) == 1 else None


def _declared_kind(triple: RdfTriple) -> OntologyTermKind | None:
    if triple.predicate != RDF_TYPE or not isinstance(triple.object, Iri):
        return None
    kind = _KIND_OF_TYPE.get(triple.object)
    if kind is not None:
        return kind
    if triple.object.is_w3c_vocabulary_term():
        return None
    return OntologyTermKind.INDIVIDUAL


def _objects_by_subject(
    triples: Iterable[RdfTriple],
) -> defaultdict[Subject, defaultdict[Iri, list[Iri | Literal]]]:
    index: defaultdict[Subject, defaultdict[Iri, list[Iri | Literal]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for triple in triples:
        if isinstance(triple.object, Iri | Literal):
            index[triple.subject][triple.predicate].append(triple.object)
    return index


def _term_card(
    iri: str,
    kind: OntologyTermKind,
    module: VersionRef,
    objects: Mapping[Iri, list[Iri | Literal]],
) -> OntologyTerm:
    return OntologyTerm(
        iri=iri,
        kind=kind,
        labels=_texts(objects, LABEL_PREDICATES),
        definitions=_first_texts(objects, DEFINITION_PREDICATES),
        parents=_iris(objects, *PARENT_PREDICATES),
        domain=_iris(objects, RDFS_DOMAIN),
        range=_iris(objects, RDFS_RANGE),
        module=module,
        deprecated=retired(objects),
        replaced_by=_iris(objects, *REPLACED_BY_PREDICATES),
    )


def retired(objects: Mapping[Iri, list[Iri | Literal]]) -> bool:
    """`owl:deprecated true`, by a subject's objects per predicate."""
    return any(
        isinstance(value, Literal) and value.lexical_form in {"true", "1"}
        for value in objects.get(OWL_DEPRECATED, [])
    )


def _texts(
    objects: Mapping[Iri, list[Iri | Literal]], predicates: tuple[Iri, ...]
) -> tuple[TermLabel, ...]:
    """The literals of `predicates`, untagged first, then by language and text."""
    return tuple(
        sorted(
            {
                TermLabel(text=value.lexical_form, language=value.language)
                for predicate in predicates
                for value in objects.get(predicate, [])
                if isinstance(value, Literal)
            },
            key=lambda label: (label.language is not None, label.language or "", label.text),
        )
    )


def _first_texts(
    objects: Mapping[Iri, list[Iri | Literal]], predicates: tuple[Iri, ...]
) -> tuple[TermLabel, ...]:
    """`_texts` of the first of `predicates` that has any."""
    return next((texts for predicate in predicates if (texts := _texts(objects, (predicate,)))), ())


def _iris(objects: Mapping[Iri, list[Iri | Literal]], *predicates: Iri) -> tuple[str, ...]:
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
