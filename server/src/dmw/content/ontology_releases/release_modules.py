"""The main artefact, the core and the modules of one ontology release (V14; package
ontology-modules, built provisionally, awaiting acceptance). Pure.

An ontology may keep some of its terms in a module on top of it, in the same namespace and the
same edit file. Each term names the document that defines it with `rdfs:isDefinedBy`: the
ontology itself, or a module the file describes as `dcterms:isPartOf` the ontology. PROV-O's
extensions (PROV-Dictionary, PROV-Links) keep `prov:` terms in documents of their own this way;
schema.org's pending area keeps `schema:` terms with `schema:isPartOf`. Term IRIs never change.

The main artefact, at the namespace document, holds every authored triple under the
ontology's one header, so every term's IRI resolves to a document that holds it, as the PROV
namespace document holds every PROV module. An ontology with modules is also written in parts,
each with its own `owl:Ontology` header: the core (`<ontology IRI>/core`, every triple that
names no module term, under a copy of the ontology's header) and each module, which imports
the core's version. A triple goes to a module when it names one of the module's terms or the
module itself, as subject, predicate or object; triples joined by a blank node stay together.
A reused class or property's declaration goes where it is needed: to the one module whose
statements alone name it (`schema:PropertyValueSpecification`, the range of a platform
property), else to the core. A term no statement names stays in the core: it is the vocabulary
the core's instance data uses, such as the process graph's `schema:name`, and its declaration
keeps that data in OWL 2 DL; so does every reused annotation property.
The core's copy renames the header only: a statement about the ontology in one of the core's own
terms keeps the ontology's IRI.
A term defined by two documents, a triple that names terms of two modules, or a module named
`core` is refused.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, NoReturn

from dmw.content.rdf.terms import (
    OWL_NAMESPACE,
    RDF_TYPE,
    RDFS_NAMESPACE,
    XSD_STRING,
    BlankNode,
    Iri,
    Literal,
    RdfTriple,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.ontology_releases.release_header import ReleaseHeader

IS_PART_OF: Final = Iri("http://purl.org/dc/terms/isPartOf")
_IS_DEFINED_BY: Final = Iri(f"{RDFS_NAMESPACE}isDefinedBy")
_ONTOLOGY: Final = Iri(f"{OWL_NAMESPACE}Ontology")
_ANNOTATION_PROPERTY: Final = Iri(f"{OWL_NAMESPACE}AnnotationProperty")
_VERSION_IRI: Final = Iri(f"{OWL_NAMESPACE}versionIRI")
_VERSION_INFO: Final = Iri(f"{OWL_NAMESPACE}versionInfo")
_IMPORTS: Final = Iri(f"{OWL_NAMESPACE}imports")
_PRIOR_VERSION: Final = Iri(f"{OWL_NAMESPACE}priorVersion")
CORE_NAME: Final = "core"
_MODULE_NAME: Final = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
"""The module's IRI after the ontology's and a `/`: a safe file and folder name."""


@dataclass(frozen=True, slots=True)
class ReleasedModule:
    name: str
    """The module's IRI after the ontology's IRI and a `/`, such as `platform`."""
    iri: str
    version_iri: str
    """`<module IRI>/<version>`, as the ontology's version IRI is `<ontology IRI>/<version>`."""
    triples: tuple[RdfTriple, ...]
    """The module's triples with its generated header."""


@dataclass(frozen=True, slots=True)
class ReleaseParts:
    main: tuple[RdfTriple, ...]
    """Every authored triple, under the ontology's one header."""
    core: ReleasedModule | None
    """The triples that name no module term, under a copy of the ontology's header named
    `<ontology IRI>/core`; `None` for an ontology without modules."""
    modules: tuple[ReleasedModule, ...]
    """In IRI order; empty for an ontology without modules."""

    @property
    def written_parts(self) -> tuple[ReleasedModule, ...]:
        """The core, then each module: what the target's module paths are written for."""
        return () if self.core is None else (self.core, *self.modules)


def release_parts(triples: Sequence[RdfTriple], header: ReleaseHeader) -> ReleaseParts:
    """The main artefact, the core and each module of the release `header` names;
    `INVALID_VALUE` for a module IRI that is no file name under the ontology's, a module named
    `core`, a term defined twice, or a triple that names terms of two modules."""
    ontology = Iri(header.ontology_iri)
    modules = sorted(
        {
            t.subject.value
            for t in triples
            if t.predicate == IS_PART_OF and t.object == ontology and isinstance(t.subject, Iri)
        }
    )
    names = {module: _module_name(header.ontology_iri, module) for module in modules}
    owner = {Iri(module): module for module in modules}
    definers: dict[Iri, set[str]] = {}
    parts_of_ontology = {header.ontology_iri, *modules}
    for t in triples:
        if (
            t.predicate == _IS_DEFINED_BY
            and isinstance(t.subject, Iri)
            and isinstance(t.object, Iri)
            and t.object.value in parts_of_ontology
        ):
            definers.setdefault(t.subject, set()).add(t.object.value)
    for term, documents in definers.items():
        if len(documents) > 1:
            _refuse(f"{term.value} is rdfs:isDefinedBy {len(documents)} parts of the ontology.")
        (document,) = documents
        if document in names:
            owner[term] = document
    own = frozenset({*definers, ontology, *owner})
    parts = _split(triples, owner, own)
    core = parts.get(None, [])
    if not modules:
        return ReleaseParts(main=tuple(triples), core=None, modules=())
    own_terms = frozenset(
        term for term, documents in definers.items() if documents == {header.ontology_iri}
    )
    released_core = _core(core, header, own_terms)
    return ReleaseParts(
        main=tuple(triples),
        core=released_core,
        modules=tuple(
            _released(module, names[module], parts.get(module, []), header, released_core)
            for module in modules
        ),
    )


