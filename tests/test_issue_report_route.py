from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.routes import issues
from src.datamodel_workflow.routes.issues import create_issue_router


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(create_issue_router())
    app.dependency_overrides[get_authorized_user] = lambda: {
        "_id": "internal-id",
        "username": "reviewer",
    }
    return TestClient(app)


def test_issue_report_creates_github_issue_with_username(monkeypatch):
    captured = {}

    class _Response:
        status_code = 201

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

    monkeypatch.setattr(issues, "GITHUB_TOKEN", "token")
    monkeypatch.setattr(issues.requests, "post", _fake_post)

    response = _client().post(
        "/api/issues/report",
        json={"title": "Bug report", "body": "Something broke."},
    )

    assert response.status_code == 200
    assert response.json()["issue_number"] == 1
    assert captured["url"].endswith("/repos/HisQu/datamodel-workflow/issues")
    assert captured["json"]["title"] == "Bug report"
    assert captured["json"]["body"] == "Reported by: reviewer\n\nSomething broke."
    assert "internal-id" not in captured["json"]["body"]


def test_issue_report_requires_github_token(monkeypatch):
    monkeypatch.setattr(issues, "GITHUB_TOKEN", None)

    response = _client().post(
        "/api/issues/report",
        json={"title": "Bug report", "body": "Something broke."},
    )

    assert response.status_code == 503


def test_issue_report_requires_separate_title(monkeypatch):
    monkeypatch.setattr(issues, "GITHUB_TOKEN", "token")

    response = _client().post(
        "/api/issues/report",
        json={"body": "Something broke."},
    )

    assert response.status_code == 422


def test_issue_report_rejects_long_title(monkeypatch):
    monkeypatch.setattr(issues, "GITHUB_TOKEN", "token")

    response = _client().post(
        "/api/issues/report",
        json={"title": "A" * 121, "body": "Something broke."},
    )

    assert response.status_code == 422


def test_issue_report_keeps_body_separate_from_title(monkeypatch):
    captured = {}

    class _Response:
        status_code = 201

        def json(self):
            return {
                "html_url": "https://github.com/HisQu/datamodel-workflow/issues/2",
                "number": 2,
            }

    def _fake_post(url, headers, json, timeout):
        captured["json"] = json
        return _Response()

    monkeypatch.setattr(issues, "GITHUB_TOKEN", "token")
    monkeypatch.setattr(issues.requests, "post", _fake_post)

    long_first_line = "A" * 180
    response = _client().post(
        "/api/issues/report",
        json={"title": "Short title", "body": f"{long_first_line}\n\nMore details."},
    )

    assert response.status_code == 200
    assert captured["json"]["title"] == "Short title"
    assert long_first_line in captured["json"]["body"]
