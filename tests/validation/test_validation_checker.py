"""CQ answers, SHACL constraints and exact snapshot validation."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import json
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError
from pyshacl.errors import ValidationFailure
from rdflib import Graph

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ContentInput,
    ExpectedAnswer,
    RdfInput,
    RdfTerm,
    RegressionFixture,
    ValidationInput,
    ValidationPolicy,
)
from datamodel_workflow.datamodel.validation.derive import derive_shape_suggestions
from datamodel_workflow.datamodel.validation.checker import run_check
import datamodel_workflow.datamodel.validation.checker as checker
import datamodel_workflow.datamodel.validation.identity as identity
import datamodel_workflow.datamodel.validation.shacl as shacl
from datamodel_workflow.datamodel.validation.cq import compare_answer
from datamodel_workflow.datamodel.validation.identity import digest

EX = "https://example.test/"
TBOX = f"""
@prefix ex: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Person a owl:Class .
ex:name a owl:DatatypeProperty ; rdfs:domain ex:Person .
ex:friend a owl:ObjectProperty .
"""
ABOX = f"""
@prefix ex: <{EX}> .
ex:alice a ex:Person ; ex:name "Alice" .
"""
SHAPES = f"""
@prefix ex: <{EX}> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;
  sh:property [ sh:path ex:name ; sh:minCount 1 ] .
