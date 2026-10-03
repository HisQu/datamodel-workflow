"""The shared checker selects isolated store commands and verifies their evidence."""

from dataclasses import replace

import pytest
from pydantic import TypeAdapter

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.datamodel.validation.models import (
    DatasetCheckReport,
    ExpectedAnswer,
    RegressionFixture,
    RdfTerm,
    StoreLimits,
)
from datamodel_workflow.datamodel.validation.store_execution import StoreRequest

from tests.support.store_check import cq, local, rdf, reply, selection, value


def test_store_shape_compilation_does_not_replace_shacl_shacl_validation():
    calls = []

    def execute(request):
        calls.append(request)
        return reply(request, shacl_meta_validated=True)

    malformed = replace(
        value(),
        shapes=rdf(
            "shapes.ttl",
            "@prefix sh: <http://www.w3.org/ns/shacl#> . "
            "<urn:shape> a sh:NodeShape; sh:targetClass <urn:Person>; "
            'sh:minCount "not an integer" .',
        ),
    )
    report = run_check(
        malformed, bounded_executor=local, store_selection=selection(execute)
    )
    assert report.blocking
    assert report.shape_syntax.status == "failed"
    assert "invalid SHACL graph" in report.shape_syntax.detail
    assert calls == []


def test_valid_store_shapes_have_independent_local_meta_validation():
    local_calls = []

    def metadata_executor(function, args, **options):
        local_calls.append(function.__name__)
        return local(function, args, **options)

    report = run_check(
        value(), bounded_executor=metadata_executor, store_selection=selection(reply)
    )
    assert not report.blocking
    assert "_validate_shape_metadata" in local_calls
    assert "_validate_shacl_graphs" not in local_calls
    assert report.shape_syntax.detail == "SHACL graph parsed and meta-validated"


def test_declared_store_time_limit_caps_policy_limit():
    calls = []

    def execute(request):
        calls.append(request)
        return reply(request)

    report = run_check(
        value(),
        bounded_executor=local,
        store_selection=selection(execute, max_seconds=0.5),
    )
    assert not report.blocking
    assert calls[0].limits.max_seconds == 0.5
    assert report.store_evidence[0].effective_limits.max_seconds == 0.5


def test_false_and_empty_answers_use_one_selected_executor_and_one_oracle():
    calls = []

    def execute(request):
        calls.append(request)
        return reply(request)

    report = run_check(
        value(
            cq("false", "ASK { FILTER(false) }", ExpectedAnswer("review", ask=False)),
            cq(
                "empty",
                "SELECT ?s WHERE { ?s a <urn:Person> FILTER(false) }",
                ExpectedAnswer("review", rows=()),
            ),
        ),
        bounded_executor=local,
        store_selection=selection(execute),
    )
    assert not report.blocking
    assert [item.operation for item in calls] == ["shacl", "query", "query"]
    assert report.cqs[0].observed_ask is False
    assert report.cqs[1].observed_rows == ()
    assert all(item.comparison.status == "passed" for item in report.cqs)
    assert report.store_evidence[1].observed_ask is False
    assert report.store_evidence[2].observed_rows == ()
    assert calls[1].input_hashes["@query"] == digest(
        calls[1].active.query.text.encode()
    )

    serialized = TypeAdapter(DatasetCheckReport).dump_json(report)
    restored = TypeAdapter(DatasetCheckReport).validate_json(serialized)
    assert restored.store_evidence == report.store_evidence


def test_external_profile_answer_is_not_blocked_by_duplicate_asserted_query():
    report = run_check(
        value(
            cq("entailed", "ASK { FILTER(false) }", ExpectedAnswer("review", ask=True))
        ),
        bounded_executor=local,
        store_selection=selection(
            lambda request: (
                reply(request, observed_ask=True)
                if request.operation == "query"
                else reply(request)
            )
        ),
    )
    assert report.cqs[0].comparison.status == "passed"
    assert report.cqs[0].observed_ask is True


@pytest.mark.parametrize(
    "kind,code",
    [
        ("operations", "capability_missing"),
        ("profiles", "profile_missing"),
        ("semantics", "semantics_missing"),
        ("build_id", "build_missing"),
    ],
)
def test_missing_declaration_blocks_before_executor(kind, code):
    selected = selection(lambda request: pytest.fail("store executor must not run"))
    capabilities = selected.capabilities.model_copy(
        update={kind: "" if kind == "build_id" else frozenset()}
    )
    with pytest.raises(InvalidRequest) as failure:
        run_check(
            value(cq("ask", "ASK {}", None)),
            bounded_executor=local,
            store_selection=replace(selected, capabilities=capabilities),
        )
    assert failure.value.code == "validation.store." + code


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"request_sha256": "b" * 64}, "identity_mismatch"),
        ({"build_id": "other"}, "identity_mismatch"),
        ({"profile": "other"}, "identity_mismatch"),
        ({"semantics_id": "other"}, "identity_mismatch"),
        (
            {"scope": ThreadScope(project_id="two", owner_id="alice")},
            "identity_mismatch",
        ),
        ({"input_hashes": {}}, "identity_mismatch"),
        ({"effective_limits": StoreLimits(1.0, 1, 1)}, "limits_mismatch"),
        ({"complete": False}, "incomplete"),
        ({"unsupported": ("unsupported axiom",)}, "unsupported"),
        ({"terminal_status": "timeout"}, "timeout"),
        ({"terminal_status": "failed"}, "execution_failed"),
        ({"shacl_meta_validated": False}, "shacl_result_missing"),
    ],
)
def test_unusable_reply_is_blocking_and_keeps_failure_evidence(changes, code):
    report = run_check(
        value(),
        bounded_executor=local,
        store_selection=selection(lambda request: reply(request, **changes)),
    )
    assert report.blocking
    assert report.store_evidence[0].outcome.detail == "validation.store." + code
    assert report.store_evidence[0].request_sha256


