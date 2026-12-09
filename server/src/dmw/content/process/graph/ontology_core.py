"""The core of a pinned closure: the DMW process ontology one content version uses (AR-04;
M-3, M-4, F73; built provisionally, awaiting acceptance). Pure.

A closure module that is a version of the DMW process ontology is the closure's core: it
types the ontology's own IRI `owl:Ontology` (`is_process_ontology`), as the DMW project's
module (F73) or a project's replacement (M-3) does. A module that only imports or extends
the ontology is not one. Where no module is, `ModelCores` (`services/context.py`) chooses
the core: the file shipped with the server (`PACKAGED_CORE`).
`missing_writer_terms` is M-4's check: the `dmwp:` terms this server writes that a core
does not declare ("update your DMW basis").
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.vocabulary import (
    DMWP,
    PROCESS_ONTOLOGY,
    PROCESS_VOCABULARY_VERSION,
    ProcessVocabulary,
    read_process_vocabulary,
)
from dmw.content.rdf.terms import OWL_NAMESPACE, RDF_TYPE, Iri, RdfTriple
from dmw.kernel.dmw_terms import DMWT_NAMESPACE

if TYPE_CHECKING:
    from collections.abc import Collection


class CoreOrigin(StrEnum):
    PACKAGED = "packaged"
    """The file shipped with the server (`dmw-process.ttl`)."""
    PINNED = "pinned"
    """An ontology module of the closure: the DMW project's (F73) or a replacement (M-3)."""


@dataclass(frozen=True, slots=True)
class OntologyCore:
    origin: CoreOrigin
    reference: str
    """The exact version read: the release's name for the shipped file, the module's
    version otherwise (NFR-16)."""
    vocabulary: ProcessVocabulary


PACKAGED_CORE: Final = OntologyCore(CoreOrigin.PACKAGED, PROCESS_VOCABULARY_VERSION, DMWP)

_DECLARATION: Final = RdfTriple(Iri(PROCESS_ONTOLOGY), RDF_TYPE, Iri(f"{OWL_NAMESPACE}Ontology"))
PROCESS_ONTOLOGY_MENTION: Final = b"w3id.org/hisqu/"
"""Text every file declaring the ontology holds, in its IRI or a prefix for it: a closure
parses only the modules that hold it."""


def is_process_ontology(triples: Collection[RdfTriple]) -> bool:
    """Whether a module's graph is a version of the DMW process ontology (M-3)."""
    return _DECLARATION in triples


_TERMS_DECLARATION: Final = RdfTriple(
    Iri(DMWT_NAMESPACE.removesuffix("#")), RDF_TYPE, Iri(f"{OWL_NAMESPACE}Ontology")
)
DMW_ONTOLOGIES_MENTION: Final = b"w3id.org/hisqu/dmw/"
"""Text every module declaring one of DMW's own ontologies holds, in an IRI or in a prefix
for one, however it spells the ontology's node: a closure parses only the modules that hold
it, and decides by their triples (Sol r2)."""


def is_terms_vocabulary(triples: Collection[RdfTriple]) -> bool:
    """Whether a module's graph is a version of DMW's terms vocabulary (`dmwt:`)."""
    return _TERMS_DECLARATION in triples


def pinned_core(reference: str, turtle: bytes) -> OntologyCore:
    """A closure module that is a version of the ontology, as the closure's core."""
    return OntologyCore(CoreOrigin.PINNED, reference, read_process_vocabulary(turtle))


WRITER_TERMS: Final = DMWP.declared - DMWP.abstract - DMWP.deprecated - frozenset(DMWP.reserved)
"""The `dmwp:` terms this server writes: every term of its own release but the abstract ones,
the deprecated ones and those whose item format is not built yet."""


def missing_writer_terms(core: OntologyCore) -> frozenset[str]:
    """The terms this server writes that the core does not declare; none for its own file."""
    return WRITER_TERMS - core.vocabulary.declared
