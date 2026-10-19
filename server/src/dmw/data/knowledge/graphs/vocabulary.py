"""The W3C and Dublin Core terms knowledge data uses (K-3, K-5). The core ontology's terms
are not here: they come from the provenance mapping (`mapping.py`), so nothing is fixed to
one project's ontology."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

from dmw.data.knowledge.graphs.rdf import Iri, Literal


class _Namespace:
    __slots__ = ("_base",)

    def __init__(self, base: str) -> None:
        self._base = base

    def __getitem__(self, name: str) -> Iri:
        return Iri(f"{self._base}{name}")


RDF: Final = _Namespace("http://www.w3.org/1999/02/22-rdf-syntax-ns#")
RDFS: Final = _Namespace("http://www.w3.org/2000/01/rdf-schema#")
XSD: Final = _Namespace("http://www.w3.org/2001/XMLSchema#")
PROV: Final = _Namespace("http://www.w3.org/ns/prov#")
OA: Final = _Namespace("http://www.w3.org/ns/oa#")
DCTERMS: Final = _Namespace("http://purl.org/dc/terms/")
DCAT: Final = _Namespace("http://www.w3.org/ns/dcat#")

RDF_TYPE: Final = RDF["type"]
XSD_DATE_TIME: Final = XSD["dateTime"]
XSD_NON_NEGATIVE_INTEGER: Final = XSD["nonNegativeInteger"]


def date_time_literal(value: datetime) -> Literal:
    """An `xsd:dateTime` in UTC with milliseconds, the precision MongoDB keeps, so a time
    read back from a record gives the same literal as the time it was recorded with."""
    utc = value.astimezone(UTC)
    milliseconds = utc.microsecond // 1000
    return Literal(f"{utc:%Y-%m-%dT%H:%M:%S}.{milliseconds:03d}Z", XSD_DATE_TIME)
