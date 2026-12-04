"""What an ontology module says about its own release: its IRI, version IRI, version and
change notes (V14, F29). Pure: read from the module's triples, which content's RDF port parses.

A release is named by the module itself, so the Turtle file and its publication can never
disagree: `owl:versionInfo` gives the folder and file names, and the change notes that name
that version are the release's notes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, NoReturn

from dmw.content.rdf.terms import Iri, Literal
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.rdf.terms import RdfTriple

_RDF_TYPE: Final = Iri("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
_OWL: Final = "http://www.w3.org/2002/07/owl#"
_ONTOLOGY: Final = Iri(f"{_OWL}Ontology")
_VERSION_IRI: Final = Iri(f"{_OWL}versionIRI")
_VERSION_INFO: Final = Iri(f"{_OWL}versionInfo")
_CHANGE_NOTE: Final = Iri("http://www.w3.org/2004/02/skos/core#changeNote")
_TITLE: Final = Iri("http://purl.org/dc/terms/title")
_LABEL: Final = Iri("http://www.w3.org/2000/01/rdf-schema#label")
_VERSION_TEXT: Final = re.compile(r"^[0-9A-Za-z][0-9A-Za-z.+-]{0,63}$")
"""A version that is safe as a file and folder name."""


@dataclass(frozen=True, slots=True)
class ReleaseHeader:
    ontology_iri: str
    version_iri: str
    version: str
    """`owl:versionInfo`, such as `1.1.0`."""
    title: str
    """The English `dcterms:title` or `rdfs:label`, else the ontology IRI."""
    change_notes: tuple[tuple[str | None, str], ...]
    """`(language, text)` of each `skos:changeNote` that names this version, sorted."""


def release_header(triples: Sequence[RdfTriple]) -> ReleaseHeader:
    """The header of a module that declares exactly one ontology with one version IRI, one
    version and a change note for that version; `INVALID_VALUE` naming what is missing."""
    ontologies = sorted(
        {
            t.subject.value
            for t in triples
            if t.predicate == _RDF_TYPE and t.object == _ONTOLOGY and isinstance(t.subject, Iri)
        }
    )
    if len(ontologies) != 1:
        _refuse(f"The module declares {len(ontologies)} ontologies; a release needs exactly one.")
    ontology = Iri(ontologies[0])
    about = [t for t in triples if t.subject == ontology]
    version_iri = _one(about, _VERSION_IRI, "owl:versionIRI")
    version = _one(about, _VERSION_INFO, "owl:versionInfo")
    if not _VERSION_TEXT.match(version):
        _refuse(f"owl:versionInfo {version!r} is no version a file can be named after.")
    notes = tuple(
        sorted(
            (t.object.language, t.object.lexical_form)
            for t in about
            if t.predicate == _CHANGE_NOTE
            and isinstance(t.object, Literal)
            and version in t.object.lexical_form
        )
    )
    if not notes:
        _refuse(f"The module has no skos:changeNote for version {version}.")
    return ReleaseHeader(
        ontology_iri=ontology.value,
        version_iri=version_iri,
        version=version,
        title=_english(about, _TITLE) or _english(about, _LABEL) or ontology.value,
        change_notes=notes,
    )


def _one(about: list[RdfTriple], predicate: Iri, name: str) -> str:
    values = {
        t.object.value if isinstance(t.object, Iri) else t.object.lexical_form
        for t in about
        if t.predicate == predicate and isinstance(t.object, Iri | Literal)
    }
    if len(values) != 1:
        _refuse(f"The ontology has {len(values)} {name}; a release needs exactly one.")
    return next(iter(values))


def _english(about: list[RdfTriple], predicate: Iri) -> str | None:
    texts = sorted(
        t.object.lexical_form
        for t in about
        if t.predicate == predicate and isinstance(t.object, Literal) and t.object.language == "en"
    )
    return texts[0] if texts else None


def _refuse(message: str) -> NoReturn:
    raise DmwError(ErrorCode.INVALID_VALUE, message, details={"field": "module"})
