"""Released preparation consumes reviewed recipe bytes and mapping authority."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.release import release_identity
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.pipeline.context import ContextRequest, verify_prepared
from datamodel_workflow.pipeline.models import RecipeStep
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.pipeline.results import StoredResult
from datamodel_workflow.pipeline.models import PrepareCommand
from datamodel_workflow.runtime import pipeline, pipeline_context
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.threads.pipeline import RecipeThread
from tests.support.extraction import extraction_source
from tests.support.extraction_release import pinned_release_source, release_fixture


@pytest.fixture
def released_recipe_boundary(monkeypatch):
    release = release_fixture()
    pinned = release.recipe_source
    source = PromptSource(
        repository=pinned.repository,
        commit_sha=pinned.commit_sha,
        path=pinned.path,
        scope="default",
    )
    expected = load_recipe(pinned.content.decode(), source)
    thread = RecipeThread(
        project_id=release.project_id,
        owner_id=release.owner_id,
        thread_id="released-run",
        branch=release.branch,
        recipe_id=expected.id,
        revision=1,
        status="draft",
        items=(),
    )
    settings = ApplicationSettings(project={"project_id": release.project_id})
    runtime = pipeline.PipelineRuntime.__new__(pipeline.PipelineRuntime)
    configured = Mock(side_effect=AssertionError("Current recipe must not be selected"))
    reader = Mock(side_effect=AssertionError("Frozen recipe must not be fetched again"))
    monkeypatch.setattr(runtime, "recipe_source_for", configured)
    monkeypatch.setattr(pipeline, "read_pinned_prompt", reader)
    return runtime, thread, settings, release, expected, configured, reader


@pytest.mark.asyncio
@pytest.mark.parametrize("explicit_source", (False, True))
async def test_release_recipe_uses_exact_frozen_bytes_without_current_configuration(
    released_recipe_boundary, explicit_source
):
    runtime, thread, settings, release, expected, configured, reader = (
        released_recipe_boundary
    )
    command = PrepareCommand(
        recipe_id=expected.id,
        recipe_source=expected.source if explicit_source else None,
    )
    resolved = await runtime._pinned_recipe(thread, command, settings, release=release)
    assert resolved == expected
    assert resolved.source == expected.source
    configured.assert_not_called()
    reader.assert_not_called()


@pytest.mark.asyncio
async def test_preparation_resolves_release_before_selecting_the_reviewed_recipe(
    monkeypatch, released_recipe_boundary
):
    runtime, thread, settings, release, expected, configured, reader = (
        released_recipe_boundary
    )
    authority = REGISTRY.codec("release").encode(
        "release", release, StageReport(valid=True)
    )
    scope = ThreadScope(project_id=release.project_id, owner_id=release.owner_id)
    resolver = SimpleNamespace(
        lookup=AsyncMock(
            return_value=StoredResult(
                authority, scope, release.candidate.contract.closure_sha256, ()
            )
        ),
        resolve=AsyncMock(return_value=authority),
    )
    runtime.settings, runtime.registry = settings, REGISTRY
    runtime.store = SimpleNamespace(
        database=None,
        blobs=SimpleNamespace(put_blob=AsyncMock(return_value="a" * 64)),
    )
    monkeypatch.setattr(runtime, "_require", AsyncMock())
    monkeypatch.setattr(pipeline, "resolve_branch_context", AsyncMock())
    monkeypatch.setattr(
        pipeline, "load_current_project_revision", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(
        pipeline, "build_result_resolver", lambda *_args: (resolver, None)
    )
    monkeypatch.setattr(pipeline_context, "get_snapshot_source", lambda: None)
    monkeypatch.setattr(pipeline_context, "snapshot_resolver", lambda _source: None)
    command = PrepareCommand(
        recipe_id=expected.id,
        selection=CompletionSelection(provider="test", model="test"),
        bound_inputs={"model": authority},
    )
    prepared = await runtime._prepare_for(thread, command, (extraction_source(),))
    verify_prepared(prepared)
    assert prepared.recipe == expected
    assert prepared.bound_inputs == {"external.model": authority}
    assert prepared.limits == release.candidate.execution_policy.limits
    resolver.lookup.assert_awaited_once_with(authority.reference, scope)
    configured.assert_not_called()
    reader.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changed",
    (
        {"repository": "other/repository"},
        {"commit_sha": "c" * 40},
        {"path": "changed.yaml"},
    ),
)
async def test_release_recipe_rejects_a_conflicting_explicit_source(
    released_recipe_boundary, changed
):
    runtime, thread, settings, release, expected, configured, reader = (
        released_recipe_boundary
    )
    command = PrepareCommand(
        recipe_id=expected.id,
        recipe_source=expected.source.model_copy(update=changed),
    )
    with pytest.raises(InvalidRequest) as rejected:
        await runtime._pinned_recipe(thread, command, settings, release=release)
    assert rejected.value.code == "pipeline.release_recipe"
    configured.assert_not_called()
    reader.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("frozen_mapping", (False, True))
async def test_release_mapping_provider_uses_only_the_reviewed_mapping(
    monkeypatch, frozen_mapping
):
    release = release_fixture()
    mapping = MappingRecipe(
        recipe_id="reviewed-people",
        revision="reviewed-r1",
        subject_namespace="https://example.test/instances/",
        class_iri="https://example.test/Person",
        class_evidence_segment_id="whole",
        class_rationale="Reviewed classification of the source person",
        fields=(
            MappingField(
                segment_id="whole",
                predicate_iri="http://www.w3.org/2000/01/rdf-schema#label",
                rationale="Reviewed source label",
            ),
        ),
    )
    if frozen_mapping:
        policy = release.candidate.execution_policy.model_copy(
            update={
                "mapping_recipe": mapping,
                "mapping_recipe_source": pinned_release_source(
                    "reviewed-mapping.json", mapping.model_dump_json().encode()
                ),
            }
        )
        candidate = prepare_candidate(
            release.candidate.contract,
            model_origin=release.candidate.model_origin,
            recipe_source=release.candidate.recipe_source,
            execution_policy=policy,
        )
        release = release.model_copy(update={"candidate": candidate})
        release = release.model_copy(
            update={"release_sha256": release_identity(release)}
        )
    settings = ApplicationSettings(
        project={"project_id": release.project_id},
        workflow={
            "extraction": {
                "mapping_recipe_source": {
                    "repository": "current/mapping",
                    "ref_type": "commit",
                    "ref_name": "a" * 40,
                    "path": "current-mapping.json",
                }
            }
        },
    )
    reader = Mock()
    reader.read_pinned_file.side_effect = AssertionError(
        "Current mapping must not be read"
    )
    monkeypatch.setattr(pipeline_context, "get_snapshot_source", lambda: reader)
    monkeypatch.setattr(
        pipeline_context,
        "snapshot_resolver",
        lambda source: SimpleNamespace(source=source),
    )
    scope = ThreadScope(project_id=release.project_id, owner_id=release.owner_id)
    documents = (extraction_source(),)
    authority = REGISTRY.codec("release").encode(
        "release", release, StageReport(valid=True)
    )
    snapshot, providers = await pipeline_context.build_context(
        settings, scope, documents, bound_inputs={"external.model": authority}
    )
    assert snapshot.closure_sha256 == release.candidate.contract.closure_sha256
    request = ContextRequest(
        RecipeStep(id="map", kind="map"), documents, scope, snapshot, {}
    )
    if frozen_mapping:
        result = MappingRecipe.model_validate_json(
            json.dumps(await providers["mapping"](request))
        )
        assert result == mapping
    else:
        with pytest.raises(InvalidRequest) as rejected:
            await providers["mapping"](request)
        assert rejected.value.code == "pipeline.release_mapping"
    reader.read_pinned_file.assert_not_called()
