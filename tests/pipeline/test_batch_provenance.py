"""Batch delegates ordinary runs and provenance uses recorded actors and inputs."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

import pytest
from pydantic import BaseModel
from rdflib import Literal
from rdflib.namespace import DCTERMS, PROV, RDF

from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import SegmentRef, document_reference
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.pipeline.results import external_input_aliases
from datamodel_workflow.pipeline.batch import BatchPorts, BatchService
from datamodel_workflow.pipeline.models import (
    AutomationPolicy,
    Checkpoint,
    PreparedRun,
    PreparedStep,
    Recipe,
    RecipeStep,
)
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.pipeline.context import _input_facts
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.steps.registry import ResultCodec, StepRegistry, StepSpec


class TextResult(BaseModel):
    text: str


async def check(value, frame):
    return StageReport(valid=True)


def fixtures():
    ref = document_reference(
        project_id="p", corpus_id="c", document_id="d", revision="1", text="x"
    )
    document = SourceDocument(
        source_id="s",
        document=ref,
        text="x",
        segments=(SegmentRef(document=ref, segment_id="s", start=0, end=1),),
    )
    recipe = Recipe(
        id="custom",
        source=PromptSource(
            repository="a/b", commit_sha="a" * 40, path="r.yaml", scope="default"
        ),
        steps=(RecipeStep(id="act", kind="custom"),),
    )
    prepared = PreparedRun(
        run_id="run",
        scope=ThreadScope(project_id="p", owner_id="owner"),
        recipe=recipe,
        recipe_sha256=json_sha256(recipe.model_dump(mode="json")),
        snapshot=DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
        documents=(document,),
        steps=(PreparedStep(id="act", kind="custom"),),
        selection=CompletionSelection(provider="test", model="test"),
        limits=RunLimits(),
        automation=AutomationPolicy(),
        input_sha256="c" * 64,
    )
    prepared = prepared.model_copy(
        update={"input_sha256": json_sha256(_input_facts(prepared))}
    )
    return recipe, document, prepared


@pytest.mark.asyncio
async def test_batch_prepares_all_documents_then_starts_ordinary_runs():
    recipe, document, prepared = fixtures()
    events = []

    async def prepare(recipe_value, documents, automation):
        assert recipe_value is recipe and documents == (document,)
        events.append("prepare")
        return prepared

    async def start(run):
        assert run is prepared
        events.append("start")
        return run.run_id

    service = BatchService(BatchPorts(prepare, start))
    assert (
        await service.start_batch(recipe, (document,) * 3, AutomationPolicy())
        == ("run",) * 3
    )
    assert events == ["prepare"] * 3 + ["start"] * 3


def test_provenance_uses_registry_and_recorded_actor_without_model_inference():
    _, _, prepared = fixtures()
    codec = ResultCodec("text", TextResult, "custom-result")
    registry = StepRegistry(
        {"custom": StepSpec("custom", "human", {}, (), codec, check)}
    )
    report = StageReport(valid=True)
    checkpoint = Checkpoint(
        run_id="run",
        input_sha256=prepared.input_sha256,
        ordinal=0,
        step_id="act",
        result=codec.encode("act", TextResult(text="fact"), report),
        report=report,
        actor_id="historian",
        actor_mode="person",
        created_at="2026-10-01T00:00:00Z",
        calls_used=0,
        estimated_tokens_used=0,
        elapsed_seconds=0,
    )
    graph = build_provenance(
        prepared, (checkpoint,), registry, bounded_executor=run_bounded
    )
    assert len(list(graph.subjects(RDF.type, PROV.Plan))) == 1
    assert len(list(graph.subjects(RDF.type, PROV.Person))) == 1
    assert not list(graph.subjects(RDF.type, PROV.SoftwareAgent))
    assert list(graph.subjects(DCTERMS.type, Literal("custom-result")))
    assert len(list(graph.triples((None, PROV.used, None)))) == 4
    assert set(graph) == set(
        build_provenance(
            prepared, (checkpoint,), registry, bounded_executor=run_bounded
        )
    )


@pytest.mark.asyncio
async def test_resolver_rechecks_authority_and_preserves_saved_reference():
    from datamodel_workflow.core.errors import InvalidRequest
    from datamodel_workflow.pipeline.results import (
        ResultPorts,
        ResultResolver,
        StoredResult,
    )

    _, _, prepared = fixtures()
    codec = ResultCodec("text", TextResult, "custom-result")
    registry = StepRegistry(
        {"custom": StepSpec("custom", "human", {}, (), codec, check)}
    )
    result = codec.encode("act", TextResult(text="saved"), StageReport(valid=True))
    documents = tuple(source.document for source in prepared.documents)
    loaded = StoredResult(
        result, prepared.scope, prepared.snapshot.closure_sha256, documents
    )
    checked = []

    async def read(reference, scope):
        return loaded

    async def check_sources(scope, refs):
        checked.append((scope, refs))

    resolver = ResultResolver(registry, ResultPorts(read, check_sources))
    assert (
        await resolver.resolve(
            result.reference,
            prepared.scope,
            prepared.snapshot.closure_sha256,
            documents,
        )
        is result
    )
    assert checked == [(prepared.scope, documents)]
    with pytest.raises(InvalidRequest) as error:
        await resolver.resolve(result.reference, prepared.scope, "d" * 64, documents)
    assert error.value.code == "pipeline.result_snapshot"


@pytest.mark.asyncio
async def test_runtime_result_lookup_restores_authoritative_historical_context():
    from datamodel_workflow.core.artifacts import SavedArtifactOrigin
    from datamodel_workflow.runtime.pipeline_results import PipelineResults
    from datamodel_workflow.steps.models import StepServices
    from datamodel_workflow.threads.pipeline import (
        CheckpointBody,
        PipelineItem,
        PreparedBody,
        RecipeThread,
    )

    _, _, prepared = fixtures()
    codec = ResultCodec("text", TextResult, "custom-result")
    registry = StepRegistry(
        {"custom": StepSpec("custom", "human", {}, (), codec, check)}
    )
    report = StageReport(valid=True)
    result = codec.encode("act", TextResult(text="saved"), report)
    origin = SavedArtifactOrigin(
        thread_id="thread",
        attempt_id="run",
        item_id="run:act",
        stage_id="act",
        sha256=result.reference.sha256,
    )
    result = result.model_copy(
        update={"reference": result.reference.model_copy(update={"origin": origin})}
    )
    checkpoint = Checkpoint(
        run_id="run",
        input_sha256=prepared.input_sha256,
        ordinal=0,
        step_id="act",
        result=result,
        report=report,
        actor_id="owner",
        actor_mode="person",
        created_at="2026-10-01T00:00:00Z",
        calls_used=0,
        estimated_tokens_used=0,
        elapsed_seconds=0,
    )
    pointer = PreparedBody(
        run_id="run",
        payload_sha256="a" * 64,
        input_sha256=prepared.input_sha256,
        closure_sha256=prepared.snapshot.closure_sha256,
    )
    thread = RecipeThread(
        **prepared.scope.model_dump(),
        thread_id="thread",
        branch="main",
        recipe_id="custom",
        revision=1,
        status="complete",
        prepared=pointer,
        items=(
            PipelineItem(
                sequence=1,
                created_at=checkpoint.created_at,
                actor_id="owner",
                body=pointer,
            ),
            PipelineItem(
                sequence=2,
                created_at=checkpoint.created_at,
                actor_id="owner",
                body=CheckpointBody(
                    run_id="run", ordinal=0, item_id="run:act", payload_sha256="b" * 64
                ),
            ),
        ),
    )

    class Store:
        async def get(self, thread_id, scope):
            assert thread_id == "thread" and scope == prepared.scope
            return thread

        async def prepared_for(self, selected):
            assert selected.prepared == pointer
            return prepared

        async def checkpoints(self, selected):
            return (checkpoint,)

    accessed = []

    async def access(scope, documents):
        accessed.extend(documents)

    results = PipelineResults(Store(), registry, access)
    loaded = await results.lookup(result.reference, prepared.scope)
    assert loaded.result == result
    assert accessed == [prepared.documents[0].document]
    frame = await results.checking_frame(
        result.reference, prepared.scope, StepServices(lambda *args, **kwargs: None)
    )
    assert frame.context == prepared.steps[0].context
    assert frame.inputs == {}
    mismatched = result.reference.model_copy(
        update={"origin": origin.model_copy(update={"item_id": "run:other"})}
    )
    from datamodel_workflow.core.errors import ResourceNotFound

    with pytest.raises(ResourceNotFound):
        await results.lookup(mismatched, prepared.scope)


@pytest.mark.asyncio
@pytest.mark.parametrize("failing", [None, 150])
async def test_two_hundred_members_are_all_accounted_for_before_any_start(failing):
    recipe, document, prepared = fixtures()
    started = []
    validated = []

    async def prepare(recipe_value, documents, automation):
        index = len(validated) + len(started)
        if index == failing:
            raise InvalidRequest("Source unavailable", code="pipeline.source_scope")
        validated.append(index)
        return prepared.model_copy(update={"run_id": f"run-{index}"})

    async def validate(values):
        assert len(values) == 200

    async def start(run):
        started.append(run.run_id)
        return run.run_id

    service = BatchService(BatchPorts(prepare, start, validate_prepared=validate))
    if failing is not None:
        with pytest.raises(InvalidRequest):
            await service.start_batch(recipe, (document,) * 200, AutomationPolicy())
        assert started == []
        return
    results = await service.start_batch(recipe, (document,) * 200, AutomationPolicy())
    assert results == tuple(f"run-{index}" for index in range(200))
    assert started == list(results)


def test_alias_normalization_preserves_generic_values_and_rejects_duplicates():
    assert external_input_aliases({"model": 1, "external.cqs": 2}) == {
        "external.model": 1,
        "external.cqs": 2,
    }
    with pytest.raises(InvalidRequest) as error:
        external_input_aliases({"model": 1, "external.model": 2})
    assert error.value.code == "pipeline.external_input_alias_duplicate"