def test_timeout_exception_is_recorded_without_fallback():
    def execute(request):
        raise TimeoutError("private transport detail")

    report = run_check(
        value(), bounded_executor=local, store_selection=selection(execute)
    )
    assert report.blocking
    assert report.store_evidence[0].outcome.detail == "validation.store.timeout"
    assert "private transport" not in str(report)


def test_regression_commands_pin_full_inputs_and_distinct_active_data():
    calls: list[StoreRequest] = []

    def execute(request):
        calls.append(request)
        return reply(request)

    current = value(
        cq("false", "ASK { FILTER(false) }", ExpectedAnswer("review", ask=False))
    )
    fixture = RegressionFixture(
        "accepted",
        rdf("accepted.ttl", "<urn:two> a <urn:Person> ."),
        "review",
        {"false": ExpectedAnswer("review", ask=False)},
    )
    report = run_check(
        replace(current, accepted_examples=(fixture,)),
        bounded_executor=local,
        store_selection=selection(execute),
    )
    assert not report.blocking
    assert len(calls) == 4
    assert calls[0].inputs.accepted_examples == (fixture,)
    assert (
        calls[0].input_hashes["@active_data"] != calls[2].input_hashes["@active_data"]
    )
    assert calls[0].request_sha256 != calls[2].request_sha256
    assert report.regressions[0].cqs[0].comparison.status == "passed"


def test_required_reasoning_is_an_explicit_blocking_operation():
    calls = []

    def execute(request):
        calls.append(request.operation)
        return (
            reply(request, logical_consistent=False)
            if request.operation == "reasoning"
            else reply(request)
        )

    report = run_check(
        value(),
        bounded_executor=local,
        store_selection=selection(execute, require_reasoning=True),
    )
    assert calls == ["reasoning", "shacl"]
    assert report.blocking
    assert report.store_evidence[0].outcome.detail == "validation.store.logical_failure"


def test_local_report_wire_remains_without_store_evidence():
    from datamodel_workflow.runtime.bounded_execution import run_bounded

    report = run_check(value(), bounded_executor=run_bounded)
    assert "store_evidence" not in TypeAdapter(DatasetCheckReport).dump_python(report)
    assert not report.store_evidence


def test_scope_profile_and_build_change_report_identity():
    selected = selection(reply)
    first = run_check(value(), bounded_executor=local, store_selection=selected)
    second = run_check(
        value(),
        bounded_executor=local,
        store_selection=replace(
            selected, scope=ThreadScope(project_id="two", owner_id="alice")
        ),
    )
    assert first.report_sha256 != second.report_sha256
    assert (
        first.store_evidence[0].request_sha256
        != second.store_evidence[0].request_sha256
    )


def test_false_shacl_and_wrong_reviewed_answer_each_block_independently():
    report = run_check(
        value(cq("wrong", "ASK {}", ExpectedAnswer("review", ask=True))),
        bounded_executor=local,
        store_selection=selection(
            lambda request: (
                reply(request, shacl_conforms=False)
                if request.operation == "shacl"
                else reply(request)
            )
        ),
    )
    assert report.shacl.status == "failed"
    assert report.cqs[0].comparison.status == "failed"
    assert report.store_evidence[0].shacl_conforms is False


@pytest.mark.parametrize(
    "rows,code",
    [
        (({"foreign": RdfTerm("uri", "urn:one")},), "answer_invalid"),
        (({"s": RdfTerm("malformed", "urn:one")},), "reply_invalid"),
    ],
)
def test_typed_answers_must_match_the_inspected_query(rows, code):
    report = run_check(
        value(
            cq(
                "rows",
                "SELECT ?s WHERE { ?s a <urn:Person> }",
                ExpectedAnswer("review", rows=()),
            )
        ),
        bounded_executor=local,
        store_selection=selection(
            lambda request: (
                reply(request, observed_rows=rows)
                if request.operation == "query"
                else reply(request)
            )
        ),
    )
    assert report.blocking
    assert report.store_evidence[-1].code == "validation.store." + code


def test_changed_inputs_cannot_reuse_evidence():
    def execute(request):
        request.inputs.unconstrained_terms["urn:changed"] = "changed after preparation"
        return reply(request)

    report = run_check(
        value(), bounded_executor=local, store_selection=selection(execute)
    )
    assert report.blocking
    assert report.store_evidence[0].code == "validation.store.inputs_changed"


def test_unsafe_query_is_rejected_locally_before_its_store_command():
    calls = []

    def execute(request):
        calls.append(request.operation)
        return reply(request)

    report = run_check(
        value(
            cq(
                "unsafe",
                "ASK { SERVICE <https://private.invalid> { ?s ?p ?o } }",
                ExpectedAnswer("review", ask=True),
            )
        ),
        bounded_executor=local,
        store_selection=selection(execute),
    )
    assert report.blocking
    assert calls == ["shacl"]


def test_completed_reply_after_its_deadline_is_still_timeout(monkeypatch):
    from datamodel_workflow.datamodel.validation import store_execution

    readings = iter((0.0, 6.0))
    monkeypatch.setattr(store_execution, "monotonic", lambda: next(readings))
    report = run_check(
        value(), bounded_executor=local, store_selection=selection(reply)
    )
    assert report.blocking
    assert report.store_evidence[0].code == "validation.store.timeout"
    assert report.store_evidence[0].complete is True
