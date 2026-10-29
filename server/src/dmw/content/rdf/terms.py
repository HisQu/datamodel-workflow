"""RDF terms and triples as DMW's own typed values, and their N-Triples text.

Every RDF library sits behind the `RdfSyntax` port; canonical labels, the Turtle writer
and the diff work on these types only (NFR-12). Terms are RDF 1.1: IRIs, blank nodes and
literals. RDF 1.2 triple terms and directional strings are rejected at parsing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

RDF_NAMESPACE: Final = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS_NAMESPACE: Final = "http://www.w3.org/2000/01/rdf-schema#"
OWL_NAMESPACE: Final = "http://www.w3.org/2002/07/owl#"
XSD_NAMESPACE: Final = "http://www.w3.org/2001/XMLSchema#"
SHACL_NAMESPACE: Final = "http://www.w3.org/ns/shacl#"
SKOS_NAMESPACE: Final = "http://www.w3.org/2004/02/skos/core#"
DASH_NAMESPACE: Final = "http://datashapes.org/dash#"
W3C_VOCABULARY_NAMESPACES: Final = (
    RDF_NAMESPACE,
    RDFS_NAMESPACE,
    OWL_NAMESPACE,
    XSD_NAMESPACE,
    SHACL_NAMESPACE,
)
"""The languages' own vocabularies: their terms are never a model's touched terms."""
SHARED_ANNOTATION_NAMESPACES: Final = (SKOS_NAMESPACE,)
"""Annotation vocabularies models share (labels, definitions, examples): a change to a term's
annotation is the term's change, never one of the annotation property itself."""


@dataclass(frozen=True, slots=True)
class Iri:
    value: str

    def is_w3c_vocabulary_term(self) -> bool:
        return self.value.startswith(W3C_VOCABULARY_NAMESPACES)

    def is_domain_term(self) -> bool:
        """A term of the model's domain: neither the languages' nor a shared annotation
        vocabulary's. Only domain terms are a model's touched, changed or used terms."""
        return not self.is_w3c_vocabulary_term() and not self.value.startswith(
            SHARED_ANNOTATION_NAMESPACES
        )


@dataclass(frozen=True, slots=True)
class BlankNode:
    label: str


@dataclass(frozen=True, slots=True)
class Literal:
    """A literal with its exact lexical form. Language strings have datatype
    `rdf:langString` and a language tag; all others have no tag."""

    lexical_form: str
    datatype: Iri
    language: str | None


type Subject = Iri | BlankNode
type Term = Iri | BlankNode | Literal

RDF_TYPE: Final = Iri(f"{RDF_NAMESPACE}type")
RDF_FIRST: Final = Iri(f"{RDF_NAMESPACE}first")
RDF_REST: Final = Iri(f"{RDF_NAMESPACE}rest")
RDF_NIL: Final = Iri(f"{RDF_NAMESPACE}nil")
RDF_LANG_STRING: Final = Iri(f"{RDF_NAMESPACE}langString")
XSD_STRING: Final = Iri(f"{XSD_NAMESPACE}string")


@dataclass(frozen=True, slots=True)
class RdfTriple:
    subject: Subject
    predicate: Iri
    object: Term

    def blank_nodes(self) -> tuple[BlankNode, ...]:
        return tuple(term for term in (self.subject, self.object) if isinstance(term, BlankNode))


type TermSortKey = tuple[int, str, str, str]


def term_sort_key(term: Term) -> TermSortKey:
    """One fixed order of terms: IRIs, then blank nodes, then literals."""
    match term:
        case Iri(value=value):
            return (0, value, "", "")
        case BlankNode(label=label):
            return (1, label, "", "")
        case Literal(lexical_form=lexical_form, datatype=datatype, language=language):
            return (2, lexical_form, datatype.value, language or "")


def triple_sort_key(triple: RdfTriple) -> tuple[TermSortKey, TermSortKey, TermSortKey]:
    return (
        term_sort_key(triple.subject),
        term_sort_key(triple.predicate),
        term_sort_key(triple.object),
    )


_STRING_ESCAPES: Final = {
    '"': '\\"',
    "\\": "\\\\",
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
    "\b": "\\b",
    "\f": "\\f",
}
_DELETE_CHARACTER: Final = "\x7f"
_FIRST_PRINTABLE_CHARACTER: Final = " "


def escaped_string(text: str) -> str:
    """`text` as the inside of a quoted N-Triples or Turtle string."""
    return "".join(_escaped_character(character) for character in text)


def iri_text(iri: Iri) -> str:
    """`<…>`, with characters an IRI reference may not hold written as `\\uXXXX`."""
    return "<" + "".join(_escaped_iri_character(character) for character in iri.value) + ">"


def n_triples_term(term: Term) -> str:
    match term:
        case Iri():
            return iri_text(term)
        case BlankNode(label=label):
            return f"_:{label}"
        case Literal(lexical_form=lexical_form, datatype=datatype, language=language):
            quoted = f'"{escaped_string(lexical_form)}"'
            if language is not None:
                return f"{quoted}@{language}"
            if datatype == XSD_STRING:
                return quoted
            return f"{quoted}^^{iri_text(datatype)}"


def n_triples_line(triple: RdfTriple) -> str:
    """The triple as one N-Triples statement, without the line break."""
    return (
        f"{n_triples_term(triple.subject)} {n_triples_term(triple.predicate)} "
        f"{n_triples_term(triple.object)} ."
    )


def _escaped_character(character: str) -> str:
    escape = _STRING_ESCAPES.get(character)
    if escape is not None:
        return escape
    if character < _FIRST_PRINTABLE_CHARACTER or character == _DELETE_CHARACTER:
        return f"\\u{ord(character):04X}"
    return character


_IRI_FORBIDDEN_CHARACTERS: Final = frozenset('<>"{}|^`\\')


def _escaped_iri_character(character: str) -> str:
    if character <= _FIRST_PRINTABLE_CHARACTER or character in _IRI_FORBIDDEN_CHARACTERS:
        return f"\\u{ord(character):04X}"
    return character
