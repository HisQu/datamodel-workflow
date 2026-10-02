"""Portable history reads enforce current access without running or rewriting it."""

from copy import deepcopy

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.runtime.settings.application import (
    ApplicationSettings,
    load_application_settings,
)
from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.core.completion import Message, SessionState, ToolCall, Usage
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.generation.context import GenerationTurn
from datamodel_workflow.generation.search import SearchHit, SearchReceipt
from datamodel_workflow.pipeline.recording import verified_recorded_results
from datamodel_workflow.pipeline.models import (
    Checkpoint,
    RecordedRun,
    Recipe,
    RecipeStep,
)
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.routes.pipeline import create_pipeline_router
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.threads.pipeline import CheckpointBody
from tests.pipeline.fixtures import (
    Database,
    SCOPE,
    SOURCE,
    ontology_context,
    prepared,
    source_document,
)


def client(service, scope=SCOPE):
    app = FastAPI()

    async def factory():
        return service

    def owner():
        return scope

    app.include_router(create_pipeline_router(service_factory=factory, scope=owner))
    return TestClient(app)


def settings():
    return ApplicationSettings(
        project={
            "project_id": "project",
            "corpus_id": "corpus",
            "corpus_policy": {"read_user_ids": ["owner"]},
        }
    )


async def stored_run(frozen, *, checkpoint=None, configuration=None, database=None):
    database = database if database is not None else Database()
    store = PipelineStore(database)
    thread = await store.enqueue(frozen, branch="main")
    if checkpoint is not None:
        address = await store.blobs.put_blob(checkpoint.model_dump_json().encode())
        thread = await store.append(
            thread,
            CheckpointBody(
                run_id=frozen.run_id,
                ordinal=checkpoint.ordinal,
                item_id=f"{frozen.run_id}:{checkpoint.step_id}",
                payload_sha256=address,
            ),
            actor_id="owner",
        )
    return PipelineRuntime(store, configuration or settings(), REGISTRY), thread


def checkpoint(frozen, *, result=None, transcript=(), turns=()):
    report = result.report if result is not None else StageReport(valid=False)
    return Checkpoint(
        run_id=frozen.run_id,
        input_sha256=frozen.input_sha256,
        ordinal=0,
        step_id=frozen.steps[0].id,
        result=result,
        report=report,
        actor_id="owner",
        actor_mode="software",
        created_at="2026-10-02T00:00:00Z",
        transcript=transcript,
        turns=turns,
        usage_by_call=(Usage(input_tokens=7, output_tokens=3),),
        calls_used=2,
        estimated_tokens_used=10,
        elapsed_seconds=1,
    )


def visible(monkeypatch, denied=()):
    seen = []

    async def visibility(_repository, scope, references):
        seen.extend(references)
        return set(references) - set(denied)

    monkeypatch.setattr(CorpusRepository, "visible_references", visibility)
    return seen


@pytest.mark.asyncio
async def test_recording_selects_historical_preparation_and_never_writes_or_calls_provider(
    monkeypatch,
):
    frozen = await prepared(REGISTRY, name="annotation")
    result = REGISTRY.codec("annotations").encode(
        "annotate", AnnotationDraft(header=(), subentries=()), StageReport(valid=True)
    )
    saved = checkpoint(frozen, result=result)
    service, thread = await stored_run(frozen, checkpoint=saved)
    newer = await prepared(
        REGISTRY, name="annotation", documents=(source_document("later"),)
    )
    await service.store.save_prepared(thread, newer)
    before = deepcopy(service.store.database)
    seen = visible(monkeypatch)

    def forbidden(*args, **kwargs):
        pytest.fail("Recording read attempted a write or provider/prompt call")

    for collection in service.store.database.values():
        monkeypatch.setattr(collection, "insert_one", forbidden)
        monkeypatch.setattr(collection, "find_one_and_update", forbidden)
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.read_pinned_prompt", forbidden
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.build_provider_execution", forbidden
    )
    http = client(service)
    response = http.get(
        f"/api/runs/{thread.thread_id}/recording", params={"run_id": frozen.run_id}
    )
    assert response.status_code == 200, response.text
    bundle = RecordedRun.model_validate_json(response.text)
    assert bundle.prepared == frozen and bundle.checkpoints == (saved,)
    assert seen == [frozen.documents[0].document]
    latest = http.get(f"/api/runs/{thread.thread_id}/recording")
    assert latest.status_code == 200
    assert latest.json()["prepared"]["run_id"] == newer.run_id
    assert latest.json()["checkpoints"] == []
    assert "calls_used" not in latest.json()
    assert {
        name: collection.rows
        for name, collection in service.store.database.items()
        if collection.rows
    } == {
        name: collection.rows for name, collection in before.items() if collection.rows
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "scope",
    [
        ThreadScope(project_id="project", owner_id="other"),
        ThreadScope(project_id="other", owner_id="owner"),
    ],
)
async def test_recording_keeps_owner_and_project_private_before_loading_blobs(
    monkeypatch, scope
):
    frozen = await prepared(REGISTRY, name="annotation")
    service, thread = await stored_run(frozen)

    def forbidden(*args, **kwargs):
        pytest.fail("Foreign recording reached blobs or source access")

    monkeypatch.setattr(service.store, "prepared_for", forbidden)
    monkeypatch.setattr(CorpusRepository, "visible_references", forbidden)
    response = client(service, scope).get(f"/api/runs/{thread.thread_id}/recording")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "not_found"


