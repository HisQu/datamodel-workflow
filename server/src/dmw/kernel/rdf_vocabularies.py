"""The standard vocabularies DMW writes: W3C, Dublin Core, DCAT, P-Plan, wfdesc and
schema.org (knowledge-data.md K-3, K-5, process-governance.md PG-1). The core ontology's
terms are not here: they come from the provenance mapping, so nothing is fixed to one
project's ontology."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

from dmw.kernel.rdf import Iri, Literal


class Namespace:
    __slots__ = ("_base",)

    def __init__(self, base: str) -> None:
        self._base = base

    def __getitem__(self, name: str) -> Iri:
        return Iri(f"{self._base}{name}")


RDF: Final = Namespace("http://www.w3.org/1999/02/22-rdf-syntax-ns#")
RDFS: Final = Namespace("http://www.w3.org/2000/01/rdf-schema#")
XSD: Final = Namespace("http://www.w3.org/2001/XMLSchema#")
PROV: Final = Namespace("http://www.w3.org/ns/prov#")
OA: Final = Namespace("http://www.w3.org/ns/oa#")
DCTERMS: Final = Namespace("http://purl.org/dc/terms/")
DCAT: Final = Namespace("http://www.w3.org/ns/dcat#")
OWL: Final = Namespace("http://www.w3.org/2002/07/owl#")
P_PLAN: Final = Namespace("http://purl.org/net/p-plan#")
WFDESC: Final = Namespace("http://purl.org/wf4ever/wfdesc#")
SCHEMA: Final = Namespace("https://schema.org/")
PAV: Final = Namespace("http://purl.org/pav/")
SH: Final = Namespace("http://www.w3.org/ns/shacl#")
SPDX: Final = Namespace("http://spdx.org/rdf/terms#")
"""SPDX's RDF terms, which DCAT 3 reuses for a distribution's checksum."""
NP: Final = Namespace("http://www.nanopub.org/nschema#")
"""The nanopublication schema: the four graphs of a nanopublication."""
NPX: Final = Namespace("http://purl.org/nanopub/x/")
"""The nanopublication extension terms: indexes and supersession."""

RDF_TYPE: Final = RDF["type"]
RDF_JSON: Final = RDF["JSON"]
XSD_DATE_TIME: Final = XSD["dateTime"]
XSD_NON_NEGATIVE_INTEGER: Final = XSD["nonNegativeInteger"]
XSD_BOOLEAN: Final = XSD["boolean"]
XSD_INTEGER: Final = XSD["integer"]


def date_time_literal(value: datetime) -> Literal:
    """An `xsd:dateTime` in UTC with milliseconds, the precision MongoDB keeps, so a time
    read back from a record gives the same literal as the time it was recorded with."""
    utc = value.astimezone(UTC)
    milliseconds = utc.microsecond // 1000
    return Literal(f"{utc:%Y-%m-%dT%H:%M:%S}.{milliseconds:03d}Z", XSD_DATE_TIME)
