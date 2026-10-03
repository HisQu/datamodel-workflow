"""HTTP JSON arrays enter strict domain models through the request boundary."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.routes.pipeline import RunRecipe, create_pipeline_router
from datamodel_workflow.routes.thread_batches import BatchRequest, create_batch_router
from datamodel_workflow.runtime.pipeline import PrepareCommand
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import SOURCE
from tests.support.pipeline_transport import PipelineRouteService as Service


def http(service):
    app = FastAPI()

    async def factory():
        return service

    async def branch(name):
        assert name == "main"

    app.include_router(
        create_pipeline_router(
            service_factory=factory,
            scope=lambda: ThreadScope(project_id="project", owner_id="owner"),
        )
    )
    app.include_router(
        create_batch_router(
            project_id="project", service_factory=factory, check_branch=branch
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "owner"}
    return TestClient(app)


def run_body():
    return {
        "thread_id": "thread",
        "expected_revision": 1,
        "recipe_id": "annotation",
        "document_ids": ["doc-A"],
        "recipe": bundled_recipe("annotation", SOURCE).model_dump(mode="json"),
        "automation": {"automatic_acceptance": False, "human_steps": ["annotate"]},
        "input_references": {
            "draft": {
                "producer_id": "annotate",
                "kind": "annotations",
                "sha256": "a" * 64,
            }
        },
        "bound_inputs": {
            "draft": {
                "reference": {
                    "producer_id": "annotate",
                    "kind": "annotations",
                    "sha256": "a" * 64,
                },
                "payload": {},
                "report": {"valid": True, "issues": []},
            }
        },
    }


def test_mounted_step_catalogue_preserves_additional_typed_input_contract():
    service = Service()
    service.registry = REGISTRY
    response = http(service).get("/api/steps")
    assert response.status_code == 200, response.text
    assert response.json() == list(REGISTRY.catalogue())
    decision = next(step for step in response.json() if step["kind"] == "decide")
    assert decision["additional_inputs"] == {
        "types": ["cqs", "plan"],
        "required": False,
    }


def test_real_run_endpoint_accepts_advertised_arrays_and_nested_domain_contracts():
    service = Service()
    response = http(service).post("/api/runs", json=run_body())
    assert response.status_code == 202, response.text
    command = service.commands[0]
    assert command.document_ids == ("doc-A",)
    assert command.recipe.steps[0].messages
    assert command.automation.human_steps == ("annotate",)
    assert command.bound_inputs["draft"].report.issues == ()
    assert command.input_references["draft"].sha256 == "a" * 64
    assert RunRecipe.model_validate_json(command.model_dump_json()) == command
    assert command.model_config["strict"] is True
    assert command.model_config["frozen"] is True


@pytest.mark.parametrize(
    "field,value,error_type",
    [
        ("expected_revision", "1", "int_type"),
        ("document_ids", [123], "string_type"),
        ("recipe_id", 123, "string_type"),
        ("unknown", True, "extra_forbidden"),
        (
            "automation",
            {"automatic_acceptance": "false", "human_steps": []},
            "bool_type",
        ),
    ],
)
def test_run_endpoint_keeps_scalar_strictness_and_unknown_field_rejection(
    field, value, error_type
):
    service = Service()
    response = http(service).post("/api/runs", json={**run_body(), field: value})
    assert response.status_code == 422
    assert error_type in {error["type"] for error in response.json()["detail"]}
    assert service.commands == []


def test_real_generic_batch_endpoint_accepts_nested_automation_array():
    class BatchService(Service):
        async def start_batch(self, owner, command, *, branch, document_ids, batch_id):
            self.commands.append(command)
            assert document_ids == ("doc-A",)
            return (
                self.thread.model_copy(
                    update={"batch_id": batch_id, "document_ids": document_ids}
                ),
            )

    service = BatchService()
    response = http(service).post(
        "/api/batches",
        json={
            "batch_id": "batch",
            "document_ids": ["doc-A"],
            "intent": "Review Alice",
            "automation": {"automatic_acceptance": True, "human_steps": ["annotate"]},
        },
    )
    assert response.status_code == 202, response.text
    assert service.commands[0].automation.human_steps == ("annotate",)
    assert service.commands[0].automation.automatic_acceptance is True
    assert BatchRequest.model_config["strict"] is True


def test_request_boundary_preserves_native_json_schema_and_domain_strictness():
    schema = RunRecipe.model_json_schema()
    mounted = http(Service()).app.openapi()
    for path, model in (("/api/runs", "RunRecipe"), ("/api/batches", "StartBatch")):
        request = mounted["paths"][path]["post"]["requestBody"]["content"]
        assert request["application/json"]["schema"] == {
            "$ref": f"#/components/schemas/{model}"
        }
    assert schema["properties"]["document_ids"]["type"] == "array"
    assert (
        schema["$defs"]["AutomationPolicy"]["properties"]["human_steps"]["type"]
        == "array"
    )
    with pytest.raises(ValidationError) as failure:
        PrepareCommand.model_validate(
            {"recipe_id": "annotation", "document_ids": ["doc-A"]}
        )
    assert failure.value.errors()[0]["type"] == "tuple_type"
    command = RunRecipe(**run_body())
    assert command.document_ids == ("doc-A",)
    assert RunRecipe.model_validate(command) is command
