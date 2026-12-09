"""The DMW process ontology (process-governance.md PG-1, V18).

`dmw-process.ttl` next to this module is the meta-model's single source of truth. This
module owns its namespace, the one constant `PROCESS_NAMESPACE`: the file's `dmwp:` prefix
must name exactly it, or loading fails. A vocabulary is global like `prov:`, so the
namespace is fixed (Q-77, w3id.org) and never under an installation's IRI base, which
names instances only. The version is the file's `owl:versionInfo`: the release, or between
releases the pre-release after it, which the kernel's release reader checks (W-12). Records
cite the exact bytes (`PROCESS_VOCABULARY_VERSION`).

`DMWP.term(name)` gives a declared term and refuses any other, so a misspelt term fails
when the module that names it is imported, not in a graph nobody reads. Earlier drafts'
renamed terms are not in the file (V15): only the one-time upgrade to 1.0.0 knows them
(`content/upgrades/process_ontology_1/term_map.py`), and it goes with it (V21). Other
packages read
the release, the namespace and the terms from `process-vocabulary.schema.json`, which
`dmw-export-schemas` writes from here, never from a copy of their own.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import Iri as SyntaxIri
from dmw.content.rdf.terms import Literal as SyntaxLiteral
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.rdf import Iri
from dmw.kernel.released_ontologies import released_ontology

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

PROCESS_NAMESPACE: Final = "https://w3id.org/hisqu/dmw/process#"
PROCESS_VOCABULARY_PREFIX: Final = "dmwp"
VOCABULARY_FILE: Final = "dmw-process.ttl"
_MAXIMUM_VOCABULARY_TRIPLES: Final = 5000
PROCESS_ONTOLOGY: Final = PROCESS_NAMESPACE.removesuffix("#")
"""The ontology's own IRI, by which a closure recognises a version of it (M-3)."""
_RDF_TYPE: Final = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
_VERSION_INFO: Final = "http://www.w3.org/2002/07/owl#versionInfo"
_LITERAL_TYPE: Final = f"{PROCESS_NAMESPACE}literalType"
_DEVELOPMENT_STAGE: Final = f"{PROCESS_NAMESPACE}developmentStage"
_ABSTRACT: Final = f"{PROCESS_NAMESPACE}abstract"
_DEPRECATED: Final = "http://www.w3.org/2002/07/owl#deprecated"
_MARKS: Final = frozenset({_ABSTRACT, _DEPRECATED})
"""Marks a term carries as `true`, as the file states them."""


@dataclass(frozen=True, slots=True)
class ProcessVocabulary:
    turtle: bytes
    """The file as shipped; the process graph includes it as model."""
    version: str
    """The release the file names (`owl:versionInfo`), such as `3.0.0`."""
    declared: frozenset[str]
    """Local names of every `dmwp:` term the file types."""
    abstract: frozenset[str]
    """Terms the exporter never writes itself."""
    deprecated: frozenset[str]
    """Terms kept for what was written before (`owl:deprecated true`); the exporter writes
    their replacements."""
    reserved: Mapping[str, str]
    """Terms whose format is not built yet → the work package that builds it."""
    literal_types: tuple[str, ...]
    """The XML Schema datatypes whose plain values the runtime holds (`dmwp:literalType`)."""
    development_stages: Mapping[str, int]
    """Data classes attached to documents → how developed that data is
    (`dmwp:developmentStage`); a higher stage is more developed."""

    def term(self, name: str) -> Iri:
        if name not in self.declared:
            message = f"dmwp:{name} is not declared in {VOCABULARY_FILE}."
            raise DmwError(ErrorCode.INTERNAL_ERROR, message)
        return Iri(f"{PROCESS_NAMESPACE}{name}")


@cache
def process_vocabulary() -> ProcessVocabulary:
    """The file shipped with the server, read once: its release, checked by its digest, or the
    pre-release after it that the file names (`released_ontologies.py`)."""
    return read_process_vocabulary(released_ontology("dmw-process").turtle, shipped=True)


