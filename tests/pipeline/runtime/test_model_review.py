"""Exact frozen review is a read projection, never producer-history permission."""

from dataclasses import replace
from copy import deepcopy
import json
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import TypeAdapter
from rdflib import Graph, URIRef, Literal
from rdflib.namespace import RDFS

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.datamodel.design.proposals import (
    ModelProposal,
    PlanProposal,
    proposal_revision,
)
from datamodel_workflow.datamodel.validation.models import ExpectedAnswer
from datamodel_workflow.datamodel.snapshots.builder import build_snapshot
from datamodel_workflow.datamodel.snapshots.models import (
    ArtifactSource,
    ModuleSource,
    PinnedSource,
)
from datamodel_workflow.datamodel.design.review import review_candidate
from datamodel_workflow.generation.prompts import PromptMessage
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.pipeline.result_grants import (
    ResultGrant,
    ResultGrantUnavailable,
)
from datamodel_workflow.routes.model_review import (
    ModelReviewResponse,
    ModelMergePreviewResponse,
    create_model_review_router,
)
from datamodel_workflow.routes.result_grants import create_result_grants_router
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.model_review import ModelReviews
from datamodel_workflow.runtime.pipeline_results import PipelineResults
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.runtime.result_grants import ResultGrants
from datamodel_workflow.steps.kinds.human import AcceptedRecord
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.projects.administration import ProjectAccessDenied
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.threads.pipeline import PreparedBody
from tests.pipeline.fixtures import (
    EX,
    SOURCE,
    SCOPE,
    model_response,
    ontology_context,
    plan_response,
    prepared,
    rdf,
    scripted_service,
)
from tests.support.pipeline_recording import execute_recorded


async def fixture(*, label="Person", context=None):
    recipe = Recipe(
        id="model-review",
        source=SOURCE,
        steps=(
            RecipeStep(
                id="plan",
                kind="plan",
                messages=(
                    PromptMessage(role="user", template="private planning prompt"),
                ),
            ),
            RecipeStep(
                id="model",
                kind="model",
                inputs={"plan": "plan"},
                messages=(PromptMessage(role="user", template="private model prompt"),),
            ),
        ),
    )
    reply = model_response()
    reply["tbox"] += f' <{EX}Person> <{RDFS.label}> "{label}" .'
    revision = proposal_revision(
        PlanProposal.model_validate_json(json.dumps(plan_response(False))),
        ModelProposal.model_validate_json(json.dumps(reply)),
    )
    context = context or ontology_context()
    context = context.model_copy(
        update={
            "base": replace(
                context.base,
                current_sample_expectations={
                    f"proposal:{revision}:q1": ExpectedAnswer("review:1", ask=True)
                },
            )
        }
    )
    frozen = await prepared(
        REGISTRY, name="model-review", recipe=recipe, context=context
    )
    outcome, runtime, _thread = await execute_recorded(
        frozen,
        StepServices(run_bounded),
        execution=build_provider_execution(
            scripted_service([plan_response(False), reply])
        ),
    )
    assert outcome.status == "complete", outcome.checkpoints[-1].report
    assert outcome.checkpoints[-1].result is not None
    reads = AsyncMock()
    runtime.results = PipelineResults(
        runtime.store,
        REGISTRY,
        reads,
        readonly_sources=reads,
        grants=ResultGrants(runtime.store.database, is_enabled=lambda: True),
    )
    return runtime, frozen, outcome.checkpoints[-1].result


