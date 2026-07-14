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
        json={"body": "Something broke."},
    )

    assert response.status_code == 503
