import pytest
import requests

from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.runtime import issue_reporting as issues
from datamodel_workflow.routes.issues import create_issue_router


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(create_issue_router())
    app.dependency_overrides[get_authorized_user] = lambda: {
        "_id": "internal-id",
        "username": "reviewer",
    }
    return TestClient(app)


def test_issue_report_preserves_title_body_and_username(monkeypatch):
    captured = {}

    class _Response:
        status_code = 201

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "html_url": "https://github.com/HisQu/datamodel-workflow/issues/1",
                "number": 1,
            }

    def _fake_post(url, headers, json, timeout):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        captured["timeout"] = timeout
        return _Response()

    client = _client()
    monkeypatch.setattr(issues, "is_github_auth_configured", lambda: True)
    monkeypatch.setattr(
        issues,
        "get_github_write_headers",
        lambda: {"Authorization": "Bearer installation-token"},
    )
    monkeypatch.setattr(issues.requests, "post", _fake_post)

    body = "A" * 180 + "\n\nMore details."
    response = client.post(
        "/api/issues/report", json={"title": "Bug report", "body": body}
    )

    assert response.status_code == 200
    assert response.json()["issue_number"] == 1
    assert captured["url"].endswith("/repos/HisQu/datamodel-workflow/issues")
    assert captured["json"]["title"] == "Bug report"
    assert captured["json"]["body"] == f"Reported by: reviewer\n\n{body}"
    assert "internal-id" not in captured["json"]["body"]


def test_issue_report_requires_github_app_auth(monkeypatch):
    monkeypatch.setattr(issues, "is_github_auth_configured", lambda: False)

    response = _client().post(
        "/api/issues/report",
        json={"title": "Bug report", "body": "Something broke."},
    )

    assert response.status_code == 503


@pytest.mark.parametrize("failure", [requests.ConnectionError, requests.HTTPError])
def test_issue_source_failure_is_safe(monkeypatch, failure):
    def unavailable(*_args, **_kwargs):
        raise failure("private installation credential")

    monkeypatch.setattr(issues, "is_github_auth_configured", lambda: True)
    monkeypatch.setattr(issues, "get_github_write_headers", lambda: {})
    monkeypatch.setattr(issues.requests, "post", unavailable)
    response = _client().post(
        "/api/issues/report", json={"title": "Bug", "body": "Report"}
    )
    assert response.status_code == 502
    assert "private installation credential" not in response.text