@pytest.mark.asyncio
async def test_projection_keeps_exact_frozen_candidate_plan_and_recorded_evidence():
    runtime, frozen, result = await fixture()
    data = TypeAdapter(ModelReviewResponse).validate_python(
        await ModelReviews(runtime.results).read(result.reference, SCOPE)
    )
    assert data.status == "ready"
    assert data.reference == result.reference and data.snapshot == frozen.snapshot
    assert data.plan.proposal.questions[0].id == "q1"
    assert data.proposal.queries[0].question_id == "q1"
    assert data.report == result.report and data.check_evidence == result.check_evidence
    target = next(file for file in data.files if file.path == "core.ttl")
    assert target.editable and target.before_sha256 != target.after_sha256
    assert (URIRef(EX + "Person"), RDFS.label, Literal("Person")) in Graph().parse(
        data=target.after_content, format="turtle"
    )
    assert "label" in data.tbox_additions_nt
    wire = data.model_dump_json()
    assert "private planning prompt" not in wire and "private model prompt" not in wire
    assert (
        not {
            "prepared",
            "transcript",
            "prompts",
            "regest_id",
            "target_ontology_version",
        }
        & data.model_dump().keys()
    )


def test_frozen_candidate_preserves_imports_and_does_not_match_imported_targets():
    context = ontology_context()
    imported = rdf(
        "imported.ttl",
        f'<{EX}Imported> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <http://www.w3.org/2002/07/owl#Class> ; <{RDFS.label}> "Hospital" .',
    )
    base = replace(context.base, modules=(*context.base.modules, imported))
    reply = model_response()
    reply["tbox"] += (
        f' <{EX}New> a <http://www.w3.org/2002/07/owl#Class> ; <{RDFS.label}> "Hospital" .'
    )
    candidate = review_candidate(
        ModelProposal.model_validate_json(json.dumps(reply)),
        base=base,
        edit=context.edit,
        shape_modules=context.shape_modules,
    )
    file = next(file for file in candidate.files if file.path == "imported.ttl")
    assert not file.editable and file.before_content == file.after_content
    assert file.before_sha256 == file.after_sha256 == imported.sha256
    assert candidate.rows and all(
        match["entity"]["iri"] != EX + "Imported"
        for row in candidate.rows
        for match in row["candidates"]
    )
    changed = ModelProposal.model_validate_json(
        json.dumps(
            {
                **reply,
                "tbox": reply["tbox"] + f'<{EX}Imported> <{RDFS.label}> "Changed" .',
            }
        )
    )
    with pytest.raises(InvalidRequest) as failure:
        review_candidate(
            changed, base=base, edit=context.edit, shape_modules=context.shape_modules
        )
    assert failure.value.code == "candidate.non_target_term_changed"


