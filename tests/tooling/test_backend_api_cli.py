from __future__ import annotations

import json
import pytest
from datamodel_workflow import api
from datamodel_workflow import cli


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self.body = body
        self.text = str(body)

    def json(self):
        return self.body


@pytest.mark.parametrize(
    "primary, fallback, expected",
    [
        ("primary-secret", "fallback-secret", "primary-secret"),
        ("", "fallback-secret", "fallback-secret"),
        ("", "", ""),
        (None, None, "interactive-secret"),
    ],
)
def test_cli_password_alias_priority_and_interactive_fallback(
    monkeypatch, primary, fallback, expected
):
    for name, value in (("DMW_PASSWORD", primary), ("DATAMODEL_PASSWORD", fallback)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    prompts = []

    def password_prompt(prompt):
        prompts.append(prompt)
        return "interactive-secret"

    monkeypatch.setattr("getpass.getpass", password_prompt)
    client = api.workflow_client_from_cli(
        base_url="http://localhost:8000", login="alice", timeout_seconds=5
    )
    assert client.password == expected
    assert prompts == (
        ["DMW password: "] if primary is None and fallback is None else []
    )


def test_authenticated_client_refreshes_once_and_reports_http_body(monkeypatch):
    logins = []
    calls = []

    def login(url, **kwargs):
        assert kwargs["allow_redirects"] is False
        logins.append(kwargs["json"])
        return FakeResponse(200, {"access_token": f"token-{len(logins)}"})

    def request(method, url, **kwargs):
        assert kwargs["allow_redirects"] is False
        calls.append((method, url, kwargs["headers"]["Authorization"]))
        return (
            FakeResponse(401, {"detail": "expired"})
            if len(calls) == 1
            else FakeResponse(409, {"detail": "stale prepared hash"})
        )

    monkeypatch.setattr(api.requests, "post", login)
    monkeypatch.setattr(api.requests, "request", request)
    client = api.WorkflowHTTPClient(
        base_url="http://localhost:8000", login="alice", password="secret"
    )
    try:
        client.request(
            "POST", "/api/thread-batches/preview", body={"task": "datamodel"}
        )
    except api.WorkflowHTTPError as error:
        assert (error.status_code, error.body) == (
            409,
            {"detail": "stale prepared hash"},
        )
    else:
        raise AssertionError("expected typed HTTP error")
    assert len(logins) == 2
    assert calls[0][2] == "Bearer token-1"
    assert calls[1][2] == "Bearer token-2"


def test_cli_thread_preview_validates_exact_request_and_uses_dmw_route(
    monkeypatch, tmp_path, capsys
):
    request = {
        "expected_revision": 1,
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["10100003"],
        "intent_item_id": "item-1",
    }
    # Selection details belong to the existing route model; test only dispatch with a valid fixture.
    from datamodel_workflow.generation.context import CompletionSelection

    request["selection"] = CompletionSelection.model_validate(
        {
            "provider": "test",
            "model": "test",
        }
    ).model_dump(mode="json")
    path = tmp_path / "request.json"
    path.write_text(json.dumps(request), encoding="utf-8")
    calls = []

    class Client:
        def __init__(self, **kwargs):
            assert kwargs["login"] == "alice"

        def request(self, method, url, *, body=None):
            calls.append((method, url, body))
            return {"task": "datamodel", "prepared_input_sha256": "a" * 64}

    monkeypatch.setattr(cli.api, "workflow_client_from_cli", Client)
    monkeypatch.setenv("DMW_PASSWORD", "secret")
    code = cli.main(
        [
            "--login",
            "alice",
            "thread",
            "preview",
            "--thread-id",
            "thread-1",
            "--request",
            str(path),
        ]
    )
    assert code == 0
    assert calls[0][0:2] == ("POST", "/api/threads/thread-1/model-preview")
    assert calls[0][2]["intent_item_id"] == "item-1"
    assert '"prepared_input_sha256"' in capsys.readouterr().out


def test_cli_status_returns_review_needed_without_automatic_decision(
    monkeypatch, capsys
):
    class Client:
        def __init__(self, **kwargs):
            pass

        def request(self, method, url, *, body=None):
            assert (method, url, body) == ("GET", "/api/thread-batches/cohort-1", None)
            return {
                "items": [
                    {
                        "thread_id": "child",
                        "status": "needs_review",
                        "pending_stage_review": None,
                    }
                ]
            }

    monkeypatch.setattr(cli.api, "workflow_client_from_cli", Client)
    monkeypatch.setenv("DMW_PASSWORD", "secret")
    assert (
        cli.main(["--login", "alice", "batch", "status", "--batch-id", "cohort-1"]) == 2
    )
    assert '"needs_review"' in capsys.readouterr().out


def test_models_uses_authenticated_catalogue_for_selected_connection(monkeypatch):
    calls = []

    class Client:
        def __init__(self, **kwargs):
            pass

        def request(self, method, url, *, body=None):
            calls.append((method, url, body))
            return {"success": True, "models": []}

    monkeypatch.setattr(cli.api, "workflow_client_from_cli", Client)
    assert (
        cli.main(
            [
                "--login",
                "alice",
                "models",
                "--use-case",
                "ontology",
                "--connection-id",
                "own-connection",
                "--connection-mode",
                "api",
            ]
        )
        == 0
    )
    assert calls == [
        (
            "GET",
            "/api/models/catalog?use_case=ontology&connection_id=own-connection&connection_mode=api",
            None,
        )
    ]
