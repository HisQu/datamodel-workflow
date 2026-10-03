"""HTTP JSON arrays enter strict domain models through the request boundary."""

import json
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.datamodel.design.proposals import ModelProposal
from datamodel_workflow.datamodel.validation.check_outcome import (
    CheckEvidence,
    CheckOutcome,
)
from datamodel_workflow.datamodel.validation.models import (
    CQResult,
    DatasetCheckReport,
    SectionResult,
)
from datamodel_workflow.pipeline.context import verify_prepared
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.routes.pipeline import (
    RunPreview,
    RunRecipe,
    create_pipeline_router,
)
from datamodel_workflow.routes.thread_batches import BatchRequest, create_batch_router
from datamodel_workflow.runtime import pipeline
from datamodel_workflow.runtime.pipeline import PrepareCommand
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import SOURCE, model_response, prepared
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


@pytest.mark.asyncio
async def test_run_preview_preserves_bound_model_typed_check_evidence(monkeypatch):
    passed = SectionResult("passed", "Exact bound model checked")
    report = DatasetCheckReport(
        report_sha256="b" * 64,
        input_hashes={"model": "c" * 64},
        syntax=passed,
        vocabulary=passed,
        shape_syntax=passed,
        shacl=passed,
        catalogue=passed,
        cqs=(CQResult("q1", passed, passed, observed_ask=True),),
        robot=SectionResult("skipped", "Not requested"),
    )
    evidence = CheckEvidence(
        dataset_report=report,
        evidence_coverage_assessed=True,
        interpretation_present=False,
        warnings=("Reasoning was not requested",),
    )
    result = REGISTRY.codec("model").encode(
        "model",
        ModelProposal.model_validate_json(json.dumps(model_response())),
        CheckOutcome(valid=True, check_evidence=evidence),
    )
    recipe = Recipe(
        id="model-review",
        source=SOURCE,
        external_inputs={"model": "model"},
        steps=(
            RecipeStep(id="review", kind="review", inputs={"target": "external.model"}),
        ),
    )
    frozen = await prepared(
        REGISTRY, recipe=recipe, bound_inputs={"external.model": result}
    )
    service = Service()
    service.registry = REGISTRY
    service.prepare = AsyncMock(return_value=frozen)
    service.submit = AsyncMock(side_effect=AssertionError("Preview must not submit"))
    model_calls = Mock(side_effect=AssertionError("Preview must not call a model"))
    monkeypatch.setattr(pipeline, "build_provider_execution", model_calls)
    response = http(service).post(
        "/api/runs/preview",
        json={
            "thread_id": "thread",
            "expected_revision": 1,
            "recipe_id": recipe.id,
            "recipe": recipe.model_dump(mode="json"),
            "bound_inputs": {"external.model": result.model_dump(mode="json")},
            "input_references": {
                "external.model": result.reference.model_dump(mode="json")
            },
        },
    )
    assert response.status_code == 200, response.text
    preview = RunPreview.model_validate_json(response.content)
    verify_prepared(preview)
    assert preview.run_id == frozen.run_id
    assert preview.input_sha256 == frozen.input_sha256
    assert preview.recipe_sha256 == frozen.recipe_sha256
    assert preview.bound_inputs == frozen.bound_inputs
    restored_evidence = preview.bound_inputs["external.model"].check_evidence
    assert restored_evidence == evidence
    assert restored_evidence is not None
    assert isinstance(restored_evidence.dataset_report, DatasetCheckReport)
    assert preview.preview_steps[0].status == "no_model_call"
    service.prepare.assert_awaited_once()
    command = service.prepare.await_args.args[2]
    assert command.bound_inputs["external.model"] == result
    service.submit.assert_not_awaited()
    model_calls.assert_not_called()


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
