from __future__ import annotations

import json
import pytest

from datamodel_workflow.http_transport.request_logging import (
    sanitize_request_body_for_logging,
    should_omit_request_body_logging,
    sanitize_validation_errors,
)


def test_should_omit_request_body_for_auth_routes():
    assert should_omit_request_body_logging("/auth/login") is True
    assert should_omit_request_body_logging("/api/connections") is True
    assert should_omit_request_body_logging("/api/ontology/review") is False


def test_corpus_validation_never_logs_private_source_inputs():
    errors = [
        {
            "loc": ["body", "sections"],
            "type": "invalid",
            "msg": "Invalid text",
            "input": "private source",
            "ctx": {"error": "private details"},
        }
    ]
    assert should_omit_request_body_logging("/api/corpus/revisions")
    assert sanitize_validation_errors(errors, "/api/corpus/revisions") == [
        {"loc": ["body", "sections"], "type": "invalid", "msg": "Invalid text"},
    ]
    assert errors[0]["input"] == "private source"
    assert sanitize_validation_errors(errors, "/api/connections") == [
        {"loc": ["body", "sections"], "type": "invalid", "msg": "Invalid text"},
    ]


@pytest.mark.parametrize(
    "path",
    [
        "/auth/login",
        "/api/runners/pairings/exchange",
        "/api/projects/rg/settings",
        "/api/projects/rg/members/user",
    ],
)
def test_request_body_is_omitted_for_sensitive_routes(path):
    payload = (
        b'{"login":"user@example.org","password":"secret","code":"pairing-secret"}'
    )
    sanitized = sanitize_request_body_for_logging(
        payload,
        path=path,
        content_type="application/json",
    )

    assert sanitized == "<omitted for sensitive route>"


def test_runner_validation_does_not_expose_pairing_credentials():
    errors = [
        {
            "loc": ["body", "code"],
            "msg": "Invalid code",
            "type": "invalid",
            "input": "pairing-secret",
            "ctx": {"error": "pairing-secret"},
        }
    ]
    assert sanitize_validation_errors(errors, "/api/runners/pairings/exchange") == [
        {"loc": ["body", "code"], "msg": "Invalid code", "type": "invalid"},
    ]


def test_request_body_redacts_sensitive_json_fields():
    payload = {
        "user": "alice",
        "password": "my-password",
        "nested": {
            "access_token": "abc",
            "safe": "ok",
        },
    }
    sanitized = sanitize_request_body_for_logging(
        json.dumps(payload).encode("utf-8"),
        path="/api/ontology/review",
        content_type="application/json",
    )

    assert "my-password" not in sanitized
    assert "abc" not in sanitized
    assert "***REDACTED***" in sanitized
    assert '"safe": "ok"' in sanitized


def test_request_body_redacts_sensitive_form_fields():
    sanitized = sanitize_request_body_for_logging(
        b"username=alice&password=secret&token=abc",
        path="/api/some-form-endpoint",
        content_type="application/x-www-form-urlencoded",
    )

    assert "secret" not in sanitized
    assert "abc" not in sanitized
    assert "password=%2A%2A%2AREDACTED%2A%2A%2A" in sanitized
