"""DMW's own vocabularies as agents search them (mcp-endpoint.md, DMW vocabularies): the
DMW process ontology `dmwp:` and the terms vocabulary `dmwt:`.

The process ontology is the core of the caller's pinned closure (`ontology_core.py`,
`services/process/model_closure.py`), so agents read the data model the checks and the type
model read. The terms vocabulary is the server's file (`kernel/dmw_terms.py`) until Q-111.
`_files` is the one place that says where they come from. Search and reads use the
reference-vocabulary index and ranking, so a DMW term reads like any other term.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.vocabulary import (
    PROCESS_NAMESPACE,
    process_vocabulary,
)
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.term_alignment.vocabulary_index import vocabulary_index
from dmw.content.term_alignment.vocabulary_search import concept_read, search_vocabularies
from dmw.kernel.bounded_cache import BoundedCache
from dmw.kernel.dmw_terms import DMWT_NAMESPACE
from dmw.kernel.released_ontologies import cite, released_ontology

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.graph.ontology_core import OntologyCore
    from dmw.content.term_alignment.vocabulary_index import VocabularyIndex
    from dmw.content.term_alignment.vocabulary_search import ReferenceSearch, ReferenceSearchPage

PROCESS_VOCABULARY_NAME: Final = "dmw-process"
TERMS_VOCABULARY_NAME: Final = "dmw-terms"
_MAXIMUM_TRIPLES: Final = 10_000
_CACHED_CORES: Final = 4
_INDEXES: Final[BoundedCache[bytes, tuple[VocabularyIndex, ...]]] = BoundedCache(_CACHED_CORES)
"""Each core's vocabulary indexes, by its process Turtle."""


@dataclass(frozen=True, slots=True)
class DmwVocabularyFile:
    name: str
    namespace: str
    version: str
    """Its `owl:versionInfo`."""
    turtle: bytes

    @property
    def reference(self) -> str:
        """The exact version read, as records cite it (`cite`, NFR-16)."""
        return cite(self.name, self.version, self.turtle)


@dataclass(frozen=True, slots=True)
class DmwVocabularySummary:
    name: str
    reference: str
    namespace: str
    terms: int


def _files(core: OntologyCore) -> tuple[DmwVocabularyFile, ...]:
    """Where DMW's own vocabularies are read from: the closure's core, the server's terms
    file."""
    terms = released_ontology(TERMS_VOCABULARY_NAME)
    return (
        DmwVocabularyFile(
            PROCESS_VOCABULARY_NAME,
            PROCESS_NAMESPACE,
            core.vocabulary.version,
            core.vocabulary.turtle,
        ),
        DmwVocabularyFile(TERMS_VOCABULARY_NAME, DMWT_NAMESPACE, terms.version, terms.turtle),
    )


def dmw_vocabulary_indexes(core: OntologyCore) -> tuple[VocabularyIndex, ...]:
    """Each vocabulary as an index of its terms, parsed once per core: the core's version
    comes from its bytes, so the bytes are the key."""
    return _INDEXES.get_or_build(core.vocabulary.turtle, lambda: _indexes(core))


def _indexes(core: OntologyCore) -> tuple[VocabularyIndex, ...]:
    syntax = OxigraphRdfSyntax()
    parsed = [
        (file, syntax.parse_turtle(file.turtle, maximum_triples=_MAXIMUM_TRIPLES))
        for file in _files(core)
    ]
    return tuple(
        vocabulary_index(file.name, file.reference, turtle.triples, (), prefixes=turtle.prefixes)
        for file, turtle in parsed
    )


def dmw_vocabulary_summaries(core: OntologyCore) -> tuple[DmwVocabularySummary, ...]:
    namespaces = {file.name: file.namespace for file in _files(core)}
    return tuple(
        DmwVocabularySummary(
            name=index.name,
            reference=index.reference,
            namespace=namespaces[index.name],
            terms=len(index.terms),
        )
        for index in dmw_vocabulary_indexes(core)
    )


def search_dmw_vocabularies(core: OntologyCore, search: ReferenceSearch) -> ReferenceSearchPage:
    """Ranked compact cards, each with its status in the process ontology."""
    page = search_vocabularies(dmw_vocabulary_indexes(core), search)
    return replace(page, cards=tuple(_with_status(card) for card in page.cards))


def read_dmw_term(core: OntologyCore, iri: str) -> JsonValue | None:
    """One term in full with its neighbourhood; `None` if no DMW vocabulary declares it."""
    for index in dmw_vocabulary_indexes(core):
        term = index.terms.get(iri)
        if term is not None:
            return _with_status(concept_read(index, term))
    return None


def _with_status(card: JsonValue) -> JsonValue:
    """Marks a `dmwp:` term the exporter never writes itself (`abstract`) or whose item
    format is not built yet (`reserved_for`), so an agent does not use it as a type. Both
    are facts of this server's writer, so they come from its own file."""
    if not isinstance(card, dict):
        return card
    iri = card.get("iri")
    if not isinstance(iri, str) or not iri.startswith(PROCESS_NAMESPACE):
        return card
    name = iri.removeprefix(PROCESS_NAMESPACE)
    vocabulary = process_vocabulary()
    status: dict[str, JsonValue] = {}
    if name in vocabulary.abstract:
        status["abstract"] = True
    if name in vocabulary.reserved:
        status["reserved_for"] = vocabulary.reserved[name]
    return {**card, **status}