def _core(
    triples: list[RdfTriple], header: ReleaseHeader, own_terms: frozenset[Iri]
) -> ReleasedModule:
    """The core under a copy of the ontology's header: its own IRI and version IRI, no prior
    version (the core had none), the same imports, and part of the ontology. A statement about
    the ontology in one of the core's own terms (`dmwp:literalType`) is content, not header: it
    keeps the ontology's IRI, so it reads the same in every artefact."""
    ontology = Iri(header.ontology_iri)
    iri = f"{header.ontology_iri}/{CORE_NAME}"
    version_iri = f"{iri}/{header.version}"
    core = Iri(iri)
    renamed: list[RdfTriple] = [RdfTriple(core, IS_PART_OF, ontology)]
    for t in triples:
        if t.subject != ontology or t.predicate in own_terms:
            renamed.append(t)
        elif t.predicate == _VERSION_IRI:
            renamed.append(RdfTriple(core, _VERSION_IRI, Iri(version_iri)))
        elif t.predicate != _PRIOR_VERSION:
            renamed.append(RdfTriple(core, t.predicate, t.object))
    return ReleasedModule(name=CORE_NAME, iri=iri, version_iri=version_iri, triples=tuple(renamed))


def _released(
    module: str,
    name: str,
    triples: list[RdfTriple],
    header: ReleaseHeader,
    core: ReleasedModule,
) -> ReleasedModule:
    version_iri = f"{module}/{header.version}"
    subject = Iri(module)
    module_header = (
        RdfTriple(subject, RDF_TYPE, _ONTOLOGY),
        RdfTriple(subject, _VERSION_IRI, Iri(version_iri)),
        RdfTriple(subject, _VERSION_INFO, Literal(header.version, XSD_STRING, None)),
        RdfTriple(subject, _IMPORTS, Iri(core.version_iri)),
    )
    return ReleasedModule(
        name=name, iri=module, version_iri=version_iri, triples=(*module_header, *triples)
    )


def _split(
    triples: Sequence[RdfTriple], owner: dict[Iri, str], own: frozenset[Iri]
) -> dict[str | None, list[RdfTriple]]:
    """The triples by the module they go to, `None` for the core: a group of triples joined by
    blank nodes goes to the module whose terms it names; a reused class or property's
    declaration to the one module that alone names it; the rest to the core."""
    parts: dict[str | None, list[RdfTriple]] = {}
    declarations: dict[Iri, list[RdfTriple]] = {}
    users: dict[Iri, set[str | None]] = {}
    for group in _joined_by_blank_nodes(triples):
        named = {
            owner[term]
            for t in group
            for term in (t.subject, t.predicate, t.object)
            if isinstance(term, Iri) and term in owner
        }
        if len(named) > 1:
            _refuse(f"A statement names terms of {len(named)} modules: {sorted(named)}.")
        declared = _declared_external(group, own)
        if declared is not None and not named:
            declarations.setdefault(declared, []).extend(group)
            continue
        part = named.pop() if named else None
        parts.setdefault(part, []).extend(group)
        for term in {term for t in group for term in (t.subject, t.predicate, t.object)}:
            if isinstance(term, Iri) and term not in own:
                users.setdefault(term, set()).add(part)
    for term, group in declarations.items():
        needed_by = users.get(term, set())
        parts.setdefault(next(iter(needed_by)) if len(needed_by) == 1 else None, []).extend(group)
    return parts


def _declared_external(group: list[RdfTriple], own: frozenset[Iri]) -> Iri | None:
    """The reused class or property a group of statements declares, such as
    `schema:PropertyValueSpecification a owl:Class`: every statement is about one IRI that is
    neither the ontology, a module nor one of their terms, and names none of them. `None` for
    any other group, and for an annotation property, which instance data of every part may
    carry (`dcterms:isReplacedBy`), so it stays in the core."""
    subjects = {t.subject for t in group}
    if len(subjects) != 1:
        return None
    (subject,) = subjects
    if not isinstance(subject, Iri) or subject in own:
        return None
    if any(term in own for t in group for term in (t.predicate, t.object)):
        return None
    if RdfTriple(subject, RDF_TYPE, _ANNOTATION_PROPERTY) in group:
        return None
    return subject


def _joined_by_blank_nodes(triples: Sequence[RdfTriple]) -> list[list[RdfTriple]]:
    """The triples in groups: a triple alone, or all triples that share blank nodes."""
    parent = list(range(len(triples)))

    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    first: dict[BlankNode, int] = {}
    for index, triple in enumerate(triples):
        for node in triple.blank_nodes():
            parent[root(index)] = root(first.setdefault(node, index))
    groups: dict[int, list[RdfTriple]] = {}
    for index, triple in enumerate(triples):
        groups.setdefault(root(index), []).append(triple)
    return list(groups.values())


def _module_name(ontology: str, module: str) -> str:
    name = module.removeprefix(f"{ontology}/")
    if name == module or not _MODULE_NAME.match(name):
        _refuse(f"The module {module} is not one file name under the ontology's IRI {ontology}.")
    if name == CORE_NAME:
        _refuse(f"The module {module} takes the name of the ontology's core.")
    return name


def _refuse(message: str) -> NoReturn:
    raise DmwError(ErrorCode.INVALID_VALUE, message, details={"field": "module"})