@pytest.mark.asyncio
async def test_exact_model_grant_does_not_open_private_context_or_plan_history():
    runtime, _frozen, result = await fixture()
    recipient = ThreadScope(project_id="project", owner_id="reader")
    await runtime.results.grant_result(
        ResultGrant(
            grant_id="model",
            reference=result.reference,
            producer=SCOPE,
            recipient=recipient,
        ),
        SCOPE,
    )
    app = FastAPI()

    async def factory():
        return runtime

    async def scope():
        return recipient

    app.include_router(create_model_review_router(service_factory=factory, scope=scope))
    app.include_router(
        create_result_grants_router(service_factory=factory, scope=scope)
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        body = {"reference": result.reference.model_dump(mode="json")}
        read = await client.post("/api/results/read", json=body)
        response = await client.post("/api/results/model-review", json=body)
    assert read.status_code == response.status_code == 200
    data = response.json()
    assert data["status"] == "unavailable" and data["reason"] == "private_context"
    assert data["proposal"] == result.payload
    assert not {"plan", "snapshot", "files", "base_cqs", "prepared"} & data.keys()
    assert "private planning prompt" not in response.text
    with pytest.raises(ResourceNotFound):
        await runtime.results.history(
            result.reference, recipient, check_sources=runtime.results.readonly_sources
        )


@pytest.mark.asyncio
async def test_review_rejects_wrong_exact_hash_foreign_owner_and_wrong_result_type():
    runtime, _frozen, result = await fixture()
    reviews = ModelReviews(runtime.results)
    bad_origin = result.reference.origin.model_copy(update={"sha256": "0" * 64})
    bad = result.reference.model_copy(update={"sha256": "0" * 64, "origin": bad_origin})
    with pytest.raises(IntegrityViolation):
        await reviews.read(bad, SCOPE)
    with pytest.raises(ResultGrantUnavailable):
        await reviews.read(
            result.reference, ThreadScope(project_id="foreign", owner_id="owner")
        )
    recorded = await runtime.results.checking_recorded(result.reference, SCOPE)
    plan = runtime.results.checking_inputs(recorded)["plan"]
    with pytest.raises(InvalidRequest) as failure:
        await reviews.read(plan.reference, SCOPE)
    assert failure.value.code == "result.model_review_type"


@pytest.mark.asyncio
async def test_comparison_is_exact_and_accepted_only_with_verified_operation():
    runtime, _frozen, result = await fixture()
    reviews = ModelReviews(runtime.results)
    data = await reviews.read(result.reference, SCOPE, result.reference)
    assert data["comparison"]["authority"] == "draft_comparison"
    receipt = AcceptedRecord(
        target=result.reference, actor_id="owner", operation_id="accepted"
    )
    key = json_sha256(
        {"project_id": "project", "owner_id": "owner", "operation_id": "accepted"}
    )
    raw = result.model_dump_json().encode()
    address = await runtime.store.blobs.put_blob(raw)
    recorded = await runtime.results.checking_recorded(result.reference, SCOPE)
    row = {
        "_id": key,
        "project_id": "project",
        "owner_id": "owner",
        "branch": "main",
        "result_type": "model",
        "snapshot_sha256": recorded.prepared.snapshot.closure_sha256,
        "thread_id": result.reference.origin.thread_id,
        "run_id": result.reference.origin.attempt_id,
        "revision": 1,
        "documents": [
            source.document.model_dump(mode="json")
            for source in recorded.prepared.documents
        ],
        "reference": result.reference.model_dump(mode="json"),
        "receipt": receipt.model_dump(mode="json"),
        "payload_sha256": address,
    }
    await runtime.store.database["acceptance_operations"].insert_one(row)
    data = await reviews.read(result.reference, SCOPE, result.reference)
    assert data["comparison"]["authority"] == "accepted_result"
    assert data["comparison"]["reference"] == result.reference
    assert data["comparison"]["acceptance"] == receipt
    runtime.store.database["acceptance_operations"].rows[key]["receipt"]["target"][
        "sha256"
    ] = "0" * 64
    with pytest.raises((IntegrityViolation, ValueError)):
        await reviews.read(result.reference, SCOPE, result.reference)


@pytest.mark.asyncio
async def test_historical_read_uses_readonly_sources_and_frozen_snapshot():
    runtime, frozen, result = await fixture()
    runtime.results.check_sources = AsyncMock(
        side_effect=AssertionError(
            "current-source requirement is wrong for historical display"
        )
    )
    data = await ModelReviews(runtime.results).read(result.reference, SCOPE)
    assert data["status"] == "ready" and data["snapshot"] == frozen.snapshot
    runtime.results.check_sources.assert_not_awaited()
    assert runtime.results.readonly_sources.await_count > 0


@pytest.mark.asyncio
async def test_ungranted_plan_is_an_unavailable_fact_not_producer_history(monkeypatch):
    runtime, _frozen, result = await fixture()
    lookup = runtime.results.lookup

    async def read(reference, scope, **kwargs):
        if reference.kind == "plan":
            raise ResultGrantUnavailable("Plan is private")
        return await lookup(reference, scope, **kwargs)

    monkeypatch.setattr(runtime.results, "lookup", read)
    data = TypeAdapter(ModelReviewResponse).validate_python(
        await ModelReviews(runtime.results).read(result.reference, SCOPE)
    )
    assert data.status == "ready" and data.plan is None
    assert data.plan_availability == "unavailable"
    assert data.proposal.queries[0].question_id == "q1"
    assert "Plan is private" not in data.model_dump_json()


@pytest.mark.asyncio
async def test_new_thread_preparation_does_not_retarget_old_model_review():
    runtime, frozen, result = await fixture()
    new_context = ontology_context()

    def pin(value):
        return PinnedSource(
            repository="owner/model",
            commit_sha="b" * 40,
            path=value.path,
            content=value.content,
        )

    manifest = build_snapshot(
        root_module_ids=("core",),
        modules=(
            ModuleSource(
                module_id="core",
                ontology_iri=EX + "ontology",
                tbox=pin(new_context.base.modules[0]),
                artifacts=(
                    ArtifactSource(
                        role="shapes", source=pin(new_context.shape_modules[0])
                    ),
                    ArtifactSource(
                        role="cqs", source=pin(new_context.base.cq_catalogues["core"])
                    ),
                ),
            ),
        ),
    ).manifest
    new_context = new_context.model_copy(
        update={
            "base": replace(
                new_context.base,
                closure_sha256=manifest.closure_sha256,
                manifest_json=manifest.model_dump_json().encode(),
            )
        }
    )
    newer = await prepared(
        REGISTRY, recipe=frozen.recipe, context=new_context, name="model-review"
    )
    address = await runtime.store.blobs.put_blob(newer.model_dump_json().encode())
    body = PreparedBody(
        run_id=newer.run_id,
        payload_sha256=address,
        input_sha256=newer.input_sha256,
        closure_sha256=newer.snapshot.closure_sha256,
    )
    thread = await runtime.store.get(result.reference.origin.thread_id, SCOPE)
    await runtime.store.append(
        thread,
        body,
        actor_id="owner",
        changes={"prepared": body.model_dump(mode="json")},
    )
    data = await ModelReviews(runtime.results).read(result.reference, SCOPE)
    assert data["status"] == "ready" and data["snapshot"] == frozen.snapshot
    assert data["snapshot"] != newer.snapshot


@pytest.mark.asyncio
async def test_mounted_exact_merge_preview_is_read_only_then_ordinary_edit_records_it():
    runtime, _frozen, result = await fixture()
    runtime.authorize = AsyncMock()

    async def factory():
        return runtime

    app = FastAPI()
    app.include_router(
        create_model_review_router(service_factory=factory, scope=lambda: SCOPE)
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        read = await client.post(
            "/api/results/model-review",
            json={"reference": result.reference.model_dump(mode="json")},
        )
        assert read.status_code == 200, read.text
        view = read.json()
        assert view["target_documents"] == [
            {"id": "core.ttl", "label": "core", "filename": "core.ttl"}
        ]
        before = deepcopy(
            {key: value.rows for key, value in runtime.store.database.items()}
        )
        body = {
            "reference": view["reference"],
            "expected_review_sha256": view["review_sha256"],
            "decisions": [
                {
                    "operation": "add",
                    "source_iri": EX + "Person",
                    "target_document": "core.ttl",
                }
            ],
        }
        response = await client.post("/api/results/model-review/preview", json=body)
        assert response.status_code == 200, response.text
        preview = TypeAdapter(ModelMergePreviewResponse).validate_json(response.content)
        assert preview.status == "ready"
        assert preview.reference == result.reference
        assert preview.proposal_sha256 == json_sha256(
            preview.proposal.model_dump(mode="json")
        )
        assert not {"report", "check_evidence", "acceptance"} & response.json().keys()
        assert {
            key: value.rows for key, value in runtime.store.database.items()
        } == before
        assert (await runtime.results.lookup(result.reference, SCOPE)).result == result
        assert runtime.authorize.await_args_list[0].args == (
            SCOPE.owner_id,
            Permission.WORKFLOW_RUN,
        )
        assert runtime.authorize.await_count == 2
        stale = await client.post(
            "/api/results/model-review/preview",
            json={**body, "expected_review_sha256": "0" * 64},
        )
        assert (
            stale.status_code == 409
            and stale.json()["detail"]["code"] == "result.model_review_stale"
        )
        denied_target = await client.post(
            "/api/results/model-review/preview",
            json={
                **body,
                "decisions": [
                    {**body["decisions"][0], "target_document": "imports.ttl"}
                ],
            },
        )
        assert (
            denied_target.status_code == 422
            and denied_target.json()["detail"]["code"] == "result.model_merge_target"
        )
        runtime.authorize = AsyncMock(
            side_effect=ProjectAccessDenied("Current role cannot edit")
        )
        denied = await client.post("/api/results/model-review/preview", json=body)
        assert denied.status_code == 403

    recipe = Recipe(
        id="checked-edit",
        source=SOURCE,
        external_inputs={"result": "model"},
        steps=(
            RecipeStep(id="edit", kind="edit", inputs={"target": "external.result"}),
        ),
    )
    consumer = await prepared(
        REGISTRY,
        name="checked-edit",
        recipe=recipe,
        bound_inputs={"external.result": result},
    )
    outcome, edited_runtime, _thread = await execute_recorded(
        consumer,
        StepServices(run_bounded, result_check=runtime.results.checker(SCOPE)),
        database=runtime.store.database,
        human_inputs={
            "edit": HumanInput(
                step_id="edit",
                actor_id="owner",
                reason="Applied explicit merge choices",
                payload=preview.proposal.model_dump(mode="json"),
            )
        },
    )
    assert outcome.status == "invalid"
    edited = outcome.checkpoints[-1]
    assert not edited.report.valid
    assert edited.actor_mode == "person"
    assert edited.result.reference.origin.attempt_id == consumer.run_id
    assert edited.result.reference.origin != result.reference.origin
    assert edited.check_evidence is not None
    assert edited.check_evidence.dataset_report.catalogue.status == "failed"
    assert (await runtime.results.lookup(result.reference, SCOPE)).result == result
    assert await edited_runtime.store.checkpoints(
        await edited_runtime.store.get(consumer.run_id, SCOPE)
    )


@pytest.mark.asyncio
async def test_preview_rechecks_current_source_and_edit_access_after_bounded_evaluation():
    runtime, _frozen, result = await fixture()
    reviews = ModelReviews(runtime.results)
    view = await reviews.read(result.reference, SCOPE)
    runtime.results.readonly_sources.reset_mock()
    runtime.results.readonly_sources.side_effect = [
        None,
        None,
        CorpusReadAccessDenied("Source was revoked"),
    ]
    with pytest.raises(CorpusReadAccessDenied):
        await reviews.preview(
            result.reference,
            SCOPE,
            view["review_sha256"],
            (
                {
                    "operation": "add",
                    "source_iri": EX + "Person",
                    "target_document": "core.ttl",
                },
            ),
        )
    runtime.results.readonly_sources.side_effect = None
    authorize = AsyncMock(
        side_effect=[None, ProjectAccessDenied("Edit permission was revoked")]
    )
    with pytest.raises(ProjectAccessDenied):
        await ModelReviews(runtime.results, authorize).preview(
            result.reference,
            SCOPE,
            view["review_sha256"],
            (
                {
                    "operation": "add",
                    "source_iri": EX + "Person",
                    "target_document": "core.ttl",
                },
            ),
        )
    assert authorize.await_count == 2


@pytest.mark.asyncio
async def test_preview_does_not_open_granted_private_checker_context():
    runtime, _frozen, result = await fixture()
    recipient = ThreadScope(project_id="project", owner_id="reader")
    await runtime.results.grant_result(
        ResultGrant(
            grant_id="model-preview",
            reference=result.reference,
            producer=SCOPE,
            recipient=recipient,
        ),
        SCOPE,
    )
    reviews = ModelReviews(runtime.results)
    with pytest.raises(InvalidRequest) as failure:
        await reviews.preview(result.reference, recipient, "0" * 64, ())
    assert failure.value.code == "result.model_review_private"
