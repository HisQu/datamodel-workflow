"""Run tools use consumed revisions and the single checkpointed execution path."""

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from gta.completion import (
    CompletionResponse,
    CompletionService,
    Message,
    MockAdapter,
    ToolCall,
)

from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.datamodel.snapshots.models import (
    ManifestArtifact,
    SnapshotManifest,
)
from datamodel_workflow.generation.request_tools import execute_request_tool
from datamodel_workflow.knowledge.config import KnowledgeConfig
from datamodel_workflow.pipeline.models import RecordedRun
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime import pipeline_context
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.pipeline_tools import PipelineTools
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepServices
from tests.pipeline.fixtures import (
    EX,
    SCOPE,
    SOURCE,
    ontology_context,
    prepared,
    source_document,
)
from tests.support.knowledge import frozen_guidelines


@pytest.mark.asyncio
async def test_guideline_only_tools_do_not_require_or_read_ontology():
    frozen = await prepared(REGISTRY, name="annotation")
    guidelines = frozen_guidelines()
    step = frozen.steps[0].model_copy(
        update={
            "tools": ("guideline_lookup",),
            "context": {"guidelines": guidelines.model_dump(mode="json")},
        }
    )
    tools = PipelineTools(None, "main")(frozen, step)
    assert tools.context.index is None
    result = execute_request_tool(
        "guideline_lookup", {"query": "petition"}, tools.context
    )
    assert result["revision_sha256"] == guidelines.revision_sha256


@pytest.mark.asyncio
@pytest.mark.parametrize("consumed", [True, False])
async def test_guideline_provider_records_only_consumed_sources(monkeypatch, consumed):
    context = ontology_context()
    guidelines = frozen_guidelines()
    manifest = SnapshotManifest.model_validate_json(context.base.manifest_json)
    module = manifest.modules[0]
    manifest = manifest.model_copy(
        update={
            "modules": (
                module.model_copy(
                    update={
                        "artifacts": (
                            *module.artifacts,
                            ManifestArtifact(
                                role="guidelines", source=guidelines.sources[0]
                            ),
                        ),
                    }
                ),
            )
        }
    )
    base = replace(
        context.base,
        manifest_json=manifest.model_dump_json().encode(),
        closure_sha256=manifest.closure_sha256,
    )
    resolved = (
        base,
        manifest,
        context.shape_modules,
        guidelines.text if consumed else "",
    )

    async def catalog(*_args):
        return resolved

    monkeypatch.setattr(pipeline_context, "get_snapshot_source", lambda: None)
    monkeypatch.setattr(
        pipeline_context, "snapshot_resolver", lambda _source: SimpleNamespace()
    )
    monkeypatch.setattr(pipeline_context, "_catalog_base", catalog)
    monkeypatch.setattr(
        pipeline_context,
        "_authority_base",
        lambda *_args: None if consumed else resolved,
    )
    settings = ApplicationSettings(
        project={"project_id": "project", "corpus_id": "corpus"}
    )
    _, providers = await pipeline_context.build_context(
        settings, SCOPE, (source_document(),)
    )
    frozen = GuidelinesContext.model_validate_json(
        json.dumps(await providers["guidelines"](None))
    )
    assert frozen.sources == (guidelines.sources if consumed else ())
    assert frozen.revision_sha256 == (guidelines.revision_sha256 if consumed else None)


@pytest.mark.asyncio
async def test_lookup_checkpoint_replays_without_refetch_or_repeating_calls():
    context = ontology_context().model_copy(
        update={
            "tool_context_budget": 100_000,
            "knowledge_config": KnowledgeConfig(
                modules=(
                    {
                        "module_id": "core",
                        "ontology_iri": EX + "ontology",
                        "repository": "owner/model",
                        "path": "core.ttl",
                        "owned_namespaces": (EX,),
                    },
                )
            ),
        }
    )
    recipe = bundled_recipe("annotation", SOURCE)
    recipe = recipe.model_copy(
        update={
            "steps": (
                recipe.steps[0].model_copy(
                    update={"tools": ("term_axioms", "guideline_lookup")}
                ),
                *recipe.steps[1:],
            )
        }
    )
    frozen = await prepared(
        REGISTRY,
        name="annotation",
        recipe=recipe,
        context=context,
        extra_context={
            "guidelines": frozen_guidelines(
                "#### Label: Person\nUse exact personal names."
            )
        },
    )
    adapter = MockAdapter(
        [
            CompletionResponse(
                message=Message(
                    role="assistant",
                    tool_calls=(
                        ToolCall(
                            id="axiom",
                            name="term_axioms",
                            arguments={"iri": EX + "Person"},
                        ),
                        ToolCall(
                            id="guideline",
                            name="guideline_lookup",
                            arguments={"query": "person"},
                        ),
                    ),
                )
            ),
            CompletionResponse(
                message=Message(
                    role="assistant",
                    content='Header:\nEntities: [Person: "Alice"]\nSubentries:',
                )
            ),
        ]
    )
    factory = PipelineTools(SimpleNamespace(), "main")
    first_tools = factory(frozen, frozen.steps[0])
    assert (
        factory(frozen, frozen.steps[0]).context.ontology
        is first_tools.context.ontology
    )
    assert len(factory.axiom_indexes) == 1
    checkpoints = []

    async def save(checkpoint):
        checkpoints.append(checkpoint)

    def ports(selected):
        return RunPorts(
            REGISTRY,
            build_provider_execution(CompletionService(adapter)),
            StepServices(run_bounded),
            save,
            tools=lambda step: factory(selected, step),
        )

    result = await run(frozen, ports(frozen))
    assert result.status == "paused"
    saved = checkpoints[0]
    assert saved.report.valid and saved.calls_used == len(saved.usage_by_call) == 2
    replies = {
        item.tool_call_id: json.loads(item.content)
        for item in saved.transcript
        if item.role == "tool"
    }
    assert EX + "Person" in replies["axiom"]["content"]
    assert (
        replies["guideline"]["revision_sha256"]
        == frozen.steps[0].context["guidelines"]["revision_sha256"]
    )
    recording = RecordedRun.model_validate_json(
        RecordedRun(prepared=frozen, checkpoints=(saved,)).model_dump_json()
    )
    replayed = await run(
        recording.prepared, ports(recording.prepared), resume=recording.checkpoints
    )
    assert replayed.status == "paused" and len(adapter.requests) == 2
