"""The core and the modules of one ontology release (V14; package ontology-modules, built
provisionally, awaiting acceptance). Pure.

An ontology may keep some of its terms in a module on top of it, in the same namespace and the
same edit file. Each term names the document that defines it with `rdfs:isDefinedBy`: the
ontology itself, or a module the file describes as `dcterms:isPartOf` the ontology. PROV-O's
extensions (PROV-Dictionary, PROV-Links) keep `prov:` terms in documents of their own this way;
schema.org's pending area keeps `schema:` terms with `schema:isPartOf`. Term IRIs never change.

The release writes the core, every triple that names no module term, as its main artefact,
and each module as an artefact of its own whose one `owl:Ontology` header imports the core's
version. A triple goes to a module when it names one of the module's terms or the module
itself, as subject, predicate or object; triples joined by a blank node stay together. A term
defined by two documents, or a triple that names terms of two modules, is refused.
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
_VERSION_IRI: Final = Iri(f"{OWL_NAMESPACE}versionIRI")
_VERSION_INFO: Final = Iri(f"{OWL_NAMESPACE}versionInfo")
_IMPORTS: Final = Iri(f"{OWL_NAMESPACE}imports")
_MODULE_NAME: Final = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
"""The module's IRI after the ontology's and a `/`: a safe file and folder name."""


@dataclass(frozen=True, slots=True)
class ReleasedModule:
    name: str
    """The module's IRI after the ontology's IRI and a `/`, such as `platform`."""
    iri: str
    version_iri: str
    """`<module IRI>/<version>`, as the core's version IRI is `<ontology IRI>/<version>`."""
    triples: tuple[RdfTriple, ...]
    """The module's triples with its generated header."""


@dataclass(frozen=True, slots=True)
class ReleaseParts:
    core: tuple[RdfTriple, ...]
    """Every triple that names no module term: the ontology's own header and axioms."""
    modules: tuple[ReleasedModule, ...]
    """In IRI order; empty for an ontology without modules."""


def release_parts(triples: Sequence[RdfTriple], header: ReleaseHeader) -> ReleaseParts:
    """The core and each module of the release `header` names; `INVALID_VALUE` for a module
    IRI that is no file name under the ontology's, a term defined twice, or a triple that
    names terms of two modules."""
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
    parts: dict[str, list[RdfTriple]] = {module: [] for module in modules}
    core: list[RdfTriple] = []
    for group in _joined_by_blank_nodes(triples):
        named = {
            owner[term]
            for t in group
            for term in (t.subject, t.predicate, t.object)
            if isinstance(term, Iri) and term in owner
        }
        if len(named) > 1:
            _refuse(f"A statement names terms of {len(named)} modules: {sorted(named)}.")
        (parts[named.pop()] if named else core).extend(group)
    return ReleaseParts(
        core=tuple(core),
        modules=tuple(
            _released(module, names[module], parts[module], header) for module in modules
        ),
    )


def _released(
    module: str, name: str, triples: list[RdfTriple], header: ReleaseHeader
) -> ReleasedModule:
    version_iri = f"{module}/{header.version}"
    subject = Iri(module)
    module_header = (
        RdfTriple(subject, RDF_TYPE, _ONTOLOGY),
        RdfTriple(subject, _VERSION_IRI, Iri(version_iri)),
        RdfTriple(subject, _VERSION_INFO, Literal(header.version, XSD_STRING, None)),
        RdfTriple(subject, _IMPORTS, Iri(header.version_iri)),
    )
    return ReleasedModule(
        name=name, iri=module, version_iri=version_iri, triples=(*module_header, *triples)
    )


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
    return name


def _refuse(message: str) -> NoReturn:
    raise DmwError(ErrorCode.INVALID_VALUE, message, details={"field": "module"})