@pytest.mark.asyncio
async def test_foreign_attempt_is_not_found_inside_the_owned_thread(monkeypatch):
    frozen = await prepared(REGISTRY, name="annotation")
    service, thread = await stored_run(frozen)

    def forbidden(*args, **kwargs):
        pytest.fail("Unknown attempt reached immutable blob loading")

    monkeypatch.setattr(service.store, "prepared_for", forbidden)
    response = client(service).get(
        f"/api/runs/{thread.thread_id}/recording", params={"run_id": "foreign-attempt"}
    )
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "not_found"


@pytest.mark.asyncio
async def test_recording_rechecks_current_revocation_on_every_read(
    monkeypatch, tmp_path
):
    path = tmp_path / "project.yml"
    path.write_text(
        "project:\n  project_id: project\n  corpus_id: corpus\n  corpus_policy:\n    read_user_ids: [owner]\n",
        encoding="utf-8",
    )
    configuration = load_application_settings(environ={}, config_files=[path])
    frozen = await prepared(REGISTRY, name="annotation")
    service, thread = await stored_run(frozen, configuration=configuration)
    visible(monkeypatch)
    http = client(service)
    assert http.get(f"/api/runs/{thread.thread_id}/recording").status_code == 200
    path.write_text(
        "project:\n  project_id: project\n  corpus_id: corpus\n  corpus_policy:\n    read_user_ids: []\n",
        encoding="utf-8",
    )
    response = http.get(f"/api/runs/{thread.thread_id}/recording")
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "corpus_read_denied"


@pytest.mark.asyncio
@pytest.mark.parametrize("source_location", ["material", "discovered"])
async def test_recording_rechecks_material_and_discovered_source_visibility(
    monkeypatch, source_location
):
    extra = source_document("extra").model_copy(update={"source_id": "extra"})
    recipe = bundled_recipe("annotation", SOURCE)
    context = ontology_context()
    transcript = ()
    if source_location == "material":
        recipe = recipe.model_copy(update={"materials": {"reference": extra.document}})
    else:
        policy = CorpusSearchPolicy()
        context = context.model_copy(update={"corpus_search_policy": policy})
        recipe = recipe.model_copy(
            update={
                "steps": (
                    recipe.steps[0].model_copy(update={"tools": ("corpus_search",)}),
                    *recipe.steps[1:],
                )
            }
        )
        receipt = SearchReceipt(
            project_id="project",
            corpus_id="corpus",
            query="Alice",
            normalized_query="Alice",
            limit=policy.default_results,
            visibility_version=1,
            candidate_count=1,
            candidate_cap=policy.candidate_cap,
            incomplete=False,
            hits=(SearchHit(source=extra, score=1),),
        )
        transcript = (
            Message(
                role="assistant",
                tool_calls=(
                    ToolCall(
                        id="search", name="corpus_search", arguments={"query": "Alice"}
                    ),
                ),
            ),
            Message(
                role="tool", tool_call_id="search", content=receipt.model_dump_json()
            ),
        )
    frozen = await prepared(REGISTRY, name="annotation", recipe=recipe, context=context)
    saved = checkpoint(frozen, transcript=transcript)
    service, thread = await stored_run(frozen, checkpoint=saved)
    seen = visible(monkeypatch)
    http = client(service)
    assert http.get(f"/api/runs/{thread.thread_id}/recording").status_code == 200
    assert extra.document in seen
    visible(monkeypatch, denied=(extra.document,))
    response = http.get(f"/api/runs/{thread.thread_id}/recording")
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_recording_removes_replay_state_from_all_message_homes_and_roundtrips(
    monkeypatch,
):
    frozen = await prepared(REGISTRY, name="annotation")
    state = SessionState(
        version=1,
        provider="test",
        model="test",
        connection_mode="api",
        data={"key": "DO_NOT_EXPORT", "grant": "DO_NOT_EXPORT"},
    )
    hidden = Message(role="assistant", provider_state=state)
    answer = Message(role="assistant", content="Visible answer", provider_state=state)
    turn = GenerationTurn(
        messages=(hidden, answer),
        raw_response="Visible answer",
        assistant_message=answer,
        usage=Usage(input_tokens=7, output_tokens=3),
        report=StageReport(valid=False),
    )
    saved = checkpoint(frozen, transcript=(hidden, answer), turns=(turn,))
    service, thread = await stored_run(frozen, checkpoint=saved)
    visible(monkeypatch)
    response = client(service).get(f"/api/runs/{thread.thread_id}/recording")
    assert response.status_code == 200, response.text
    assert "DO_NOT_EXPORT" not in response.text
    bundle = RecordedRun.model_validate_json(response.text)
    verified_recorded_results(bundle, REGISTRY)
    exported = bundle.checkpoints[0]
    assert exported.transcript[0].content == ""
    assert exported.transcript[1].content == "Visible answer"
    assert all(
        message.provider_state is None
        for message in (
            *exported.transcript,
            *exported.turns[0].messages,
            exported.turns[0].assistant_message,
        )
    )
    assert (
        exported.calls_used,
        exported.estimated_tokens_used,
        exported.usage_by_call,
    ) == (saved.calls_used, saved.estimated_tokens_used, saved.usage_by_call)
    assert await service.store.checkpoints(thread) == (saved,)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tamper",
    [
        "input",
        "ordinal",
        "step",
        "result_hash",
        "report",
        "calls_cap",
        "tokens_cap",
        "usage_delta",
        "sampling_count",
        "result_type",
    ],
)
async def test_recording_rejects_corrupt_checkpoint_identity(monkeypatch, tamper):
    frozen = await prepared(REGISTRY, name="annotation")
    result = REGISTRY.codec("annotations").encode(
        "annotate", AnnotationDraft(header=(), subentries=()), StageReport(valid=True)
    )
    saved = checkpoint(frozen, result=result)
    changed = {
        "input": {"input_sha256": "different"},
        "ordinal": {"ordinal": 1},
        "step": {"step_id": "wrong"},
        "result_hash": {
            "result": result.model_copy(
                update={
                    "payload": {
                        "header": [{"type": "Changed", "value": "Alice"}],
                        "subentries": [],
                    }
                }
            )
        },
        "report": {"report": StageReport(valid=False)},
        "calls_cap": {"calls_used": frozen.limits.max_total_provider_calls + 1},
        "tokens_cap": {
            "estimated_tokens_used": frozen.limits.max_total_estimated_tokens + 1
        },
        "usage_delta": {"usage_by_call": (Usage(),) * 3},
        "sampling_count": {"sampling_by_call": (None, None)},
        "result_type": {
            "result": result.model_copy(
                update={
                    "reference": result.reference.model_copy(
                        update={"kind": "decision"}
                    )
                }
            )
        },
    }[tamper]
    corrupt = saved.model_copy(update=changed)
    service, thread = await stored_run(frozen, checkpoint=corrupt)
    visible(monkeypatch)
    with pytest.raises(IntegrityViolation):
        await service.recording(thread.thread_id, SCOPE)


