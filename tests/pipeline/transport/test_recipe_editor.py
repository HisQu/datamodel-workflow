"""Graph, presentation and exact-result reads use existing recipe/run authorities."""

import json
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.pipeline.recipe_graph import recipe_graph
from datamodel_workflow.routes import recipe_editor
from datamodel_workflow.runtime import recipe_editor as editor_adapter
from datamodel_workflow.runtime.recipe_layouts import RecipeLayouts
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import SOURCE, SCOPE, prepared
from tests.support.pipeline_recording import checkpoint, stored_run, visible

pytest_plugins = ("tests.support.mongo",)


def content(recipe):
    return json.dumps(recipe.model_dump(mode="json", exclude={"source"}))


def editor(service, layouts=None, scope=SCOPE):
    app = FastAPI()

    async def factory():
        return service

    async def layout_factory():
        return layouts

    app.include_router(
        recipe_editor.create_recipe_editor_router(
            service_factory=factory, layout_factory=layout_factory, scope=lambda: scope
        )
    )
    return app


@pytest.mark.parametrize("name", ["ner_opa", "cq_shacl"])
def test_graph_projects_existing_order_and_typed_bindings_without_execution(
    monkeypatch, name
):
    recipe = bundled_recipe(name, SOURCE)
    reader = Mock(return_value=content(recipe))
    monkeypatch.setattr(editor_adapter, "read_pinned_prompt", reader)
    service = SimpleNamespace(
        registry=REGISTRY, recipe_source_for=Mock(return_value=SOURCE)
    )
    client = TestClient(editor(service))
    graph = client.get(f"/api/recipes/{recipe.id}/graph")
    assert graph.status_code == 200
    payload = graph.json()
    assert [node["id"] for node in payload["nodes"]] == [
        step.id for step in recipe.steps
    ]
    assert [
        (edge["producer"], edge["consumer"], edge["port"]) for edge in payload["edges"]
    ] == [
        (producer, step.id, port)
        for step in recipe.steps
        for port, producer in step.inputs.items()
    ]
    reader.reset_mock()
    validated = client.post(
        f"/api/recipes/{recipe.id}/validate", json={"content": content(recipe)}
    )
    assert validated.status_code == 200
    assert validated.json() == payload
    reader.assert_not_called()
    invalid = json.loads(content(recipe))
    invalid["steps"][0]["inputs"] = {"unknown": recipe.steps[-1].id}
    rejected = client.post(
        f"/api/recipes/{recipe.id}/validate", json={"content": json.dumps(invalid)}
    )
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["code"] == "recipe.input_port_unknown"


