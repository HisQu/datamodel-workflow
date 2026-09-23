"""The application's validation handler must serialize Pydantic context errors."""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient

from src.datamodel_workflow.api_models import NERRequest
def test_missing_provider_returns_422_before_generation_starts(monkeypatch) -> None:
    monkeypatch.setattr("src.datamodel_workflow.env.bootstrap_haiu_runtime", lambda: None)
    monkeypatch.setattr(
        "src.datamodel_workflow.upstream_compat.install_all_upstream_compat_patches",
        lambda: None,
    )
    from src.datamodel_workflow.app import app as workflow_app

    # Mount the exact handler from the real app without starting its database lifespan.
    handler = workflow_app.exception_handlers[RequestValidationError]
    test_app = FastAPI()
    test_app.add_exception_handler(RequestValidationError, handler)
    placeholders: list[str] = []

    @test_app.post("/api/ner/generate")
    async def generate(request: NERRequest) -> dict[str, bool]:
        placeholders.append(request.model)
        return {"success": True}

    with TestClient(test_app) as client:
        response = client.post(
            "/api/ner/generate",
            json={"model": "same-id", "guideline_version": "1.0.0", "regest_ids": ["1"]},
        )

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "value_error"
    assert "Select a provider" in str(response.json()["detail"])
    assert response.json()["message"]
    assert placeholders == []
