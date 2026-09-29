"""CQ catalogue bytes have one read/write/exact-comparison contract."""

import json
from dataclasses import replace

import pytest

from src.datamodel_workflow.validation.catalogue import (
    encode_cq_catalogue,
    parse_cq_catalogue,
    pinned_cq_catalogue_issue,
)
from src.datamodel_workflow.validation.identity import digest
from src.datamodel_workflow.validation.models import CompetencyQuestion, ExpectedAnswer


def test_catalogue_round_trip_and_changed_expectation() -> None:
    question = CompetencyQuestion(
        "q1", "Is someone present?", "reviewer", "r1", "core", "document",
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


@pytest.mark.parametrize("content", [
    b'{"schema_version":1,"module_id":"core","cqs":[],"cqs":[]}',
    b'{"schema_version":true,"module_id":"core","cqs":[]}',
    b'{"schema_version":1,"module_id":"other","cqs":[]}',
])
def test_catalogue_rejects_invalid_envelope(content: bytes) -> None:
    with pytest.raises(ValueError, match="invalid pinned CQ catalogue"):
        parse_cq_catalogue(content, "core")


@pytest.mark.parametrize(("field", "value"), [
    ("ordered", "false"),
    ("scope", "unsupported"),
    ("cq_id", 17),
    ("unknown", True),
])
def test_catalogue_rejects_malformed_question_rows(field: str, value: object) -> None:
    question = CompetencyQuestion("q1", "Present?", "reviewer", "r1", "core", "document")
    payload = json.loads(encode_cq_catalogue("core", (question,), "core-cqs.json").content)
    payload["cqs"][0][field] = value
    with pytest.raises(ValueError, match="invalid pinned CQ catalogue"):
        parse_cq_catalogue(json.dumps(payload).encode("utf-8"), "core")


@pytest.mark.parametrize("field,value", [
    ("schema_version", True),
    ("ask", 1),
])
def test_pinned_comparison_rejects_json_type_substitution(field: str, value: object) -> None:
    question = CompetencyQuestion(
        "q1", "Present?", "reviewer", "r1", "core", "document",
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