def test_personal_choice_uses_authorized_owner_before_source_selection(monkeypatch):
    recipe = bundled_recipe("annotation", SOURCE)
    personal = SOURCE.model_copy(
        update={
            "scope": "personal",
            "owner_id": SCOPE.owner_id,
            "path": f"prompts/personal/{SCOPE.owner_id}/annotation.yaml",
        }
    )
    reader = Mock(return_value=content(recipe))
    monkeypatch.setattr(editor_adapter, "read_pinned_prompt", reader)
    select = Mock(return_value=personal)
    client = TestClient(
        editor(SimpleNamespace(registry=REGISTRY, recipe_source_for=select))
    )
    response = client.get(f"/api/recipes/{recipe.id}/graph?personal_commit={'b' * 40}")
    assert response.status_code == 200
    assert select.call_args.args[0].owner_id == SCOPE.owner_id
    assert select.call_args.args[0].set_id == recipe.id
    assert select.call_args.kwargs["scope"] == SCOPE
    reader.assert_called_once_with(personal)
    reader.reset_mock()
    select.reset_mock()
    assert (
        client.get(
            f"/api/recipes/{recipe.id}/graph?personal_commit=invalid"
        ).status_code
        == 422
    )
    select.assert_not_called()
    reader.assert_not_called()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_layout_cas_is_scoped_and_never_changes_semantic_or_run_revisions(
    monkeypatch, disposable_mongo
):
    recipe = bundled_recipe("annotation", SOURCE)
    selected = recipe_graph(recipe, REGISTRY)
    monkeypatch.setattr(
        editor_adapter, "read_pinned_prompt", lambda _source: content(recipe)
    )
    service = SimpleNamespace(
        registry=REGISTRY, recipe_source_for=lambda *_args, **_kwargs: SOURCE
    )
    layouts = RecipeLayouts(disposable_mongo)
    app = editor(service, layouts)
    body = {
        "expected_revision": 0,
        "semantic_sha256": selected.semantic_sha256,
        "layout": {
            "positions": {recipe.steps[0].id: {"x": 1, "y": 2}},
            "collapsed": [],
        },
    }
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        path = f"/api/recipes/{recipe.id}/layout"
        assert (await client.get(path)).json()["revision"] == 0
        saved = await client.put(path, json=body)
        assert saved.status_code == 200
        assert saved.json()["revision"] == 1
        assert (await client.put(path, json=body)).status_code == 409
        body["expected_revision"] = 1
        body["layout"]["positions"] = {"not-a-node": {"x": 0, "y": 0}}
        assert (await client.put(path, json=body)).status_code == 422
        body["layout"]["positions"] = {recipe.steps[0].id: {"x": "Infinity", "y": 0}}
        rejected = await client.put(
            path, content=json.dumps(body), headers={"content-type": "application/json"}
        )
        assert rejected.status_code == 422
        assert (await client.get(f"/api/recipes/{recipe.id}/graph")).json()[
            "semantic_sha256"
        ] == selected.semantic_sha256
        assert (await client.get(path)).json()["revision"] == 1
    other = ThreadScope(project_id="other-project", owner_id=SCOPE.owner_id)
    assert (await layouts.read(other, selected)).revision == 0
    other_owner = ThreadScope(project_id=SCOPE.project_id, owner_id="other-owner")
    assert (await layouts.read(other_owner, selected)).revision == 0
    assert await disposable_mongo["threads"].count_documents({}) == 0
    assert await disposable_mongo["snapshot_blobs"].count_documents({}) == 0


@pytest.mark.asyncio
async def test_result_reads_keep_frozen_authority_after_new_preparation(monkeypatch):
    frozen = await prepared(REGISTRY, name="annotation")
    result = REGISTRY.codec("annotations").encode(
        "annotate", AnnotationDraft(header=(), subentries=()), StageReport(valid=True)
    )
    origin = SavedArtifactOrigin(
        thread_id=frozen.run_id,
        attempt_id=frozen.run_id,
        item_id=f"{frozen.run_id}:annotate",
        stage_id="annotate",
        sha256=result.reference.sha256,
    )
    result = result.model_copy(
        update={"reference": result.reference.model_copy(update={"origin": origin})}
    )
    service, thread = await stored_run(
        frozen, checkpoint=checkpoint(frozen, result=result)
    )
    newer = await prepared(REGISTRY, name="annotation")
    await service.store.save_prepared(thread, newer)
    before = deepcopy(service.store.database)
    visible(monkeypatch)
    client = TestClient(editor(service))
    reference = result.reference.model_dump(mode="json")
    lineage = client.post("/api/results/lineage", json=reference)
    assert lineage.status_code == 200
    assert lineage.json()["run_id"] == frozen.run_id
    assert lineage.json()["recipe_sha256"] == frozen.recipe_sha256
    assert lineage.json()["nodes"][0]["reference"] == reference
    history = client.post("/api/results/history", json=reference)
    assert history.status_code == 200
    assert history.json()["prepared"]["run_id"] == frozen.run_id
    assert len(history.json()["checkpoints"]) == 1
    assert {key: value.rows for key, value in before.items() if value.rows} == {
        key: value.rows for key, value in service.store.database.items() if value.rows
    }
    foreign = TestClient(
        editor(service, scope=ThreadScope(project_id="other", owner_id=SCOPE.owner_id))
    )
    assert foreign.post("/api/results/lineage", json=reference).status_code == 404
    visible(monkeypatch, denied=(frozen.documents[0].document,))
    assert client.post("/api/results/history", json=reference).status_code == 403
    with pytest.raises(CorpusReadAccessDenied):
        await service.result_lineage(result.reference, SCOPE)


