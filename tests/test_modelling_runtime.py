"""Server preparation freezes two exact sources and a verified modelling closure."""

from __future__ import annotations

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
import yaml
from fastapi import HTTPException

import src.datamodel_workflow.modelling_runtime as runtime
from src.datamodel_workflow import generation_runtime
from src.datamodel_workflow.application_settings import ApplicationSettings
from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.datamodel_snapshots.builder import build_snapshot
from src.datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from src.datamodel_workflow.datamodel_snapshots.models import (
    ArtifactSource,
    ModuleSource,
    PinnedSource,
    git_blob_sha,
)
from src.datamodel_workflow.datamodel_snapshots.resolver import (
    ArtifactRequest,
    ModuleRequest,
    SourceRequest,
)
from src.datamodel_workflow.generation.context import CompletionSelection
from src.datamodel_workflow.generation.examples import Example, ExampleSelection
from src.datamodel_workflow.generation.prompts import (
    PersonalPromptChoice,
    bundled_annotation_prompt,
    bundled_modelling_prompt,
)
from src.datamodel_workflow.generation.request_tools import execute_request_tool
from src.datamodel_workflow.knowledge import KnowledgeConfig, ModuleOwnership
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.config import ModellingConfig, WorkflowConfig
from src.datamodel_workflow.threads.models import ThreadScope

COMMIT = "a" * 40
IRI = "https://example.test/model#"


def _pinned(path: str, text: str) -> PinnedSource:
    content = text.encode("utf-8")
    return PinnedSource(
        repository="owner/model", commit_sha=COMMIT, path=path,
        content=content, expected_blob_sha=git_blob_sha(content),
    )


def _fixture(monkeypatch: pytest.MonkeyPatch, *, prompt_tools: bool = False,
             similar_examples: bool = False,
             annotate: bool = False, target_shapes_path: str = "shapes.ttl",
             personal_prompt: str | None = None):
    tbox = _pinned("core.ttl", (
        f"@prefix m: <{IRI}> . "
        "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
        "m: a owl:Ontology . m:Person a owl:Class ; rdfs:label \"Person\" ."
    ))
    shapes = _pinned("shapes.ttl", "@prefix sh: <http://www.w3.org/ns/shacl#> .")
    cqs = _pinned("cqs.json", json.dumps({
        "schema_version": 1, "module_id": "core", "cqs": [],
    }))
    guidelines = _pinned("guidelines.md", (
        "### Kategorie: Names\n#### Label: Person" if annotate
        else "Keep unresolved identity explicit."
    ))
    artifacts = tuple(
        ArtifactSource(role=role, source=source)
        for role, source in (("shapes", shapes), ("cqs", cqs), ("guidelines", guidelines))
    )
    build = build_snapshot(
        root_module_ids=("core",),
        modules=(ModuleSource(module_id="core", ontology_iri=IRI,
                              tbox=tbox, artifacts=artifacts),),
    )
    prompt = bundled_modelling_prompt()
    if prompt_tools or annotate or similar_examples:
        parsed = yaml.safe_load(prompt)
        if prompt_tools or similar_examples:
            parsed["stages"][0]["tools"] = [
                *(["term_search"] if prompt_tools else []),
                *(["similar_examples"] if similar_examples else []),
            ]
        if annotate:
            parsed["stages"].insert(0, yaml.safe_load(bundled_annotation_prompt())["stages"][0])
            parsed["stages"][1]["depends_on"] = ["annotate"]
            parsed["stages"][1]["messages"][-1]["template"] += "\n{stage.annotate.output}"
        prompt = yaml.safe_dump(parsed)
    prompt_file = _pinned("modelling.yaml", prompt)
    files = {item.path: item for item in (tbox, shapes, cqs, guidelines, prompt_file)}
    if personal_prompt is not None:
        personal = _pinned("prompts/personal/colleague/rg_modelling_v1.yaml", personal_prompt)
        files[personal.path] = personal

    class Source:
        def read_pinned_file(self, repository: str, commit_sha: str, path: str) -> PinnedSource:
            assert repository == "owner/model" and commit_sha == COMMIT
            return files[path]

    resolver = SimpleNamespace(
        source=Source(), resolve=lambda **kwargs: SimpleNamespace(build=build),
    )
    monkeypatch.setattr(runtime, "SnapshotResolver", lambda source: resolver)
    monkeypatch.setattr(runtime, "get_snapshot_source", lambda: None)

    async def load(identifiers, scope: ThreadScope, settings: ApplicationSettings):
        loaded = []
        for identifier in identifiers:
            parts = ("Header " + identifier, "Entry " + identifier)
            text = "\n".join(parts)
            loaded.append((document_reference(
                project_id=scope.project_id, corpus_id=settings.project.corpus_id,
                document_id=identifier, revision=utf8_sha256(text), text=text,
            ), parts))
        return tuple(loaded)

    monkeypatch.setattr(runtime, "load_thread_documents", load)
    def source(path: str) -> SourceRequest:
        return SourceRequest("owner/model", "commit", COMMIT, path)
    settings = ApplicationSettings(
        snapshot_catalog=SnapshotCatalog(
            root_module_ids=("core",),
            modules=(ModuleRequest(
                module_id="core", ontology_iri=IRI, tbox=source("core.ttl"),
                artifacts=tuple(ArtifactRequest(role, source(item.path))
                                for role, item in (("shapes", shapes), ("cqs", cqs),
                                                   ("guidelines", guidelines))),
            ),),
        ),
        workflow=WorkflowConfig(
            knowledge=KnowledgeConfig(modules=(ModuleOwnership(
                module_id="core", ontology_iri=IRI, repository="owner/model",
                path="core.ttl", owned_namespaces=(IRI,),
            ),)),
            modelling=ModellingConfig(
                target_module_id="core", target_shapes_path=target_shapes_path,
                prompt_source=source("modelling.yaml"),
                example_task="annotation" if similar_examples else None,
            ),
        ),
    )
    return settings, build


