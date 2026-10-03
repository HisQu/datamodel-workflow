"""Validation inputs for store-check tests: a person, its shapes and competency queries."""

from dataclasses import replace

from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.datamodel.validation.store_execution import (
    StoreCapabilities,
    StoreReply,
    StoreSelection,
)
from datamodel_workflow.rdf.graphs import RdfInput
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ValidationInput,
)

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


def reply(request, **changes):
    fields = dict(
        operation=request.operation,
        request_sha256=request.request_sha256,
        scope=request.scope,
        build_id=request.build_id,
        semantics_id=request.semantics_id,
        profile=request.profile,
        input_hashes=dict(request.input_hashes),
        effective_limits=request.limits,
        terminal_status="completed",
        complete=True,
    )
    if request.operation == "shacl":
        fields.update(
            shacl_conforms=True, shacl_applicable=True, shacl_meta_validated=True
        )
    elif request.operation == "query":
        if request.active.query.text.startswith("SELECT"):
            fields["observed_rows"] = ()
        else:
            fields["observed_ask"] = False
    else:
        fields["logical_consistent"] = True
    return StoreReply(**fields).model_copy(update=changes)


def selection(execute, **changes):
    base = StoreSelection(
        StoreCapabilities(
            operations=frozenset({"query", "shacl", "reasoning"}),
            profiles=frozenset({"fixture-profile"}),
            semantics=frozenset({"fixture-semantics"}),
            build_id="fixture-build-v1",
        ),
        ThreadScope(project_id="one", owner_id="alice"),
        "fixture-profile",
        "fixture-semantics",
        execute,
    )
    return replace(base, **changes)
