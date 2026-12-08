"""The `RdfSyntax` port on pyoxigraph (Rust): strict Turtle parsing, RDFC-1.0, and writing
JSON-LD and RDF/XML.

pyoxigraph parses RDF 1.2, so this adapter rejects what DMW's RDF 1.1 terms cannot hold:
triple terms and directional language strings. It never resolves relative IRIs: there is
no base, so they are syntax errors.
"""

from __future__ import annotations

from io import BytesIO
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

import pyoxigraph

from dmw.content.rdf.ports import ParsedTurtle, RdfSerialisation
from dmw.content.rdf.terms import BlankNode, Iri, Literal, RdfTriple
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.rdf.terms import Subject, Term

type _OxigraphSubject = pyoxigraph.NamedNode | pyoxigraph.BlankNode
type _OxigraphTerm = pyoxigraph.NamedNode | pyoxigraph.BlankNode | pyoxigraph.Literal

_FORMATS: Final = MappingProxyType(
    {
        RdfSerialisation.JSON_LD: pyoxigraph.RdfFormat.JSON_LD,
        RdfSerialisation.RDF_XML: pyoxigraph.RdfFormat.RDF_XML,
    }
)

_UNSUPPORTED_TERM_MESSAGE: Final = (
    "RDF 1.2 triple terms are not supported; DMW stores RDF 1.1 graphs."
)


@final
class OxigraphRdfSyntax:
    __slots__ = ()

    def parse_turtle(self, content: bytes, *, maximum_triples: int) -> ParsedTurtle:
        triples: list[RdfTriple] = []
        try:
            parser = pyoxigraph.parse(
                content, pyoxigraph.RdfFormat.TURTLE, without_named_graphs=True
            )
            for quad in parser:
                if len(triples) >= maximum_triples:
                    raise DmwError(
                        ErrorCode.CONTENT_LIMIT_EXCEEDED,
                        f"An RDF item may hold at most {maximum_triples} triples.",
                        details={"setting": "content.maximum_item_triples"},
                    )
                triples.append(
                    RdfTriple(
                        subject=_subject(quad.subject),
                        predicate=Iri(quad.predicate.value),
                        object=_term(quad.object),
                    )
                )
            prefixes = dict(parser.prefixes)
        except (SyntaxError, ValueError) as error:
            raise DmwError(
                ErrorCode.RDF_SYNTAX_INVALID,
                f"The Turtle does not parse: {error}",
                details={"problem": str(error)},
                cause=error,
            ) from error
        return ParsedTurtle(triples=tuple(triples), prefixes=MappingProxyType(prefixes))

    def canonicalise_blank_nodes(self, triples: Sequence[RdfTriple]) -> tuple[RdfTriple, ...]:
        dataset = pyoxigraph.Dataset(
            pyoxigraph.Quad(*_oxigraph_parts(triple)) for triple in triples
        )
        dataset.canonicalize(pyoxigraph.CanonicalizationAlgorithm.RDFC_1_0)
        return tuple(
            RdfTriple(
                subject=_subject(quad.subject),
                predicate=Iri(quad.predicate.value),
                object=_term(quad.object),
            )
            for quad in dataset
        )

    def serialise(
        self,
        triples: Sequence[RdfTriple],
        syntax: RdfSerialisation,
        *,
        prefixes: Mapping[str, str],
    ) -> bytes:
        output = BytesIO()
        pyoxigraph.serialize(
            (pyoxigraph.Triple(*_oxigraph_parts(triple)) for triple in triples),
            output,
            _FORMATS[syntax],
            prefixes=dict(sorted(prefixes.items())),
        )
        return output.getvalue()


def _oxigraph_parts(
    triple: RdfTriple,
) -> tuple[_OxigraphSubject, pyoxigraph.NamedNode, _OxigraphTerm]:
    return (
        _oxigraph_subject(triple.subject),
        pyoxigraph.NamedNode(triple.predicate.value),
        _oxigraph_term(triple.object),
    )


def _subject(node: object) -> Subject:
    if isinstance(node, pyoxigraph.NamedNode):
        return Iri(node.value)
    if isinstance(node, pyoxigraph.BlankNode):
        return BlankNode(node.value)
    raise DmwError(ErrorCode.RDF_SYNTAX_INVALID, _UNSUPPORTED_TERM_MESSAGE)


def _term(node: object) -> Term:
    if isinstance(node, pyoxigraph.Literal):
        if node.direction is not None:
            raise DmwError(
                ErrorCode.RDF_SYNTAX_INVALID,
                "Directional language strings (RDF 1.2) are not supported.",
            )
        return Literal(
            lexical_form=node.value, datatype=Iri(node.datatype.value), language=node.language
        )
    return _subject(node)


def _oxigraph_subject(subject: Subject) -> _OxigraphSubject:
    match subject:
        case Iri(value=value):
            return pyoxigraph.NamedNode(value)
        case BlankNode(label=label):
            return pyoxigraph.BlankNode(label)


def _oxigraph_term(term: Term) -> _OxigraphTerm:
    match term:
        case Literal(lexical_form=lexical_form, datatype=datatype, language=language):
            if language is not None:
                return pyoxigraph.Literal(lexical_form, language=language)
            return pyoxigraph.Literal(lexical_form, datatype=pyoxigraph.NamedNode(datatype.value))
        case Iri() | BlankNode():
            return _oxigraph_subject(term)
