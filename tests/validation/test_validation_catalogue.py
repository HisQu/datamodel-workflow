"""CQ catalogue bytes have one read/write/exact-comparison contract."""

import json
from dataclasses import replace

import pytest
from pydantic import ValidationError

from datamodel_workflow.datamodel.validation.catalogue import (
    encode_cq_catalogue,
    parse_cq_catalogue,
    pinned_cq_catalogue_issue,
)
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ExpectedAnswer,
)


def test_catalogue_round_trip_and_changed_expectation() -> None:
    question = CompetencyQuestion(
        "q1",
        "Is someone present?",
        "reviewer",
        "r1",
        "core",
        "document",
        "ASK { ?s a <https://example.test/Person> }",
        expected=ExpectedAnswer("review:1", ask=True),
    )
    source = encode_cq_catalogue("core", (question,), "core-cqs.json")
    assert parse_cq_catalogue(source.content, "core") == (question,)
    assert pinned_cq_catalogue_issue("core", source, (question,)) is None
    changed = replace(question, expected=ExpectedAnswer("review:2", ask=False))
    assert "submitted CQs differ" in str(
        pinned_cq_catalogue_issue("core", source, (changed,))
    )


@pytest.mark.parametrize(
    "content",
    [
        b'{"schema_version":1,"module_id":"core","cqs":[],"cqs":[]}',
        b'{"schema_version":true,"module_id":"core","cqs":[]}',
        b'{"schema_version":1,"module_id":"other","cqs":[]}',
    ],
)
def test_catalogue_rejects_invalid_envelope(content: bytes) -> None:
    valid = b'{"schema_version":1,"module_id":"core","cqs":[]}'
    assert parse_cq_catalogue(valid, "core") == ()
    assert content != valid
    with pytest.raises(ValueError) as rejected:
        parse_cq_catalogue(content, "core")
    assert isinstance(rejected.value.__cause__, ValueError)
    assert parse_cq_catalogue(valid, "core") == ()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("ordered", "false"),
        ("scope", "unsupported"),
        ("cq_id", 17),
        ("unknown", True),
    ],
)
def test_catalogue_rejects_malformed_question_rows(field: str, value: object) -> None:
    question = CompetencyQuestion(
        "q1", "Present?", "reviewer", "r1", "core", "document"
    )
    payload = json.loads(
        encode_cq_catalogue("core", (question,), "core-cqs.json").content
    )
    payload["cqs"][0][field] = value
    with pytest.raises(ValueError) as rejected:
        parse_cq_catalogue(json.dumps(payload).encode("utf-8"), "core")
    cause = rejected.value.__cause__
    assert isinstance(cause, ValidationError)
    expected_type = {
        "ordered": "bool_type",
        "scope": "literal_error",
        "cq_id": "string_type",
        "unknown": "unexpected_keyword_argument",
    }[field]
    assert [(error["type"], error["loc"]) for error in cause.errors()] == [
        (expected_type, (0, field))
    ]
    assert question.ordered is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema_version", True),
        ("ask", 1),
    ],
)
def test_pinned_comparison_rejects_json_type_substitution(
    field: str, value: object
) -> None:
    question = CompetencyQuestion(
        "q1",
        "Present?",
        "reviewer",
        "r1",
        "core",
        "document",
        expected=ExpectedAnswer("review:1", ask=True),
    )
    source = encode_cq_catalogue("core", (question,), "core-cqs.json")
    payload = json.loads(source.content)
    if field == "ask":
        payload["cqs"][0]["expected"]["ask"] = value
    else:
        payload[field] = value
    content = json.dumps(payload).encode("utf-8")
    tampered = replace(source, content=content, sha256=digest(content))
    assert pinned_cq_catalogue_issue("core", tampered, (question,)) is not None


def test_catalogue_issue_order_keeps_coverage_metadata_policy_and_samples():
    from datamodel_workflow.rdf.graphs import RdfInput
    from datamodel_workflow.datamodel.validation.checker import _catalogue
    from datamodel_workflow.datamodel.validation.models import (
        SectionResult,
        ValidationInput,
        ValidationPolicy,
    )

    empty = RdfInput("empty.ttl", b"", digest(b""))
    question = CompetencyQuestion("q1", "", "reviewer", "r1", "core", "document")
    value = ValidationInput(
        "a" * 64,
        (),
        empty,
        cqs=(question,),
        policy=ValidationPolicy(require_reviewed=True),
        current_sample_expectations={"extra": ExpectedAnswer("")},
    )
    result = _catalogue(
        value, SectionResult("failed", "coverage", ("coverage first",)), None
    )
    assert result.issues == (
        "coverage first",
        "q1: missing identity, origin or revision",
        "q1: catalogue entry has no review revision",
        "release policy needs an explicit owned-term coverage inventory",
        "release policy needs the verified WP4 snapshot manifest",
        "release policy needs exact pinned SHACL bytes",
        "q1: missing reviewed current-sample outcome",
        "extra: current-sample outcome is not applicable",
        "extra: current-sample outcome lacks review revision",
    )
