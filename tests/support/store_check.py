"""Validation inputs for store-check tests: a person, its shapes and competency queries."""

from datamodel_workflow.rdf.graphs import RdfInput
from datamodel_workflow.validation.identity import digest
from datamodel_workflow.validation.models import CompetencyQuestion, ValidationInput

OWL_CLASS = "<http://www.w3.org/2002/07/owl#Class>"


def rdf(path, text):
    content = text.encode()
    return RdfInput(path, content, digest(content))


def value(*queries, data="<urn:one> a <urn:Person> .", schema=None):
    return ValidationInput(
        "a" * 64,
        (rdf("core.ttl", schema or f"<urn:Person> a {OWL_CLASS} ."),),
        rdf("sample.ttl", data),
        rdf(
            "shapes.ttl",
            "@prefix sh: <http://www.w3.org/ns/shacl#> . <urn:shape> a sh:NodeShape;"
            " sh:targetClass <urn:Person>; sh:class <urn:Person> .",
        ),
        tuple(queries),
    )


def cq(identity, query, expected):
    return CompetencyQuestion(
        identity,
        "question",
        "fixture",
        "v1",
        "core",
        "document",
        query,
        expected=expected,
    )


def local(function, args, **options):
    """Runs local work, but never a check the selected store must answer."""
    assert function.__name__ not in {"_validate_shacl_graphs", "_evaluate_query"}, (
        "local evaluation would duplicate selected store execution"
    )
    return function(*args, **(options.get("kwargs") or {}))