@pytest.mark.asyncio
async def test_personal_modelling_recipe_is_frozen_at_selected_revision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    content = bundled_modelling_prompt().replace(
        "Help a historian develop a model", "Help a researcher develop a model",
    )
    settings, _ = _fixture(monkeypatch, personal_prompt=content)
    prepared = await runtime.prepare_modelling_request(
        document_ids=("first",), intent="Model the people.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
        personal_prompt=PersonalPromptChoice(
            owner_id="colleague", set_id="rg_modelling_v1", commit_sha=COMMIT,
        ),
    )
    assert prepared.prompt_source.scope == "personal"
    assert prepared.prompt_source.owner_id == "colleague"
    assert prepared.prompt_source.path == "prompts/personal/colleague/rg_modelling_v1.yaml"
    assert prepared.prompt_yaml == content
    assert prepared.prompt_sha256 == utf8_sha256(content)


@pytest.mark.asyncio
async def test_two_sources_empty_cq_catalogue_and_frozen_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    settings, build = _fixture(monkeypatch, prompt_tools=True)
    prepared = await runtime.prepare_modelling_request(
        document_ids=("first", "second"), intent="Model the people.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
    )
    inputs = prepared.inputs
    assert len(inputs.sources) == 2
    assert inputs.sources[1].segments[1].segment_id == "subentry-1"
    assert inputs.sources[1].text[inputs.sources[1].segments[1].start:] == "Entry second"
    assert inputs.base.cqs == ()
    assert inputs.example_selection_reason == "no_accepted_examples_requested"
    assert inputs.base.closure_sha256 == build.closure_sha256
    assert {item.path for item in inputs.shape_modules} == {"shapes.ttl"}
    assert inputs.target_module_path == "core.ttl"
    tools = runtime.rebuild_modelling_tool_context(prepared)
    assert tools is not None
    assert tools.index.identity_sha256 == inputs.index_identity_sha256
    assert tools.sources == inputs.sources


@pytest.mark.asyncio
async def test_preflight_requires_configured_core(monkeypatch: pytest.MonkeyPatch) -> None:
    del monkeypatch
    with pytest.raises(HTTPException, match="Configure Core"):
        await runtime.prepare_modelling_request(
            document_ids=("first",), intent="Model people.", branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            scope=ThreadScope(project_id="rg", owner_id="operator"),
            settings=ApplicationSettings(),
        )


@pytest.mark.asyncio
async def test_shared_executor_persists_test_provider_modelling_draft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch)
    prepared = await runtime.prepare_modelling_request(
        document_ids=("first", "second"), intent="Model the people.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
    )
    content, valid = await generation_runtime.WorkflowExecutor(1)(
        prepared.model_dump(mode="json")
    )
    assert content["kind"] == "datamodel"
    assert content["status"] == "needs_review"
    assert content["assistant_messages"]
    assert valid is False


