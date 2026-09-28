"""The application's validation handler must serialize Pydantic context errors."""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import BaseModel, model_validator


class ValidationContextProbe(BaseModel):
    value: str

    @model_validator(mode="after")
    def include_exception_in_context(self):
        """Exercise Pydantic's exception-valued error context, not a domain rule."""
        raise ValueError("Invalid probe value")


def test_validation_context_is_serialized_before_handler_runs(monkeypatch) -> None:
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
    handled: list[str] = []

    @test_app.post("/test/validation-context")
    async def receive(request: ValidationContextProbe) -> dict[str, bool]:
        handled.append(request.value)
        return {"success": True}

    with TestClient(test_app) as client:
        response = client.post(
            "/test/validation-context", json={"value": "probe"},
        )

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "value_error"
    assert "Invalid probe value" in str(response.json()["detail"])
    assert response.json()["message"]
    assert handled == []
