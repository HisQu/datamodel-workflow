"""Trusty URIs, module RA (Kuhn and Dumontier; specification version 1, section "Module RA"):
an IRI that ends in a hash of the RDF quads it names, so the IRI itself verifies the
content. Pure.

DMW writes a set of quads under a placeholder IRI part, hashes them with that part read as
one space (the specification's preprocessing of a self-reference), and then puts the
artifact code `RA…` where the placeholder was. A checker finds the code in the IRIs,
reads it as a space again and gets the same hash. DMW's graphs have no blank nodes.
"""

from __future__ import annotations

import base64
import hashlib
import re
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import Iri, Literal, Quad

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.rdf import Term

PLACEHOLDER: Final = "TRUSTYARTIFACTCODE"
"""Stands for the artifact code until it is known; never part of what DMW otherwise writes."""
MODULE: Final = "RA"
ARTIFACT_CODE: Final = re.compile(r"RA[A-Za-z0-9_-]{43}")
"""An RA artifact code: the module and 43 Base64 characters of the hash."""
_XSD_STRING: Final = "http://www.w3.org/2001/XMLSchema#string"


def artifact_code(quads: Sequence[Quad]) -> str:
    """The RA artifact code of `quads`, written with `PLACEHOLDER` for the code itself."""
    lines: list[str] = []
    for quad in sorted(set(quads), key=_order):
        lines.extend(
            (
                _iri(quad.graph),
                _iri(quad.subject),
                _iri(quad.predicate),
                _object(quad.object),
            )
        )
    text = "".join(f"{line}\n" for line in lines)
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    # 256 bits and two zero bits are 43 Base64 characters, URL-safe, unpadded.
    return MODULE + base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def with_code(quads: Sequence[Quad], code: str) -> list[Quad]:
    """`quads` with the artifact code where they hold the placeholder."""
    return [
        Quad(
            _coded(q.subject, code),
            _coded(q.predicate, code),
            _object_coded(q, code),
            _coded(q.graph, code),
        )
        for q in quads
    ]


def made_trusty(quads: Sequence[Quad], resource: Iri) -> tuple[str, list[Quad]]:
    """The artifact code of `quads` and the quads with it in place. `resource` is the IRI
    being made trusty, ending in the placeholder; any other IRI holding the placeholder is
    refused, since its text would turn into the code."""
    if not resource.value.endswith(PLACEHOLDER):
        raise _placeholder_elsewhere(resource)
    for quad in quads:
        for term in (quad.subject, quad.predicate, quad.object, quad.graph):
            if (
                isinstance(term, Iri)
                and PLACEHOLDER in term.value
                and not term.value.startswith(resource.value)
            ):
                raise _placeholder_elsewhere(term)
    code = artifact_code(quads)
    return code, with_code(quads, code)


def _order(quad: Quad) -> tuple[str, str, str, int, str, str, str]:
    """The specification's order: graph, subject, predicate; IRI objects before literals;
    then the IRI or literal label, then the datatype, then the language. As RDF 1.1 and the
    reference comparator (trustyuri-java `StatementComparator`) read them, a literal without
    a language has a datatype, `xsd:string` if none is written, and a language-tagged one has
    none, so it comes first; languages compare in lower case."""
    graph, subject, predicate = _iri(quad.graph), _iri(quad.subject), _iri(quad.predicate)
    match quad.object:
        case Iri():
            return (graph, subject, predicate, 0, _iri(quad.object), "", "")
        case Literal(lexical=lexical, datatype=datatype, language=language):
            if language is not None:
                return (graph, subject, predicate, 1, lexical, "", language.lower())
            effective = datatype.value if datatype is not None else _XSD_STRING
            return (graph, subject, predicate, 1, lexical, f" {effective}", "")


def _iri(iri: Iri) -> str:
    return iri.value.replace(PLACEHOLDER, " ")


def _object(term: Term) -> str:
    match term:
        case Iri():
            return _iri(term)
        case Literal(lexical=lexical, datatype=datatype, language=language):
            escaped = lexical.replace("\\", "\\\\").replace("\n", "\\n")
            if language is not None:
                return f"@{language.lower()} {escaped}"
            return f"^{datatype.value if datatype is not None else _XSD_STRING} {escaped}"


def _coded(iri: Iri, code: str) -> Iri:
    return Iri(iri.value.replace(PLACEHOLDER, code)) if PLACEHOLDER in iri.value else iri


def _object_coded(quad: Quad, code: str) -> Iri | Literal:
    return _coded(quad.object, code) if isinstance(quad.object, Iri) else quad.object


def _placeholder_elsewhere(iri: Iri) -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        "An IRI outside the resource being made trusty holds the placeholder of its code.",
        details={"field": "quads", "iri": iri.value},
    )
