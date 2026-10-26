"""Edge-case queries for the one SPARQL guard (`dmw.data.sparql_guard`).

Every caller of the guard is tested against this one table, so a caller that grows a
guard of its own fails here. Each query is valid SPARQL, so the queries the guard lets
through also run.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

ENDPOINT: Final = "http://fictional.invalid/sparql"


@dataclass(frozen=True, slots=True)
class GuardCase:
    name: str
    query: str
    refused: bool


_PATTERN: Final = "{ ?s ?p ?o }"

GUARD_CASES: Final = (
    GuardCase("SERVICE", f"SELECT * WHERE {{ SERVICE <{ENDPOINT}> {_PATTERN} }}", refused=True),
    GuardCase("lower case", f"select * where {{ service <{ENDPOINT}> {_PATTERN} }}", refused=True),
    GuardCase(
        "mixed case and SILENT",
        f"SELECT * WHERE {{ SeRvIcE SILENT <{ENDPOINT}> {_PATTERN} }}",
        refused=True,
    ),
    GuardCase(
        "endpoint in a variable",
        f"SELECT * WHERE {{ BIND(<{ENDPOINT}> AS ?endpoint) SERVICE ?endpoint {_PATTERN} }}",
        refused=True,
    ),
    GuardCase("no spaces", f"SELECT * WHERE {{SERVICE<{ENDPOINT}>{_PATTERN}}}", refused=True),
    GuardCase(
        "after a string ending in an escaped backslash",
        f'SELECT * WHERE {{ ?s ?p "a\\\\" . SERVICE <{ENDPOINT}> {_PATTERN} }}',
        refused=True,
    ),
    GuardCase(
        "\\u escape", f"SELECT * WHERE {{ \\u0053ERVICE <{ENDPOINT}> {_PATTERN} }}", refused=True
    ),
    GuardCase(
        "\\U escape",
        f"SELECT * WHERE {{ \\U00000053ERVICE <{ENDPOINT}> {_PATTERN} }}",
        refused=True,
    ),
    GuardCase("escape in another keyword", f"\\u0053ELECT * WHERE {_PATTERN}", refused=True),
    GuardCase(
        "escape in the endpoint IRI",
        f"SELECT * WHERE {{ SERVICE <{ENDPOINT[:-6]}\\u0073parql> {_PATTERN} }}",
        refused=True,
    ),
    GuardCase(
        "after a comment ended by a carriage return",
        f"SELECT * WHERE {{ # x\r SERVICE SILENT <{ENDPOINT}> {_PATTERN} }}",
        refused=True,
    ),
    GuardCase(
        "after an escaped # in a prefixed name",
        f"PREFIX ex: <urn:fictional:> SELECT * WHERE {{ VALUES ?x {{ ex:\\# }} "
        f"SERVICE SILENT <{ENDPOINT}> {_PATTERN} }}",
        refused=True,
    ),
    GuardCase(
        "escaped characters in a prefixed name",
        "PREFIX ex: <urn:fictional:> SELECT ?s WHERE { ?s ex:a\\#\\'b ?o }",
        refused=False,
    ),
    GuardCase("in a string", 'SELECT ?s WHERE { ?s ?p "customer service" }', refused=False),
    GuardCase(
        "in a long string",
        f"SELECT ?s WHERE {{ ?s ?p '''SERVICE <{ENDPOINT}>\n{_PATTERN}''' }}",
        refused=False,
    ),
    GuardCase(
        "after an escaped quote in a string",
        f'SELECT ?s WHERE {{ ?s ?p "a\\" SERVICE <{ENDPOINT}> {_PATTERN} \\"" }}',
        refused=False,
    ),
    GuardCase(
        "after a \\u-escaped quote in a string",
        f'SELECT ?s WHERE {{ ?s ?p "a\\u0022 SERVICE <{ENDPOINT}> {_PATTERN} \\u0022" }}',
        refused=False,
    ),
    GuardCase("in a comment", "SELECT ?s WHERE { ?s ?p ?o } # no service here", refused=False),
    GuardCase("in an IRI", "SELECT ?s WHERE { ?s <http://example.org/SERVICE> ?o }", refused=False),
    GuardCase(
        "as a prefixed name",
        "PREFIX service: <urn:fictional:> SELECT ?s WHERE { ?s service:SERVICE ?o }",
        refused=False,
    ),
    GuardCase("as a variable", "SELECT ?service WHERE { ?service ?p $SERVICE }", refused=False),
    GuardCase("as a language tag", 'SELECT ?s WHERE { ?s ?p "x"@service }', refused=False),
)