def test_modelling_capability_is_independent_of_annotation_prompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch)
    capabilities = generation_runtime.thread_capabilities(settings)
    assert capabilities["annotation_ready"] is False
    assert capabilities["datamodel_generation_ready"] is True
    assert capabilities["datamodel_reasons"] == []


@pytest.mark.asyncio
async def test_annotation_first_prepares_each_exact_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch, annotate=True)
    prepared = await runtime.prepare_modelling_request(
        document_ids=("first", "second"), intent="Model the people.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
    )
    assert [item.source_id for item in prepared.inputs.annotation_sources] == [
        item.source_id for item in prepared.inputs.sources
    ]
    assert all(item.allowed_labels == ("Person",) for item in prepared.inputs.annotation_sources)
    assert prepared.inputs.annotation_sources[1].subentries[0].start == len("Header second") + 1


@pytest.mark.asyncio
async def test_explicit_new_shape_path_can_create_first_owned_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch, target_shapes_path="new-shapes.ttl")
    prepared = await runtime.prepare_modelling_request(
        document_ids=("first",), intent="Model the people.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
    )
    assert prepared.inputs.target_shapes_path == "new-shapes.ttl"
    assert {item.path for item in prepared.inputs.shape_modules} == {"shapes.ttl"}


@pytest.mark.asyncio
async def test_shape_target_cannot_replace_other_artifact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch, target_shapes_path="guidelines.md")
    with pytest.raises(HTTPException, match="conflicts with pinned Core artifacts"):
        await runtime.prepare_modelling_request(
            document_ids=("first",), intent="Model the people.", branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
        )


@pytest.mark.asyncio
async def test_source_aliases_do_not_change_when_selection_is_reordered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch)
    common = {
        "intent": "Model the people.", "branch": "main",
        "selection": CompletionSelection(provider="test", model="test"),
        "scope": ThreadScope(project_id="rg", owner_id="operator"),
        "settings": settings,
    }
    first = await runtime.prepare_modelling_request(
        document_ids=("first", "second"), **common,
    )
    reversed_run = await runtime.prepare_modelling_request(
        document_ids=("second", "first"), **common,
    )
    aliases = {
        item.document.document_id: item.source_id for item in first.inputs.sources
    }
    assert aliases == {
        item.document.document_id: item.source_id for item in reversed_run.inputs.sources
    }
    assert len(set(aliases.values())) == 2


@pytest.mark.asyncio
async def test_similar_examples_are_selected_once_then_replayed_from_frozen_inputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, build = _fixture(monkeypatch, similar_examples=True)
    accepted_text = "Reviewed annotation"
    accepted_document = document_reference(
        project_id="rg", corpus_id="rg", document_id="accepted",
        revision=utf8_sha256(accepted_text), text=accepted_text,
    )
    accepted_output = {"type": "Person"}
    calls = []

    async def select(**kwargs):
        calls.append(kwargs)
        assert kwargs["branch"] == "main" and kwargs["task"] == "annotation"
        assert kwargs["scope"].project_id == "rg"
        assert kwargs["snapshot_sha256"] == build.closure_sha256
        assert {document.document_id for document, _ in kwargs["queries"]} == {
            "first", "second",
        }
        return ExampleSelection((Example(
            document=accepted_document, source_text=accepted_text,
            accepted_output=accepted_output,
            snapshot_sha256=build.closure_sha256, score=0.9,
        ),))

    monkeypatch.setattr(runtime, "load_workflow_examples", select)
    prepared = await runtime.prepare_modelling_request(
        document_ids=("first", "second"), intent="Model the people.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
    )
    accepted_output["type"] = "Changed later"
    assert len(calls) == 1
    assert prepared.inputs.examples[0].accepted_output == {"type": "Person"}
    context = runtime.rebuild_modelling_tool_context(prepared)
    assert context is not None and context.examples == prepared.inputs.examples
    assert context.example_task == prepared.inputs.example_task == "annotation"
    assert context.resolved_references == {
        item.document.document_id: item.source_id for item in prepared.inputs.sources
    }
    visible = execute_request_tool(
        "similar_examples", {}, replace(context, enabled_tools=("similar_examples",)),
    )
    assert visible["task"] == "annotation"
    assert visible["examples"][0]["accepted_output"]["text"] == '{"type": "Person"}'