def read_process_vocabulary(turtle: bytes, *, shipped: bool = False) -> ProcessVocabulary:
    """A file of the DMW process ontology: the shipped one, or a pinned closure's core
    (`ontology_core.py`). Only the shipped file must spell the namespace `dmwp:`, the
    house convention its lint reads; a pinned core is read by its triples, whatever its
    prefixes."""
    parsed = OxigraphRdfSyntax().parse_turtle(turtle, maximum_triples=_MAXIMUM_VOCABULARY_TRIPLES)
    if shipped and parsed.prefixes.get(PROCESS_VOCABULARY_PREFIX) != PROCESS_NAMESPACE:
        message = f"{VOCABULARY_FILE} must declare @prefix dmwp: <{PROCESS_NAMESPACE}>."
        raise DmwError(ErrorCode.INTERNAL_ERROR, message)
    versions: list[str] = []
    literal_types: list[str] = []
    declared: set[str] = set()
    marked: dict[str, set[str]] = {mark: set() for mark in _MARKS}
    reserved: dict[str, str] = {}
    development_stages: dict[str, int] = {}
    for triple in parsed.triples:
        subject = triple.subject
        predicate = triple.predicate.value
        object_ = triple.object
        if not isinstance(subject, SyntaxIri):
            continue
        if subject.value == PROCESS_ONTOLOGY:
            if predicate == _VERSION_INFO and isinstance(object_, SyntaxLiteral):
                versions.append(object_.lexical_form)
            elif predicate == _LITERAL_TYPE and isinstance(object_, SyntaxIri):
                literal_types.append(object_.value)
            continue
        if not subject.value.startswith(PROCESS_NAMESPACE):
            continue
        name = subject.value.removeprefix(PROCESS_NAMESPACE)
        if predicate == _RDF_TYPE and isinstance(object_, SyntaxIri):
            declared.add(name)
        elif predicate in _MARKS:
            marked[predicate].add(name)
        elif predicate == f"{PROCESS_NAMESPACE}reservedFor" and isinstance(object_, SyntaxLiteral):
            reserved[name] = object_.lexical_form
        elif predicate == _DEVELOPMENT_STAGE and isinstance(object_, SyntaxLiteral):
            development_stages[name] = int(object_.lexical_form)
    if len(versions) != 1:
        message = f"{VOCABULARY_FILE} must name its release once, with owl:versionInfo."
        raise DmwError(ErrorCode.INTERNAL_ERROR, message)
    return ProcessVocabulary(
        turtle=turtle,
        version=versions[0],
        declared=frozenset(declared),
        abstract=frozenset(marked[_ABSTRACT]),
        deprecated=frozenset(marked[_DEPRECATED]),
        reserved=reserved,
        literal_types=tuple(sorted(literal_types)),
        development_stages=development_stages,
    )


DMWP: Final = process_vocabulary()
PROCESS_VOCABULARY_VERSION: Final = released_ontology("dmw-process").citation
"""The exact file read, as records cite it: `dmw-process 1.2.0-dev+1a51772e41fb`, its version
and its SHA-256's first twelve digits (NFR-16, W-12)."""


def process_vocabulary_schema() -> dict[str, object]:
    """A schema whose constants are the release, the namespace, the terms and the literal
    types."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:dmw:schema:process-vocabulary:2",
        "title": "ProcessVocabulary",
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "version": {"const": DMWP.version},
            "namespace": {"const": PROCESS_NAMESPACE},
            "terms": {"const": sorted(DMWP.declared)},
            "literalTypes": {"const": list(DMWP.literal_types)},
        },
        "required": ["version", "namespace", "terms", "literalTypes"],
    }


def write_process_vocabulary_schema(schema_root: Path) -> Path:
    schema_root.mkdir(parents=True, exist_ok=True)
    path = schema_root / "process-vocabulary.schema.json"
    path.write_bytes(readable_json_bytes(process_vocabulary_schema()))
    return path