@pytest.mark.asyncio
async def test_lineage_retains_external_origin_and_rechecks_its_grant(monkeypatch):
    from datamodel_workflow.pipeline.models import Recipe, RecipeStep
    from datamodel_workflow.steps.kinds.human import Decision
    from tests.pipeline.fixtures import source_document

    original = await prepared(
        REGISTRY, name="annotation", documents=(source_document("origin"),)
    )
    result = REGISTRY.codec("annotations").encode(
        "annotate", AnnotationDraft(header=(), subentries=()), StageReport(valid=True)
    )
    origin = SavedArtifactOrigin(
        thread_id=original.run_id,
        attempt_id=original.run_id,
        item_id=f"{original.run_id}:annotate",
        stage_id="annotate",
        sha256=result.reference.sha256,
    )
    result = result.model_copy(
        update={"reference": result.reference.model_copy(update={"origin": origin})}
    )
    service, _ = await stored_run(
        original, checkpoint=checkpoint(original, result=result)
    )
    recipe = Recipe(
        id="bound-review",
        source=SOURCE,
        external_inputs={"prior": "annotations"},
        steps=(
            RecipeStep(id="review", kind="review", inputs={"target": "external.prior"}),
        ),
    )
    consumer = await prepared(
        REGISTRY, recipe=recipe, bound_inputs={"external.prior": result}
    )
    decision = REGISTRY.get("review").output.encode(
        "review",
        Decision(
            target=result.reference,
            decision="change",
            actor_id="owner",
            reason="Correct the source reading",
        ),
        StageReport(valid=True),
    )
    decision_origin = SavedArtifactOrigin(
        thread_id=consumer.run_id,
        attempt_id=consumer.run_id,
        item_id=f"{consumer.run_id}:review",
        stage_id="review",
        sha256=decision.reference.sha256,
    )
    decision = decision.model_copy(
        update={
            "reference": decision.reference.model_copy(
                update={"origin": decision_origin}
            )
        }
    )
    service, _ = await stored_run(
        consumer,
        checkpoint=checkpoint(consumer, result=decision),
        database=service.store.database,
    )
    visible(monkeypatch)
    client = TestClient(editor(service))
    reference = decision.reference.model_dump(mode="json")
    response = client.post("/api/results/lineage", json=reference)
    assert response.status_code == 200, response.text
    nodes = {node["binding"]: node for node in response.json()["nodes"]}
    assert nodes["review"]["inputs"] == {"target": "external.prior"}
    assert nodes["external.prior"]["reference"] == result.reference.model_dump(
        mode="json"
    )
    visible(monkeypatch, denied=(original.documents[0].document,))
    assert client.post("/api/results/lineage", json=reference).status_code == 403
    assert client.post("/api/results/history", json=reference).status_code == 403


@pytest.mark.parametrize("personal", [False, True])
def test_source_selection_denies_foreign_owner_before_git_resolution(
    monkeypatch, personal
):
    from datamodel_workflow.datamodel_snapshots.models import SourceRequest
    from datamodel_workflow.generation.prompts import PersonalPromptChoice
    from datamodel_workflow.runtime import pipeline as runtime_pipeline
    from datamodel_workflow.core.errors import InvalidRequest

    runtime = object.__new__(runtime_pipeline.PipelineRuntime)
    runtime.settings = SimpleNamespace(
        workflow=SimpleNamespace(
            prompt_source=SourceRequest(
                "owner/model",
                "branch",
                "main",
                "recipe.yaml" if personal else "prompts/personal/other/annotation.yaml",
            ),
            modelling=None,
            extraction=None,
        )
    )
    read = Mock(side_effect=AssertionError("denied source must not be read"))
    monkeypatch.setattr(runtime_pipeline, "read_pinned_prompt", read)
    choice = (
        PersonalPromptChoice(owner_id="other", set_id="annotation", commit_sha="a" * 40)
        if personal
        else None
    )
    with pytest.raises(InvalidRequest) as denied:
        runtime.recipe_source_for(choice, "annotation", scope=SCOPE)
    assert denied.value.code == "recipe.owner"
    read.assert_not_called()