"""


def _rdf(path: str, content: str) -> RdfInput:
    data = content.encode("utf-8")
    return RdfInput(path, data, digest(data))


def _cq(cq_id: str, query: str, expected: ExpectedAnswer | None) -> CompetencyQuestion:
    return CompetencyQuestion(
        cq_id,
        "synthetic question",
        "thread:item-1",
        "draft:1",
        "core",
        "document",
        query,
        expected=expected,
    )


def _input(
    *cqs: CompetencyQuestion,
    abox: str = ABOX,
    shapes: str | None = SHAPES,
    policy: ValidationPolicy | None = None,
) -> ValidationInput:
    return ValidationInput(
        "a" * 64,
        (_rdf("core.ttl", TBOX),),
        _rdf("example.ttl", abox),
        _rdf("shapes.ttl", shapes) if shapes is not None else None,
        cqs,
        policy or ValidationPolicy(),
        (EX + "Person", EX + "name", EX + "friend"),
        {EX + "friend": "intentionally unconstrained in this fixture"},
    )


def test_direct_checker_rejects_malformed_cq_before_evaluation() -> None:
    cq = _cq(
        "known", f"ASK {{ ?s a <{EX}Person> }}", ExpectedAnswer("review:1", ask=True)
    )
    with pytest.raises(ValidationError) as rejected:
        run_check(_input(replace(cq, ordered="false")), bounded_executor=run_bounded)
    assert [(error["type"], error["loc"]) for error in rejected.value.errors()] == [
        ("bool_type", (0, "ordered"))
    ]
    assert cq.ordered is False


def test_candidate_shape_union_is_checked_once_before_other_graphs() -> None:
    value = replace(
        _input(), candidate_shape_modules=(_rdf("source-shapes.ttl", SHAPES),)
    )
    assert (
        run_check(value, bounded_executor=run_bounded).shape_syntax.status == "passed"
    )
    different = replace(
        value,
        shapes=_rdf(
            "shapes.ttl",
            SHAPES + "\n<https://example.test/extra> a <https://example.test/Extra> .",
        ),
    )
    report = run_check(different, bounded_executor=run_bounded)
    assert report.shape_syntax.status == "failed"
    assert "combined SHACL differs" in report.shape_syntax.detail
    assert report.blocking
    absent = run_check(replace(value, shapes=None), bounded_executor=run_bounded)
    assert absent.shape_syntax.status == "failed"
    assert "absent" in absent.shape_syntax.detail
    assert absent.blocking


def test_candidate_shape_union_obeys_triple_limit_and_actual_timeout() -> None:
    value = replace(
        _input(), candidate_shape_modules=(_rdf("source-shapes.ttl", SHAPES),)
    )
    limited = run_check(
        replace(
            value,
            policy=ValidationPolicy(max_triples=1),
        ),
        bounded_executor=run_bounded,
    )
    assert limited.shape_syntax.status == "failed"
    assert "exceeds 1 triples" in limited.shape_syntax.detail
    timed_out = run_check(
        replace(
            value,
            policy=ValidationPolicy(max_seconds=0.001),
        ),
        bounded_executor=run_bounded,
    )
    assert timed_out.shape_syntax.status == "failed"
    assert "exceeded 0.001 seconds" in timed_out.shape_syntax.detail


def test_candidate_shape_union_timeout_fails_closed_before_graph_loading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = replace(
        _input(), candidate_shape_modules=(_rdf("source-shapes.ttl", SHAPES),)
    )

    def timeout(*_args: object, **_kwargs: object) -> object:
        raise TimeoutError("candidate SHACL source union exceeded 30 seconds")

    monkeypatch.setattr(
        checker,
        "load_graphs",
        lambda _value: pytest.fail("loaded graphs before bounded proof"),
    )
    report = run_check(value, bounded_executor=timeout)
    assert report.shape_syntax.status == "failed"
    assert "exceeded 30 seconds" in report.shape_syntax.detail
    assert report.blocking


def test_ask_false_and_explicit_empty_select_pass_without_invented_domain_requirement():
    ask = _cq(
        "ask-false",
        f"ASK {{ ?s <{EX}friend> ?o }}",
        ExpectedAnswer("review:1", ask=False),
    )
    select = _cq(
        "empty",
        f"SELECT ?o WHERE {{ ?s <{EX}friend> ?o }}",
        ExpectedAnswer("review:1", rows=()),
    )
    report = run_check(_input(ask, select), bounded_executor=run_bounded)
    assert not report.blocking
    assert report.shacl.status == "passed"
    assert [result.comparison.status for result in report.cqs] == ["passed", "passed"]
    assert report.cqs[0].observed_ask is False
    assert report.cqs[1].observed_rows == ()


def test_wrong_nonempty_answer_fails_and_unreviewed_is_unassessed():
    query = f"SELECT ?name WHERE {{ ?s <{EX}name> ?name }}"
    wrong = _cq("wrong", query, ExpectedAnswer("review:1", rows=()))
    proposal = _cq("proposal", query, None)
    report = run_check(_input(wrong, proposal), bounded_executor=run_bounded)
    assert report.cqs[0].comparison.status == "failed"
    assert report.cqs[1].execution.status == "passed"
    assert report.cqs[1].comparison.status == "skipped"
    assert report.cqs[1].observed_rows == ({"name": RdfTerm("literal", "Alice")},)
    assert run_check(
        _input(proposal, policy=ValidationPolicy(require_reviewed=True)),
        bounded_executor=run_bounded,
    ).blocking


def test_current_sample_reviews_replace_base_answers_but_not_regression_answers():
    ask = _cq(
        "has-person", f"ASK {{ ?s a <{EX}Person> }}", ExpectedAnswer("base:1", ask=True)
    )
    select = _cq(
        "names",
        f"SELECT ?name WHERE {{ ?s <{EX}name> ?name }}",
        ExpectedAnswer("base:1", rows=({"name": RdfTerm("literal", "Alice")},)),
    )
    outside = replace(_cq("corpus", "ASK { ?s ?p ?o }", None), scope="corpus")
    inapplicable = replace(
        _cq("retired", "ASK { ?s ?p ?o }", None),
        not_applicable_reason="sample no longer has this category",
        applicability_review_revision="scope:1",
    )
    fixture = RegressionFixture(
        "base-example",
        _rdf("base-example.ttl", ABOX),
        "fixture:1",
        {
            "has-person": ExpectedAnswer("base:1", ask=True),
            "names": ExpectedAnswer(
                "base:1", rows=({"name": RdfTerm("literal", "Alice")},)
            ),
        },
    )
    value = replace(
        _input(ask, select, outside, inapplicable, abox=f"@prefix ex: <{EX}> .\n"),
        accepted_examples=(fixture,),
    )
    reviews = {
        "has-person": ExpectedAnswer("current:1", ask=False),
        "names": ExpectedAnswer("current:1", rows=()),
    }
    correct = replace(value, current_sample_expectations=reviews)
    report = run_check(correct, bounded_executor=run_bounded)
    assert report.catalogue.status == "passed"
    assert [cq.comparison.status for cq in report.cqs] == [
        "passed",
        "passed",
        "skipped",
        "skipped",
    ]
    assert [cq.comparison.status for cq in report.regressions[0].cqs] == [
        "passed",
        "passed",
    ]
    assert value.current_sample_expectations is None
    assert "current_sample_expectations" not in TypeAdapter(
        ValidationInput
    ).dump_python(value)
    assert (
        report.report_sha256
        != run_check(value, bounded_executor=run_bounded).report_sha256
    )
    assert (
        identity.report_identity(correct)[0]
        != identity.report_identity(
            replace(
                correct,
                current_sample_expectations={
                    **reviews,
                    "has-person": ExpectedAnswer("current:2", ask=False),
                },
            )
        )[0]
    )

    wrong = run_check(
        replace(
            correct,
            current_sample_expectations={
                "has-person": ExpectedAnswer("current:1", ask=True),
                "names": ExpectedAnswer(
                    "current:1", rows=({"name": RdfTerm("literal", "Alice")},)
                ),
            },
        ),
        bounded_executor=run_bounded,
    )
    assert [cq.comparison.status for cq in wrong.cqs[:2]] == ["failed", "failed"]
    missing = run_check(
        replace(
            correct,
            current_sample_expectations={
                "has-person": ExpectedAnswer("current:1", ask=False),
            },
        ),
        bounded_executor=run_bounded,
    )
    assert missing.catalogue.status == "passed"
    assert missing.cqs[1].comparison.status == "skipped"
    assert not missing.blocking
    extra = run_check(
        replace(
            correct,
            current_sample_expectations={
                **reviews,
                "retired": ExpectedAnswer("current:1", ask=False),
            },
        ),
        bounded_executor=run_bounded,
    )
    assert extra.catalogue.status == "failed"


def test_reviewed_string_answer_accepts_explicit_xsd_string_only():
    query = f"SELECT ?name WHERE {{ ?s <{EX}name> ?name }}"
    typed = RdfTerm(
        "literal", "Alice", datatype="http://www.w3.org/2001/XMLSchema#string"
    )
    expected = _cq("name", query, ExpectedAnswer("review:1", rows=({"name": typed},)))
    report = run_check(_input(expected), bounded_executor=run_bounded)
    assert report.cqs[0].comparison.status == "passed"
    assert report.cqs[0].observed_rows == ({"name": RdfTerm("literal", "Alice")},)
    assert expected.expected.rows == ({"name": typed},)
    plain_expected = replace(
        expected,
        expected=ExpectedAnswer(
            "review:1",
            rows=({"name": RdfTerm("literal", "Alice")},),
        ),
    )
    assert compare_answer(plain_expected, None, ({"name": typed},)).status == "passed"

    for distinct in (
        RdfTerm("literal", "Alice", language="en"),
        RdfTerm("literal", "Alice", datatype="http://www.w3.org/2001/XMLSchema#token"),
        RdfTerm("literal", "alice"),
    ):
        changed = replace(
            expected,
            expected=ExpectedAnswer(
                "review:1",
                rows=({"name": distinct},),
            ),
        )
        assert (
            run_check(_input(changed), bounded_executor=run_bounded)
            .cqs[0]
            .comparison.status
            == "failed"
        )


def test_document_does_not_execute_corpus_cq_or_claim_a_negative():
    corpus = replace(_cq("corpus", "ASK { ?s ?p ?o }", None), scope="corpus")
    report = run_check(_input(corpus), bounded_executor=run_bounded)
    assert report.cqs[0].execution.status == "skipped"
    assert report.cqs[0].observed_ask is None


def test_forbidden_query_and_dangling_schema_reference_fail():
    remote = _cq("remote", f"ASK {{ SERVICE <{EX}endpoint> {{ ?s ?p ?o }} }}", None)
    missing = _cq("missing", f"ASK {{ ?s <{EX}renamed> ?o }}", None)
    report = run_check(_input(remote, missing), bounded_executor=run_bounded)
    assert report.cqs[0].execution.status == "failed"
    assert "forbidden" in report.cqs[0].execution.detail
    assert report.vocabulary.status == "failed"
    assert EX + "renamed" in report.vocabulary.issues
    path_query = _cq("path", f"ASK {{ ?s <{EX}friend>/<{EX}renamed> ?o }}", None)
    path_report = run_check(_input(path_query), bounded_executor=run_bounded)
    assert path_report.vocabulary.status == "failed"
    assert EX + "renamed" in path_report.vocabulary.issues
    update = _cq("update", f"DELETE WHERE {{ ?s <{EX}friend> ?o }}", None)
    assert (
        run_check(_input(update), bounded_executor=run_bounded).cqs[0].execution.status
        == "failed"
    )


@pytest.mark.parametrize("query", ["NOT SPARQL", "SELECT ?s WHERE { ?s ?p }"])
def test_malformed_query_returns_feedback_through_sandbox(query: str) -> None:
    report = run_check(
        _input(_cq("malformed", query, None)), bounded_executor=run_bounded
    )
    assert report.cqs[0].execution.status == "failed"
    assert report.cqs[0].execution.detail == "ValueError: invalid SPARQL query syntax"
    assert report.cqs[0].comparison.status == "skipped"
    assert report.blocking
    valid = run_check(
        _input(_cq("valid", "ASK { ?s ?p ?o }", None)), bounded_executor=run_bounded
    )
    assert valid.cqs[0].execution.status == "passed"


@pytest.mark.parametrize("adapter", ["parseQuery", "translateQuery"])
def test_query_parser_runtime_fault_is_not_correction_feedback(
    monkeypatch, adapter: str
) -> None:
    import datamodel_workflow.datamodel.validation.cq as cq

    def fault(_query: str) -> None:
        raise RuntimeError("implementation fault")

    monkeypatch.setattr(cq, adapter, fault)
    with pytest.raises(RuntimeError, match=r"^implementation fault$"):
        cq.readonly_query_details("ASK { ?s ?p ?o }")


def test_undeclared_query_prefix_returns_feedback_without_hiding_translation_faults() -> (
    None
):
    query = "ASK { ?s missing:friend ?o }"
    report = run_check(
        _input(_cq("missing-prefix", query, None)), bounded_executor=run_bounded
    )
    assert report.cqs[0].execution.status == "failed"
    assert (
        report.cqs[0].execution.detail
        == "ValueError: undeclared SPARQL prefix: missing"
    )
    corrected = f"PREFIX missing: <{EX}> {query}"
    assert (
        run_check(
            _input(_cq("declared", corrected, None)), bounded_executor=run_bounded
        )
        .cqs[0]
        .execution.status
        == "passed"
    )
    builtin = "ASK { ?s rdf:type ?o }"
    assert (
        run_check(_input(_cq("builtin", builtin, None)), bounded_executor=run_bounded)
        .cqs[0]
        .execution.status
        == "passed"
    )
    default_prefix = f"PREFIX : <{EX}> ASK {{ ?s :friend ?o }}"
    assert (
        run_check(
            _input(_cq("default", default_prefix, None)), bounded_executor=run_bounded
        )
        .cqs[0]
        .execution.status
        == "passed"
    )


def test_rdf_parser_runtime_fault_is_not_correction_feedback(monkeypatch) -> None:
    from datamodel_workflow.rdf.graphs import parse_rdf

    def fault(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("implementation fault")

    monkeypatch.setattr(Graph, "parse", fault)
    with pytest.raises(RuntimeError, match=r"^implementation fault$"):
        parse_rdf(_rdf("source.ttl", TBOX), 100)


@pytest.mark.parametrize(
    "format, content",
    [("turtle", b"not Turtle!!!"), ("nt", b"not N-Triples"), ("turtle", b"\xff")],
)
def test_known_rdf_syntax_failures_stay_parser_errors(
    format: str, content: bytes
) -> None:
    from datamodel_workflow.rdf.graphs import RdfParseError, parse_rdf

    with pytest.raises(RdfParseError, match=r"^invalid RDF in source"):
        parse_rdf(RdfInput("source", content, digest(content), format), 100)


def test_abox_schema_positions_are_checked_but_new_individuals_are_allowed():
    valid = run_check(
        _input(
            abox=ABOX
            + f"\n<https://people.test/new> <{EX}friend> <https://people.test/other> ."
        ),
        bounded_executor=run_bounded,
    )
    assert valid.vocabulary.status == "passed"
    assert valid.tool_versions["checker"] == "wp10-checker-8"

    unknown_predicate = run_check(
        _input(abox=ABOX + "\nex:alice ex:invented <https://people.test/new> ."),
        bounded_executor=run_bounded,
    )
    assert unknown_predicate.vocabulary.status == "failed"
    assert EX + "invented" in unknown_predicate.vocabulary.issues
    unknown_class = run_check(
        _input(abox=ABOX + "\nex:alice a ex:InventedClass ."),
        bounded_executor=run_bounded,
    )
    assert unknown_class.vocabulary.status == "failed"
    assert EX + "InventedClass" in unknown_class.vocabulary.issues


def test_named_tbox_links_and_schema_lists_require_declarations():
    links = (
        "ex:Person rdfs:subClassOf ex:Missing .",
        "ex:friend rdfs:subPropertyOf ex:Missing .",
        "ex:friend rdfs:domain ex:Missing .",
        "ex:friend rdfs:range ex:Missing .",
        "ex:Person owl:equivalentClass ex:Missing .",
        (
            "ex:Person rdfs:subClassOf [ a owl:Restriction ;"
            " owl:onProperty ex:Missing ; owl:someValuesFrom ex:Person ] ."
        ),
        "ex:Person owl:unionOf (ex:Person ex:Missing) .",
        "ex:Person owl:hasKey (ex:Missing) .",
    )
    for statement in links:
        report = run_check(
            replace(
                _input(),
                modules=(_rdf("core.ttl", TBOX + "\n" + statement),),
            ),
            bounded_executor=run_bounded,
        )
        assert report.vocabulary.status == "failed", statement
        assert EX + "Missing" in report.vocabulary.issues, statement


def test_owl_individual_enumerations_and_annotation_values_are_not_schema_refs():
    annotations = (
        "ex:Person owl:oneOf (ex:UndeclaredIndividual) ;"
        " rdfs:seeAlso <https://archive.test/source>;"
        ' rdfs:label "Person" .\n'
        "ex:Person rdfs:subClassOf [ a owl:Restriction ;"
        " owl:onProperty ex:friend ; owl:hasValue ex:UndeclaredIndividual ] ."
    )
    report = run_check(
        replace(
            _input(),
            modules=(_rdf("core.ttl", TBOX + "\n" + annotations),),
        ),
        bounded_executor=run_bounded,
    )
    assert report.vocabulary.status == "passed"


def test_accepted_regression_abox_cannot_hide_undeclared_schema_terms():
    fixture = RegressionFixture(
        "accepted-unknown",
        _rdf("accepted-unknown.ttl", ABOX + "\nex:alice ex:invented ex:bob ."),
        "review:1",
    )
    report = run_check(
        replace(_input(), accepted_examples=(fixture,)), bounded_executor=run_bounded
    )
    assert report.vocabulary.status == "failed"
    assert EX + "invented" in report.vocabulary.issues
    assert report.blocking


def test_query_execution_is_killed_at_the_policy_deadline():
    cq = _cq("bounded", f"ASK {{ ?s <{EX}friend> ?o }}", None)
    report = run_check(
        _input(cq, policy=ValidationPolicy(max_seconds=0.001)),
        bounded_executor=run_bounded,
    )
    assert report.cqs[0].execution.status == "failed"
    assert "exceeded" in report.cqs[0].execution.detail


def test_malformed_shapes_and_missing_required_shapes_are_not_success():
    malformed = run_check(_input(shapes="not Turtle!!!"), bounded_executor=run_bounded)
    assert malformed.syntax.status == "failed"
    missing = run_check(
        _input(shapes=None, policy=ValidationPolicy(require_shapes=True)),
        bounded_executor=run_bounded,
    )
    assert missing.shacl.status == "failed"
    ill_typed = run_check(
        _input(shapes=SHAPES.replace("sh:minCount 1", 'sh:minCount "oops"')),
        bounded_executor=run_bounded,
    )
    assert ill_typed.shape_syntax.status == "failed"


@pytest.mark.parametrize(
    "constraint",
    [
        'sh:path <urn:p>; sh:minCount "bad"',
        "sh:path <urn:p>; sh:nodeKind <urn:Bad>",
        "sh:minCount 1",
    ],
)
def test_invalid_property_shape_returns_feedback_through_sandbox(
    constraint: str,
) -> None:
    shapes = (
        "@prefix sh: <http://www.w3.org/ns/shacl#> . "
        f"<urn:S> a sh:PropertyShape; sh:targetNode <urn:x>; {constraint} ."
    )
    report = run_check(_input(shapes=shapes), bounded_executor=run_bounded)
    assert report.shape_syntax.status == "failed"
    assert report.shape_syntax.detail.startswith("ValueError: invalid SHACL graph:")
    assert report.shacl.status == "skipped"
    assert report.blocking
    assert (
        run_check(_input(), bounded_executor=run_bounded).shape_syntax.status
        == "passed"
    )


def test_shacl_runtime_fault_is_not_correction_feedback(monkeypatch) -> None:
    def fault(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("implementation fault")

    monkeypatch.setattr("pyshacl.validate", fault)
    with pytest.raises(RuntimeError, match=r"^implementation fault$"):
        shacl._validate_shacl_graphs("", "", "")


def test_shacl_cannot_use_ontology_only_instance_values_or_targets():
    ontology = (
        TBOX + "ex:bob a owl:NamedIndividual, ex:Person ; ex:name ex:ontologyValue .\n"
    )
    candidate = replace(
        _input(abox="@prefix ex: <https://example.test/> . ex:bob a ex:Person ."),
        modules=(_rdf("core.ttl", ontology),),
    )
    report = run_check(candidate, bounded_executor=run_bounded)
    assert report.shape_syntax.status == "passed"
    assert report.shacl.status == "failed"
    assert "MinCountConstraintComponent" in report.shacl.detail

    ontology_only = replace(candidate, abox=_rdf("example.ttl", ""))
    assert (
        run_check(ontology_only, bounded_executor=run_bounded).shacl.status == "passed"
    )


def test_cqs_exclude_ontology_examples_from_candidate_and_regression_data():
    ontology = (
        TBOX + "ex:bob a owl:NamedIndividual, ex:Person ; ex:friend ex:alice ; "
        'ex:name "Ontology example" .\n'
        + "ex:Child a owl:Class ; rdfs:subClassOf ex:Person .\n"
    )
    friend = _cq(
        "friend",
        f"ASK {{ ?s <{EX}friend> ?o }}",
        ExpectedAnswer("review:1", ask=False),
    )
    person = _cq(
        "person",
        f"ASK {{ ?s a <{EX}Person> }}",
        ExpectedAnswer("review:1", ask=False),
    )
    fixture = RegressionFixture(
        "empty",
        _rdf("empty.ttl", ""),
        "review:1",
        {
            "friend": ExpectedAnswer("review:1", ask=False),
            "person": ExpectedAnswer("review:1", ask=False),
        },
    )
    value = replace(
        _input(friend, person, abox=""),
        modules=(_rdf("core.ttl", ontology),),
        accepted_examples=(fixture,),
    )
    report = run_check(value, bounded_executor=run_bounded)
    assert [item.observed_ask for item in report.cqs] == [False, False]
    assert [item.comparison.status for item in report.cqs] == ["passed", "passed"]
    assert [item.observed_ask for item in report.regressions[0].cqs] == [False, False]
    assert all(item.comparison.status == "passed" for item in report.regressions[0].cqs)

    source = replace(
        value,
        abox=_rdf(
            "example.ttl",
            (
                f"@prefix ex: <{EX}> . ex:alice a ex:Person ; ex:friend ex:bob ; "
                'ex:name "Source" .'
            ),
        ),
    )
    source_report = run_check(source, bounded_executor=run_bounded)
    assert [item.observed_ask for item in source_report.cqs] == [True, True]


def test_cq_retains_explicit_named_subclass_link_without_importing_examples():
    ontology = TBOX + "ex:Child a owl:Class ; rdfs:subClassOf ex:Person .\n"
    query = (
        f"ASK {{ ?s a <{EX}Child> . "
        f"<{EX}Child> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{EX}Person> }}"
    )
    cq = _cq("hierarchy", query, ExpectedAnswer("review:1", ask=True))
    candidate = replace(
        _input(
            cq, abox=(f'@prefix ex: <{EX}> . ex:alice a ex:Child ; ex:name "Alice" .')
        ),
        modules=(_rdf("core.ttl", ontology),),
    )
    report = run_check(candidate, bounded_executor=run_bounded)
    assert report.cqs[0].observed_ask is True
    assert report.cqs[0].comparison.status == "passed"


def test_shacl_uses_only_explicit_named_subclasses_for_class_matching():
    ontology = TBOX + "ex:Child a owl:Class ; rdfs:subClassOf ex:Person .\n"
    missing_name = replace(
        _input(abox="@prefix ex: <https://example.test/> . ex:bob a ex:Child ."),
        modules=(_rdf("core.ttl", ontology),),
    )
    assert (
        run_check(missing_name, bounded_executor=run_bounded).shacl.status == "failed"
    )

    class_shape = SHAPES + (
        "ex:ChildShape a sh:NodeShape ; sh:targetNode ex:alice ; "
        "sh:property [ sh:path ex:friend ; sh:class ex:Person ] ."
    )
    with_child_value = replace(
        _input(
            abox=ABOX
            + 'ex:alice ex:friend ex:bob . ex:bob a ex:Child ; ex:name "Bob" .',
            shapes=class_shape,
        ),
        modules=(_rdf("core.ttl", ontology),),
    )
    assert (
        run_check(with_child_value, bounded_executor=run_bounded).shacl.status
        == "passed"
    )


def test_declared_entailment_cannot_be_silently_ignored():
    shapes = SHAPES + (
        "<urn:shape-graph> sh:entailment <http://www.w3.org/ns/entailment/RDFS> ."
    )
    report = run_check(_input(shapes=shapes), bounded_executor=run_bounded)
    assert report.shape_syntax.status == "failed"
    assert "sh:entailment" in report.shape_syntax.detail
    assert report.shacl.status == "skipped"
    assert report.blocking


def test_custom_target_cannot_vacuously_pass_without_advanced_execution():
    shapes = (
        "@prefix ex: <https://example.test/> . "
        "@prefix sh: <http://www.w3.org/ns/shacl#> . "
        "ex:S a sh:NodeShape ; sh:target [ a ex:CustomTarget ] ; "
        "sh:property [ sh:path ex:name ; sh:minCount 1 ] ."
    )
    report = run_check(_input(shapes=shapes, abox=""), bounded_executor=run_bounded)
    assert report.shape_syntax.status == "failed"
    assert "SHACL-AF" in report.shape_syntax.detail
    assert report.shacl.status == "skipped"
    assert report.blocking


def test_pyshacl_validation_failure_is_not_a_data_violation(monkeypatch):
    monkeypatch.setattr(
        "pyshacl.validate",
        lambda *_args, **_kwargs: (
            False,
            ValidationFailure("validation could not complete"),
            "Validation Failure",
        ),
    )
    with pytest.raises(
        ValueError, match=r"^ValidationFailure: validation could not complete$"
    ):
        shacl._validate_shacl_graphs("", "", "")
    monkeypatch.setattr(
        "pyshacl.validate", lambda *_args, **_kwargs: (False, Graph(), "data violation")
    )
    assert shacl._validate_shacl_graphs("", "", "") == (False, "data violation", False)


def test_report_identity_changes_with_fixture_or_policy():
    first = run_check(_input(), bounded_executor=run_bounded)
    changed_fixture = run_check(
        _input(abox=ABOX + "\n# revised fixture\n"), bounded_executor=run_bounded
    )
    changed_policy = run_check(
        _input(policy=ValidationPolicy(max_results=7)), bounded_executor=run_bounded
    )
    assert (
        len(
            {
                first.report_sha256,
                changed_fixture.report_sha256,
                changed_policy.report_sha256,
            }
        )
        == 3
    )


def test_actual_engine_versions_change_report_identity(monkeypatch):
    first = run_check(_input(), bounded_executor=run_bounded)
    assert first.tool_versions["rdflib"]
    assert first.tool_versions["pyshacl"]
    original = identity.tool_versions
    monkeypatch.setattr(
        identity,
        "tool_versions",
        lambda: {
            **original(),
            "pyshacl": "next-engine-version",
        },
    )
    monkeypatch.setattr(checker, "tool_versions", identity.tool_versions)
    changed = run_check(_input(), bounded_executor=run_bounded)
    assert changed.report_sha256 != first.report_sha256
    assert changed.tool_versions["pyshacl"] == "next-engine-version"


def test_unsupported_inference_is_rejected_at_runtime():
    policy = replace(ValidationPolicy(), inference="rdfs")
    with pytest.raises(InvalidRequest) as rejected:
        run_check(_input(policy=policy), bounded_executor=run_bounded)
    assert rejected.value.code == "validation.policy.inference_unsupported"
    assert run_check(_input(), bounded_executor=run_bounded).syntax.status == "passed"


def test_custom_declared_datatype_is_not_a_dangling_shape_reference():
    tbox = TBOX + "ex:ReferenceCode a rdfs:Datatype .\n"
    shapes = (
        SHAPES
        + "ex:CodeShape a sh:PropertyShape ; sh:path ex:name ; sh:datatype ex:ReferenceCode .\n"
    )
    value = replace(_input(shapes=shapes), modules=(_rdf("core.ttl", tbox),))
    assert run_check(value, bounded_executor=run_bounded).vocabulary.status == "passed"


def test_shape_derivation_is_unreviewed_and_never_infers_presence():
    graph = Graph().parse(
        data=TBOX
        + """
        ex:Friend a owl:Class .
        ex:friend rdfs:domain ex:Person ; rdfs:range ex:Friend .
        ex:name rdfs:range <http://www.w3.org/2001/XMLSchema#string> .
        ex:restriction a owl:Restriction ; owl:onProperty ex:friend ; owl:minCardinality 1 .
    """,
        format="turtle",
    )
    suggestions, unsupported = derive_shape_suggestions(graph)
    assert {(item.path, item.value_class, item.datatype) for item in suggestions} == {
        (EX + "friend", EX + "Friend", None),
        (EX + "name", None, "http://www.w3.org/2001/XMLSchema#string"),
    }
    assert all(
        item.status == "unreviewed" and item.min_count is None for item in suggestions
    )
    assert any("minCardinality" in note for note in unsupported)


def test_unreviewed_empty_catalogue_and_optional_robot_are_explicit():
    report = run_check(_input(), bounded_executor=run_bounded)
    assert report.cqs == ()
    assert report.robot.status == "skipped"
    assert not report.blocking
    required = run_check(
        _input(policy=ValidationPolicy(require_robot=True)),
        bounded_executor=run_bounded,
    )
    assert required.robot.status == "unavailable"
    assert required.blocking


def test_accepted_example_runs_same_checks_and_changes_receipt():
    cq = _cq(
        "ask-false",
        f"ASK {{ ?s <{EX}friend> ?o }}",
        ExpectedAnswer("review:1", ask=False),
    )
    fixture = RegressionFixture(
        "accepted-1",
        _rdf("accepted.ttl", ABOX),
        "fixture-review:1",
        {"ask-false": ExpectedAnswer("review:1", ask=False)},
    )
    first = run_check(
        replace(_input(cq), accepted_examples=(fixture,)), bounded_executor=run_bounded
    )
    assert first.regressions[0].shacl.status == "passed"
    assert first.regressions[0].cqs[0].comparison.status == "passed"
    changed = run_check(
        replace(
            _input(cq),
            accepted_examples=(
                replace(
                    fixture,
                    abox=_rdf("accepted.ttl", ABOX + "\n# new revision"),
                ),
            ),
        ),
        bounded_executor=run_bounded,
    )
    assert first.report_sha256 != changed.report_sha256


def test_manifest_pin_must_match_supplied_modules_and_commit_metadata():
    value = _input()
    manifest = SnapshotManifest.model_validate_json(
        json.dumps(
            {
                "root_module_ids": ["core"],
                "import_edges": [],
                "modules": [
                    {
                        "module_id": "core",
                        "ontology_iri": EX + "ontology",
                        "declaration_present": True,
                        "tbox": {
                            "repository": "HisQu/test",
                            "commit_sha": "a" * 40,
                            "path": "core.ttl",
                            "sha256": value.modules[0].sha256,
                            "blob_sha": "b" * 40,
                        },
                        "artifacts": [
                            {
                                "role": "shapes",
                                "source": {
                                    "repository": "HisQu/test",
                                    "commit_sha": "a" * 40,
                                    "path": "shapes.ttl",
                                    "sha256": value.shapes.sha256,
                                    "blob_sha": "c" * 40,
                                },
                            }
                        ],
                    }
                ],
            }
        )
    )
    pinned = replace(
        value,
        closure_sha256=manifest.closure_sha256,
        manifest_json=manifest.model_dump_json().encode("utf-8"),
    )
    assert run_check(pinned, bounded_executor=run_bounded).syntax.status == "passed"
    bad = replace(pinned, modules=(_rdf("core.ttl", TBOX + "\n# different"),))
    with pytest.raises(InvalidRequest) as rejected:
        run_check(bad, bounded_executor=run_bounded)
    assert rejected.value.code == "validation.manifest.ontology_mismatch"
    assert run_check(pinned, bounded_executor=run_bounded).syntax.status == "passed"


def test_release_catalogue_requires_review_and_pinned_side_by_side_artifacts():
    value = _input(
        _cq(
            "known",
            f"ASK {{ ?s <{EX}friend> ?o }}",
            ExpectedAnswer("review:1", ask=False),
        )
    )
    manifest = SnapshotManifest.model_validate_json(
        json.dumps(
            {
                "root_module_ids": ["core"],
                "import_edges": [],
                "modules": [
                    {
                        "module_id": "core",
                        "ontology_iri": EX + "ontology",
                        "declaration_present": True,
                        "tbox": {
                            "repository": "HisQu/test",
                            "commit_sha": "a" * 40,
                            "path": "core.ttl",
                            "sha256": value.modules[0].sha256,
                            "blob_sha": "b" * 40,
                        },
                        "artifacts": [],
                    }
                ],
            }
        )
    )
    strict = replace(
        value,
        shapes=None,
        closure_sha256=manifest.closure_sha256,
        manifest_json=manifest.model_dump_json().encode(),
        policy=ValidationPolicy(require_reviewed=True),
    )
    report = run_check(strict, bounded_executor=run_bounded)
    assert report.catalogue.status == "failed"
    assert any("lacks shapes artifact" in issue for issue in report.catalogue.issues)
    assert any("lacks cqs artifact" in issue for issue in report.catalogue.issues)
    assert any("no review revision" in issue for issue in report.catalogue.issues)
    assert report.blocking


def test_release_fixture_cannot_silently_omit_applicable_cq_expectation():
    cq = _cq(
        "known", f"ASK {{ ?s <{EX}friend> ?o }}", ExpectedAnswer("review:1", ask=False)
    )
    fixture = RegressionFixture("accepted-1", _rdf("accepted.ttl", ABOX), "review:1")
    report = run_check(
        replace(
            _input(cq, policy=ValidationPolicy(require_reviewed=True)),
            accepted_examples=(fixture,),
        ),
        bounded_executor=run_bounded,
    )
    assert any(
        "missing applicable reviewed outcome" in issue
        for issue in report.catalogue.issues
    )


def test_strict_cq_records_must_equal_exact_pinned_catalogue_bytes():
    cq = replace(
        _cq(
            "known",
            f"ASK {{ ?s <{EX}friend> ?o }}",
            ExpectedAnswer("review:1", ask=False),
        ),
        source_commit_sha="a" * 40,
        reviewed_revision="review:1",
    )
    catalogue_bytes = json.dumps(
        {"schema_version": 1, "module_id": "core", "cqs": [asdict(cq)]}
    ).encode()
    catalogue = ContentInput("cqs.json", catalogue_bytes, digest(catalogue_bytes))
    value = _input(cq, policy=ValidationPolicy(require_reviewed=True))
    manifest = SnapshotManifest.model_validate_json(
        json.dumps(
            {
                "root_module_ids": ["core"],
                "import_edges": [],
                "modules": [
                    {
                        "module_id": "core",
                        "ontology_iri": EX + "ontology",
                        "declaration_present": True,
                        "tbox": {
                            "repository": "HisQu/test",
                            "commit_sha": "a" * 40,
                            "path": "core.ttl",
                            "sha256": value.modules[0].sha256,
                            "blob_sha": "b" * 40,
                        },
                        "artifacts": [
                            {
                                "role": role,
                                "source": {
                                    "repository": "HisQu/test",
                                    "commit_sha": "a" * 40,
                                    "path": path,
                                    "sha256": sha,
                                    "blob_sha": "c" * 40,
                                },
                            }
                            for role, path, sha in (
                                ("shapes", value.shapes.path, value.shapes.sha256),
                                ("cqs", catalogue.path, catalogue.sha256),
                            )
                        ],
                    }
                ],
            }
        )
    )
    strict = replace(
        value,
        closure_sha256=manifest.closure_sha256,
        manifest_json=manifest.model_dump_json().encode(),
        shapes_origin="ontology-team",
        shapes_review_revision="review:1",
        cq_catalogues={"core": catalogue},
    )
    assert run_check(strict, bounded_executor=run_bounded).catalogue.status == "passed"
    assessed = replace(
        strict,
        current_sample_expectations={"known": ExpectedAnswer("current:1", ask=False)},
    )
    assert not run_check(assessed, bounded_executor=run_bounded).blocking
    missing = run_check(
        replace(assessed, current_sample_expectations={}), bounded_executor=run_bounded
    )
    assert missing.catalogue.status == "failed"
    assert "known: missing reviewed current-sample outcome" in missing.catalogue.issues
    assert missing.cqs[0].comparison.status == "failed"
    assert missing.blocking
    exploratory = run_check(
        replace(strict, policy=ValidationPolicy(), current_sample_expectations={}),
        bounded_executor=run_bounded,
    )
    assert exploratory.catalogue.status == "passed"
    assert exploratory.cqs[0].execution.status == "passed"
    assert exploratory.cqs[0].observed_ask is False
    assert exploratory.cqs[0].comparison.status == "skipped"
    assert not exploratory.blocking
    substituted = replace(
        cq,
        query=f"ASK {{ ?s <{EX}name> ?o }}",
        expected=ExpectedAnswer("review:1", ask=True),
    )
    report = run_check(
        replace(strict, cqs=(substituted,)), bounded_executor=run_bounded
    )
    assert report.cqs[0].comparison.status == "passed"
    assert report.catalogue.status == "failed"
    assert any(
        "differ from pinned catalogue" in issue for issue in report.catalogue.issues
    )


def test_cli_and_callable_return_same_receipt(tmp_path: Path):
    value = _input()
    (tmp_path / "core.ttl").write_bytes(value.modules[0].content)
    (tmp_path / "example.ttl").write_bytes(value.abox.content)
    (tmp_path / "shapes.ttl").write_bytes(value.shapes.content)
    job = {
        "closure_sha256": value.closure_sha256,
        "modules": [{"path": "core.ttl", "sha256": value.modules[0].sha256}],
        "abox": {"path": "example.ttl", "sha256": value.abox.sha256},
        "shapes": {"path": "shapes.ttl", "sha256": value.shapes.sha256},
        "owned_terms": list(value.owned_terms),
        "unconstrained_terms": dict(value.unconstrained_terms),
    }
    job_path = tmp_path / "job.json"
    job_path.write_text(json.dumps(job), encoding="utf-8")
    script = Path(__file__).resolve().parents[2] / "scripts" / "check_datamodel.py"
    process = subprocess.run(
        [sys.executable, str(script), str(job_path)],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert process.returncode == 0, (process.stderr, process.stdout)
    assert (
        json.loads(process.stdout)["report_sha256"]
        == run_check(value, bounded_executor=run_bounded).report_sha256
    )


def test_report_identity_golden_survives_validation_phase_refactors():
    versions = {
        "checker": "golden-checker",
        "rdflib": "golden-rdf",
        "pyshacl": "golden-shacl",
    }
    assert (
        identity.report_identity(_input(), versions)[0]
        == "e63003c9c218afef75c1e95952cec32018c98d1e96d93a0878684e88fc3f32a5"
    )


@pytest.mark.parametrize(
    "max_triples,max_bytes,code",
    [
        (0, 20_000_000, "rdf.limit.triples_not_positive"),
        (100, 0, "rdf.limit.bytes_not_positive"),
    ],
)
def test_rdf_configuration_limits_are_domain_rejections(max_triples, max_bytes, code):
    from datamodel_workflow.rdf.graphs import parse_rdf

    with pytest.raises(InvalidRequest) as rejected:
        parse_rdf(_rdf("source.ttl", TBOX), max_triples, max_bytes=max_bytes)
    assert rejected.value.code == code


def test_documented_native_relative_base_failure_is_rdf_parse_error():
    from datamodel_workflow.rdf.graphs import RdfParseError, parse_rdf

    with pytest.raises(RdfParseError):
        parse_rdf(
            _rdf("source.ttl", "@base <mid:foo@example> . <../foo> <urn:p> <urn:o> ."),
            100,
        )


def test_checker_does_not_classify_helper_value_error_as_invalid_rdf(monkeypatch):
    failure = ValueError("synthetic helper fault")

    def fault(_value):
        raise failure

    monkeypatch.setattr(checker, "load_graphs", fault)
    with pytest.raises(ValueError) as raised:
        run_check(_input(), bounded_executor=run_bounded)
    assert raised.value is failure


def test_malformed_trusted_frozen_rdf_stays_an_integrity_failure():
    from datamodel_workflow.core.errors import IntegrityViolation
    from datamodel_workflow.export.serialization import immutable_graph

    with pytest.raises(IntegrityViolation) as rejected:
        immutable_graph(
            "abox", _rdf("accepted.ttl", "not RDF"), identity={}, max_triples=100
        )
    assert rejected.value.code == "integrity_violation"
