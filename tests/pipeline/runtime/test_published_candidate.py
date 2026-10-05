"""Published model authority binds exact pilot production without granting acceptance."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.artifacts import ArtifactRef, SavedArtifactOrigin
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.release import (
    ExtractionAuthority,
    PublishedCandidate,
)
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.pipeline.context import prepare, verify_prepared
from datamodel_workflow.pipeline.models import RecipeStep, Checkpoint
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.pipeline.results import StoredResult
from datamodel_workflow.pipeline.models import PrepareCommand
from datamodel_workflow.runtime import pipeline
from datamodel_workflow.runtime import pipeline_context
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.pipeline_release import (
    PipelineRelease,
    ReleasePreparation,
)
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.steps.kinds.extract import model_contract
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepFrame, StepServices
from tests.support.extraction import extraction_source
from tests.support.extraction_release import release_fixture, extraction_proposal


def candidate_fixture():
    release = release_fixture()
    origin = ArtifactRef(
        producer_id="model",
        kind="model",
        sha256="9" * 64,
        origin=SavedArtifactOrigin(
            thread_id="model-thread",
            attempt_id="model-run",
            item_id="model-run:model",
            stage_id="model",
            sha256="9" * 64,
        ),
    )
    contract = prepare_candidate(
        release.candidate.contract,
        model_origin=origin,
        recipe_source=release.recipe_source,
        execution_policy=release.candidate.execution_policy,
    )
    return PublishedCandidate(
        **{
            name: getattr(release, name)
            for name in ExtractionAuthority.model_fields
            if name != "candidate"
        },
        candidate=contract,
    )


@pytest.mark.asyncio
async def test_candidate_persistence_is_idempotent_and_hash_checked():
    candidate = candidate_fixture()
    scope = ThreadScope(project_id=candidate.project_id, owner_id=candidate.owner_id)
    collection = SimpleNamespace(insert_one=AsyncMock(), find_one=AsyncMock())
    results = SimpleNamespace(
        registry=REGISTRY, lookup=AsyncMock(return_value=SimpleNamespace(documents=()))
    )
    service = PipelineRelease(
        {"extraction_candidates": collection}, results, run_bounded
    )
    preparation = ReleasePreparation(
        candidate.candidate,
        candidate.publication,
        candidate.policy_source,
        candidate.mapping_source,
        candidate.recipe_source,
    )
    reference = await service.freeze_candidate(scope, candidate.branch, preparation)
    row = collection.insert_one.await_args.args[0]
    collection.insert_one.side_effect = DuplicateKeyError("same immutable hash")
    collection.find_one.return_value = row
    assert (
        await service.freeze_candidate(scope, candidate.branch, preparation)
        == reference
    )
    loaded = await service.load_candidate(reference, scope)
    assert REGISTRY.codec("candidate").decode(loaded.result) == candidate
    assert loaded.snapshot_sha256 == candidate.candidate.contract.closure_sha256
    assert (
        "review" not in loaded.result.payload
        and "release_sha256" not in loaded.result.payload
    )
    collection.find_one.return_value = {
        **row,
        "envelope": candidate.model_copy(update={"branch": "other"}).model_dump_json(),
    }
    with pytest.raises(IntegrityViolation):
        await service.load_candidate(reference, scope)


@pytest.mark.asyncio
async def test_candidate_lookup_rechecks_original_source_access():
    candidate = candidate_fixture()
    scope = ThreadScope(project_id=candidate.project_id, owner_id=candidate.owner_id)
    result = REGISTRY.codec("candidate").encode(
        "published_candidate", candidate, StageReport(valid=True)
    )
    denied = InvalidRequest("Source permission revoked", code="corpus.source_access")
    results = SimpleNamespace(registry=REGISTRY, lookup=AsyncMock(side_effect=denied))
    collection = SimpleNamespace(
        find_one=AsyncMock(
            return_value={
                "branch": candidate.branch,
                "envelope": candidate.model_dump_json(),
            }
        )
    )
    service = PipelineRelease(
        {"extraction_candidates": collection}, results, run_bounded
    )
    with pytest.raises(InvalidRequest, match="revoked"):
        await service.load_candidate(result.reference, scope)
    results.lookup.assert_awaited_once_with(candidate.candidate.model_origin, scope)
    collection.find_one.assert_awaited_once_with(
        {"_id": result.reference.sha256, **scope.model_dump()}
    )


@pytest.mark.asyncio
async def test_candidate_preparation_preserves_contract_and_allows_only_human_tail_changes(
    monkeypatch,
):
    candidate = candidate_fixture()
    scope = ThreadScope(project_id=candidate.project_id, owner_id=candidate.owner_id)
    result = REGISTRY.codec("candidate").encode(
        "published_candidate", candidate, StageReport(valid=True)
    )
    settings = ApplicationSettings(project={"project_id": candidate.project_id})
    monkeypatch.setattr(pipeline_context, "get_snapshot_source", lambda: None)
    monkeypatch.setattr(pipeline_context, "snapshot_resolver", lambda _source: None)
    document = extraction_source()
    snapshot, providers = await pipeline_context.build_context(
        settings, scope, (document,), bound_inputs={"external.model": result}
    )
    source = candidate.recipe_source
    assert source is not None
    recipe = load_recipe(
        source.content.decode(),
        PromptSource(
            repository=source.repository,
            commit_sha=source.commit_sha,
            path=source.path,
            scope="default",
        ),
    )
    steps = list(recipe.steps)
    steps.insert(
        -1, RecipeStep(id="review", kind="review", inputs={"target": "extract"})
    )
    steps[-1] = steps[-1].model_copy(
        update={"inputs": {**steps[-1].inputs, "review": "review"}}
    )
    recipe = recipe.model_copy(update={"id": "pilot", "steps": tuple(steps)})
    policy = candidate.candidate.execution_policy
    assert policy is not None
    prepared = await prepare(
        recipe,
        (document,),
        {"external.model": result},
        None,
        scope,
        snapshot,
        None,
        policy.limits,
        providers,
        registry=REGISTRY,
        temperature=policy.temperature,
    )
    verify_prepared(prepared)
    service = PipelineRelease(None, SimpleNamespace(registry=REGISTRY), run_bounded)
    await service.check_candidate_preparation(prepared, candidate)
    producer = next(step for step in prepared.steps if step.id == "extract")
    frame = StepFrame({"model": result}, producer.context, StepServices(run_bounded))
    assert model_contract(frame) == candidate.candidate.contract
    assert prepared.limits == policy.limits
    changed = producer.model_copy(update={"tools": ("corpus_search",)})
    with pytest.raises(InvalidRequest) as failure:
        await service.check_candidate_preparation(
            prepared.model_copy(update={"steps": (changed, *prepared.steps[1:])}),
            candidate,
        )
    assert failure.value.code == "pipeline.pilot_recipe_changed"
    with pytest.raises(InvalidRequest) as failure:
        await service.check_candidate_preparation(
            prepared.model_copy(update={"temperature": 0.3}), candidate
        )
    assert failure.value.code == "pipeline.pilot_execution_changed"
    service.results.checking_frame = AsyncMock(return_value=frame)
    with pytest.raises(InvalidRequest) as failure:
        await service._authority(prepared, result, candidate.branch)
    assert failure.value.code == "pipeline.accept_release"
    preparation = ReleasePreparation(
        candidate.candidate,
        candidate.publication,
        candidate.policy_source,
        candidate.mapping_source,
        candidate.recipe_source,
    )
    reference = ArtifactRef(producer_id="extract", kind="extraction", sha256="a" * 64)
    await service._check_pilot_execution(prepared, frame, reference, preparation)
    changed_policy = candidate.policy_source.model_copy(
        update={"path": "different-policy.json"}
    )
    with pytest.raises(InvalidRequest) as failure:
        await service._check_pilot_execution(
            prepared,
            frame,
            reference,
            ReleasePreparation(
                candidate.candidate,
                candidate.publication,
                changed_policy,
                candidate.mapping_source,
                candidate.recipe_source,
            ),
        )
    assert failure.value.code == "pipeline.pilot_candidate"


@pytest.mark.asyncio
async def test_canonical_preparation_uses_candidate_before_current_recipe_or_snapshot(
    monkeypatch,
):
    candidate = candidate_fixture()
    scope = ThreadScope(project_id=candidate.project_id, owner_id=candidate.owner_id)
    result = REGISTRY.codec("candidate").encode(
        "published_candidate", candidate, StageReport(valid=True)
    )
    source = candidate.recipe_source
    assert source is not None
    recipe = load_recipe(
        source.content.decode(),
        PromptSource(
            repository=source.repository,
            commit_sha=source.commit_sha,
            path=source.path,
            scope="default",
        ),
    )
    resolver = SimpleNamespace(
        lookup=AsyncMock(
            return_value=StoredResult(
                result, scope, candidate.candidate.contract.closure_sha256, ()
            )
        ),
        resolve=AsyncMock(return_value=result),
    )
    runtime = pipeline.PipelineRuntime.__new__(pipeline.PipelineRuntime)
    runtime.settings = ApplicationSettings(project={"project_id": scope.project_id})
    runtime.registry = REGISTRY
    runtime.store = SimpleNamespace(
        database=None, blobs=SimpleNamespace(put_blob=AsyncMock(return_value="a" * 64))
    )
    runtime.release = PipelineRelease(
        None, SimpleNamespace(registry=REGISTRY), run_bounded
    )
    monkeypatch.setattr(runtime, "_require", AsyncMock())
    monkeypatch.setattr(pipeline, "resolve_branch_context", AsyncMock())
    monkeypatch.setattr(
        pipeline, "load_current_project_revision", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(
        pipeline, "build_result_resolver", lambda *_args: (resolver, runtime.release)
    )
    monkeypatch.setattr(pipeline_context, "get_snapshot_source", lambda: None)
    monkeypatch.setattr(pipeline_context, "snapshot_resolver", lambda _source: None)
    thread = pipeline.RecipeThread(
        thread_id="pilot",
        recipe_id=recipe.id,
        branch=candidate.branch,
        owner_id=scope.owner_id,
        project_id=scope.project_id,
        status="draft",
        revision=1,
        items=(),
    )
    prepared = await runtime._prepare_for(
        thread,
        PrepareCommand(
            recipe_id=recipe.id,
            selection=CompletionSelection(provider="test", model="test"),
            input_references={"external.model": result.reference},
        ),
        (extraction_source(),),
    )
    verify_prepared(prepared)
    assert prepared.recipe == recipe
    assert prepared.bound_inputs == {"external.model": result}
    assert prepared.limits == candidate.candidate.execution_policy.limits
    resolver.lookup.assert_awaited_once_with(result.reference, scope)
    from datamodel_workflow.extraction.models import ExtractionProposal
    from datamodel_workflow.routes.pipeline_views import extraction

    proposal = ExtractionProposal.model_validate_json(
        json.dumps(extraction_proposal(prepared.documents[0]))
    )
    output = REGISTRY.codec("extraction").encode(
        "extract", proposal, StageReport(valid=True)
    )
    checkpoint = Checkpoint(
        run_id=prepared.run_id,
        input_sha256=prepared.input_sha256,
        ordinal=0,
        step_id="extract",
        result=output,
        report=output.report,
        actor_id="test",
        actor_mode="software",
        created_at="2026-01-01T00:00:00Z",
        calls_used=0,
        estimated_tokens_used=0,
        elapsed_seconds=0,
    )
    view = extraction(proposal, checkpoint, prepared)
    assert view.candidate_sha256 == candidate.candidate.candidate_sha256


@pytest.mark.asyncio
async def test_candidate_honors_initial_exact_personal_recipe_source(monkeypatch):
    candidate = candidate_fixture()
    source = candidate.recipe_source
    assert source is not None
    selected = PromptSource(
        repository=source.repository,
        commit_sha="c" * 40,
        path=f"prompts/personal/{candidate.owner_id}/pilot.yaml",
        scope="personal",
        owner_id=candidate.owner_id,
    )
    settings = ApplicationSettings(
        project={"project_id": candidate.project_id},
        workflow={
            "prompt_source": {
                "repository": source.repository,
                "ref_type": "commit",
                "ref_name": source.commit_sha,
                "path": source.path,
            }
        },
    )
    content = source.content.decode().replace("id: extraction", "id: pilot", 1)

    def read(exact):
        assert exact == selected
        return content

    monkeypatch.setattr(pipeline, "read_pinned_prompt", read)
    runtime = pipeline.PipelineRuntime.__new__(pipeline.PipelineRuntime)
    thread = pipeline.RecipeThread(
        thread_id="pilot",
        recipe_id="pilot",
        recipe_source=selected,
        branch=candidate.branch,
        owner_id=candidate.owner_id,
        project_id=candidate.project_id,
        status="draft",
        revision=1,
        items=(),
    )
    actual = await runtime._pinned_recipe(
        thread, PrepareCommand(recipe_id="pilot"), settings, release=candidate
    )
    assert actual.id == "pilot" and actual.source == selected