@pytest.mark.asyncio
async def test_recording_rechecks_sources_of_bound_results_using_their_recorded_authority(
    monkeypatch,
):
    original = await prepared(
        REGISTRY, name="annotation", documents=(source_document("bound-origin"),)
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
        steps=(
            RecipeStep(id="review", kind="review", inputs={"target": "external.prior"}),
        ),
        external_inputs={"prior": "annotations"},
    )
    consumer = await prepared(
        REGISTRY, recipe=recipe, bound_inputs={"external.prior": result}
    )
    service, thread = await stored_run(consumer, database=service.store.database)
    seen = visible(monkeypatch)
    http = client(service)
    response = http.get(f"/api/runs/{thread.thread_id}/recording")
    assert response.status_code == 200, response.text
    assert original.documents[0].document in seen
    visible(monkeypatch, denied=(original.documents[0].document,))
    assert http.get(f"/api/runs/{thread.thread_id}/recording").status_code == 403


@pytest.mark.asyncio
async def test_recorded_usage_cannot_decrease_between_ai_and_human_checkpoints():
    frozen = await prepared(REGISTRY, name="annotation")
    result = REGISTRY.codec("annotations").encode(
        "annotate", AnnotationDraft(header=(), subentries=()), StageReport(valid=True)
    )
    first = checkpoint(frozen, result=result)
    failed_review = first.model_copy(
        update={
            "ordinal": 1,
            "step_id": "review",
            "result": None,
            "report": StageReport(valid=False),
            "calls_used": 1,
            "usage_by_call": (),
        }
    )
    with pytest.raises(IntegrityViolation):
        verified_recorded_results(
            RecordedRun(prepared=frozen, checkpoints=(first, failed_review)), REGISTRY
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("sampling", [(), (None,), ("reported",)])
async def test_stored_recording_preserves_reported_and_unknown_sampling(
    monkeypatch, sampling
):
    from datamodel_workflow.core.completion import SamplingSettings

    frozen = await prepared(REGISTRY, name="annotation")
    values = tuple(
        SamplingSettings(temperature=0.4, top_p=0.9, source="model_default")
        if value == "reported"
        else value
        for value in sampling
    )
    saved = checkpoint(frozen).model_copy(update={"sampling_by_call": values})
    service, thread = await stored_run(frozen, checkpoint=saved)
    visible(monkeypatch)
    recorded = await service.recording(thread.thread_id, SCOPE, frozen.run_id)
    loaded = RecordedRun.model_validate_json(recorded.model_dump_json())
    assert loaded.checkpoints[0].sampling_by_call == values
    response = client(service).get(f"/api/runs/{thread.thread_id}/recording")
    assert response.status_code == 200
    assert response.json()["checkpoints"][0]["sampling_by_call"] == [
        value.model_dump(mode="json") if value is not None else None for value in values
    ]
