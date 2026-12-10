"""Trusty URIs, module RA (specification version 1): the expected values here are written
out from the specification by hand, never computed by the code under test. All data is
fictional."""

from __future__ import annotations

import base64
import hashlib
from typing import Final

from dmw.data.knowledge.graphs.trusty_uris import artifact_code
from dmw.kernel.rdf import Iri, Literal, Quad

XSD: Final = "http://www.w3.org/2001/XMLSchema#"
GRAPH: Final = Iri(
    "https://dmw.example.invalid/id/datasets/d/nanopubs/TRUSTYARTIFACTCODE/assertion"
)
SUBJECT: Final = Iri("https://dmw.example.invalid/id/entities/ada")
PREDICATE: Final = Iri("https://example.invalid/value")


def test_no_content_hashes_to_the_specifications_empty_file_example() -> None:
    """The specification's module FA example for an empty file, `FA47DEQ…`: RA hashes its
    serialisation the same way, and no quads serialise to nothing."""
    assert artifact_code([]) == "RA47DEQpj8HBSa-_TImW-5JCeuQeRkm5NMpJWZG3hSuFU"


def test_literals_with_one_label_sort_by_language_then_effective_datatype() -> None:
    """Same label: a language-tagged literal has no datatype and comes first; an untagged
    plain literal's datatype is `xsd:string`, so `xsd:integer` comes before it."""
    quads = [
        Quad(SUBJECT, PREDICATE, Literal("1"), GRAPH),
        Quad(SUBJECT, PREDICATE, Literal("1", Iri(f"{XSD}integer")), GRAPH),
        Quad(SUBJECT, PREDICATE, Literal("1", None, "DE"), GRAPH),
    ]
    graph = GRAPH.value.replace("TRUSTYARTIFACTCODE", " ")
    prefix = f"{graph}\n{SUBJECT.value}\n{PREDICATE.value}\n"
    expected = f"{prefix}@de 1\n{prefix}^{XSD}integer 1\n{prefix}^{XSD}string 1\n"
    assert artifact_code(quads) == _code(expected)


def test_iri_objects_come_before_literals_and_labels_before_datatypes() -> None:
    quads = [
        Quad(SUBJECT, PREDICATE, Literal("b", Iri(f"{XSD}integer")), GRAPH),
        Quad(SUBJECT, PREDICATE, Literal("a\\\n"), GRAPH),
        Quad(SUBJECT, PREDICATE, Iri("https://example.invalid/z"), GRAPH),
    ]
    graph = GRAPH.value.replace("TRUSTYARTIFACTCODE", " ")
    prefix = f"{graph}\n{SUBJECT.value}\n{PREDICATE.value}\n"
    expected = (
        f"{prefix}https://example.invalid/z\n"
        f"{prefix}^{XSD}string a\\\\\\n\n"
        f"{prefix}^{XSD}integer b\n"
    )
    assert artifact_code(quads) == _code(expected)


def _code(serialised: str) -> str:
    """The specification's encoding of a serialisation's SHA-256: Base64, URL-safe, the
    two padding zero bits kept as the 43rd character's low bits."""
    digest = hashlib.sha256(serialised.encode("utf-8")).digest()
    return "RA" + base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
