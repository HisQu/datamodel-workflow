"""The DMW process vocabulary, `dmw-process@3` (process-governance.md PG-1).

`dmw-process.ttl` next to this module is the meta-model's single source of truth. This
module owns its namespace, the one constant `PROCESS_NAMESPACE`: the file's `dmwp:` prefix
must name exactly it, or loading fails. A vocabulary is global like `prov:`, so the
namespace is fixed (Q-77, w3id.org) and never under an installation's IRI base, which
names instances only.

`DMWP.term(name)` gives a declared term and refuses any other, so a misspelt term fails
when the module that names it is imported, not in a graph nobody reads.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import TYPE_CHECKING, Final

from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import Iri as SyntaxIri
from dmw.content.rdf.terms import Literal as SyntaxLiteral
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import Iri

if TYPE_CHECKING:
    from collections.abc import Mapping

PROCESS_NAMESPACE: Final = "https://w3id.org/hisqu/dmw/process#"
PROCESS_VOCABULARY_PREFIX: Final = "dmwp"
PROCESS_VOCABULARY_VERSION: Final = "dmw-process@3"
VOCABULARY_FILE: Final = "dmw-process.ttl"
_MAXIMUM_VOCABULARY_TRIPLES: Final = 5000
_RDF_TYPE: Final = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
_SHACL: Final = "http://www.w3.org/ns/shacl#"


@dataclass(frozen=True, slots=True)
class ProcessVocabulary:
    turtle: bytes
    """The file as shipped; the process graph includes it as model."""
    declared: frozenset[str]
    """Local names of every `dmwp:` term the file types, but its own shapes."""
    abstract: frozenset[str]
    """Terms the exporter never writes itself."""
    reserved: Mapping[str, str]
    """Terms whose format is not built yet → the work package that builds it."""

    def term(self, name: str) -> Iri:
        if name not in self.declared:
            message = f"dmwp:{name} is not declared in {VOCABULARY_FILE}."
            raise DmwError(ErrorCode.INTERNAL_ERROR, message)
        return Iri(f"{PROCESS_NAMESPACE}{name}")


@cache
def process_vocabulary() -> ProcessVocabulary:
    turtle = resources.files(__package__).joinpath(VOCABULARY_FILE).read_bytes()
    parsed = OxigraphRdfSyntax().parse_turtle(turtle, maximum_triples=_MAXIMUM_VOCABULARY_TRIPLES)
    if parsed.prefixes.get(PROCESS_VOCABULARY_PREFIX) != PROCESS_NAMESPACE:
        message = f"{VOCABULARY_FILE} must declare @prefix dmwp: <{PROCESS_NAMESPACE}>."
        raise DmwError(ErrorCode.INTERNAL_ERROR, message)
    declared: set[str] = set()
    shapes: set[str] = set()
    abstract: set[str] = set()
    reserved: dict[str, str] = {}
    for triple in parsed.triples:
        subject = triple.subject
        if not (isinstance(subject, SyntaxIri) and subject.value.startswith(PROCESS_NAMESPACE)):
            continue
        name = subject.value.removeprefix(PROCESS_NAMESPACE)
        predicate = triple.predicate.value
        object_ = triple.object
        if predicate == _RDF_TYPE and isinstance(object_, SyntaxIri):
            (shapes if object_.value.startswith(_SHACL) else declared).add(name)
        elif predicate == f"{PROCESS_NAMESPACE}abstract":
            abstract.add(name)
        elif predicate == f"{PROCESS_NAMESPACE}reservedFor" and isinstance(object_, SyntaxLiteral):
            reserved[name] = object_.lexical_form
    return ProcessVocabulary(
        turtle=turtle,
        declared=frozenset(declared - shapes),
        abstract=frozenset(abstract),
        reserved=reserved,
    )


DMWP: Final = process_vocabulary()
