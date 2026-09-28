"""Server preparation freezes two exact sources and a verified modelling closure."""

from __future__ import annotations

from dataclasses import replace

import pytest
import yaml
from fastapi import HTTPException

import src.datamodel_workflow.runtime.modelling as runtime
from src.datamodel_workflow.runtime import generation as generation_runtime
from src.datamodel_workflow.application_settings import ApplicationSettings
from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.corpus.config import CorpusSearchPolicy
from src.datamodel_workflow.generation.context import CompletionSelection, WorkflowContextChoice
from src.datamodel_workflow.generation.examples import Example, ExampleSelection
from src.datamodel_workflow.generation.prompts import (
    PersonalPromptChoice,
    bundled_modelling_prompt,
)
from src.datamodel_workflow.generation.request_tools import execute_request_tool
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.models import ThreadScope
from tests.support.modelling_runtime import (
    COMMIT,
)
from tests.support.modelling_runtime import (
    modelling_runtime_fixture as _fixture,
)
from tests.support.modelling import typed_modelling_recipe


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("version", "markers", "chosen_count", "requested", "error"),
    [
        (2, ("{examples:2}",), None, 2, None),
        (2, ("{examples}",), 0, None, None),
        (2, ("{examples:2}", "{examples}"), 0, 2, None),
        (2, ("{examples:2}", "{examples}"), 3, 3, None),
        (2, ("{examples:2}",), 0, None, "recipe controls"),
        (2, ("{examples:6}",), None, None, "installed workflow limit"),
        (1, ("{examples:2}",), 3, 3, None),
        (1, ("{examples:2}",), 0, None, None),
    ],
)
async def test_recipe_example_pool_respects_v2_markers_and_v1_legacy_count(
    monkeypatch: pytest.MonkeyPatch, version: int, markers: tuple[str, ...],
    chosen_count: int | None, requested: int | None, error: str | None,
) -> None:
    recipe = yaml.safe_load(
        typed_modelling_recipe() if version == 2 else bundled_modelling_prompt()
    )
    recipe["stages"][0]["messages"][-1]["template"] += "\n" + "\n".join(markers)
    settings, _ = _fixture(
        monkeypatch, similar_examples=True,
        personal_prompt=yaml.safe_dump(recipe, sort_keys=False),
    )
    selected_counts: list[int] = []

    async def select(**kwargs):
        selected_counts.append(kwargs["max_examples"])
        return ExampleSelection((), reason="no_accepted_examples",
                                requested_count=kwargs["max_examples"])

    monkeypatch.setattr(runtime, "load_workflow_examples", select)
    options = dict(
        document_ids=("first",), intent="Model the people.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
        personal_prompt=PersonalPromptChoice(
            owner_id="colleague", set_id=recipe["id"], commit_sha=COMMIT,
        ),
        context_choice=(WorkflowContextChoice(example_count=chosen_count)
                        if chosen_count is not None else None),
    )
    if error is not None:
        with pytest.raises(ValueError, match=error):
            await runtime.prepare_modelling_request(**options)
        assert not selected_counts
        return
    prepared = await runtime.prepare_modelling_request(**options)
    assert selected_counts == ([requested] if requested is not None else [])
    assert prepared.inputs.example_requested_count == requested
    if chosen_count == 0 and requested is None:
        assert prepared.inputs.example_selection_reason == "disabled_by_context_choice"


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
async def test_context_choice_is_frozen_without_changing_legacy_input_hash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch)
    arguments = dict(
        document_ids=("first",), intent="Model Person evidence.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
    )
    legacy = await runtime.prepare_modelling_request(**arguments)
    assert "context_choice" not in legacy.inputs.model_dump(mode="json")
    assert '"context_choice"' not in legacy.inputs.model_dump_json()
    assert "corpus_search_policy" not in legacy.inputs.model_dump(mode="json")
    assert '"corpus_search_policy"' not in legacy.inputs.model_dump_json()
    assert legacy.input_sha256 == utf8_sha256(legacy.inputs.model_dump_json())
    choice = WorkflowContextChoice(
        knowledge_mode="ranked", example_count=0, interpretation_allowed=False,
    )
    selected = await runtime.prepare_modelling_request(**arguments, context_choice=choice)
    assert selected.inputs.context_choice == choice
    assert selected.inputs.example_selection_reason == "disabled_by_context_choice"
    assert selected.inputs.interpretation_allowed is False
    assert "Person" in selected.inputs.context_text
    assert selected.inputs.model_dump(mode="json")["context_choice"] == choice.model_dump()
    assert selected.input_sha256 != legacy.input_sha256


@pytest.mark.asyncio
async def test_search_recipe_requires_installed_policy_and_freezes_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recipe = yaml.safe_load(bundled_modelling_prompt())
    recipe["stages"][0]["tools"] = ["corpus_search"]
    settings, _ = _fixture(monkeypatch, personal_prompt=yaml.safe_dump(recipe))
    arguments = dict(
        document_ids=("first",), intent="Model the people.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        personal_prompt=PersonalPromptChoice(
            owner_id="colleague", set_id=recipe["id"], commit_sha=COMMIT,
        ),
    )
    with pytest.raises(HTTPException) as denied:
        await runtime.prepare_modelling_request(**arguments, settings=settings)
    assert denied.value.status_code == 409
    modelling = settings.workflow.modelling
    assert modelling is not None
    configured = settings.model_copy(update={"workflow": settings.workflow.model_copy(
        update={"modelling": modelling.model_copy(update={
            "corpus_search": CorpusSearchPolicy(),
        })},
    )})
    prepared = await runtime.prepare_modelling_request(**arguments, settings=configured)
    assert prepared.inputs.corpus_search_policy == CorpusSearchPolicy()
    assert prepared.inputs.tool_mode == "emulated"
    assert "corpus_search_policy" in prepared.inputs.model_dump(mode="json")


@pytest.mark.asyncio
async def test_context_choice_cannot_raise_example_or_interpretation_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch)
    arguments = dict(
        document_ids=("first",), intent="Model Person evidence.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
    )
    with pytest.raises(ValueError, match="installed workflow limit"):
        await runtime.prepare_modelling_request(
            **arguments, context_choice=WorkflowContextChoice(example_count=6),
        )
    with pytest.raises(ValueError, match="not allowed"):
        await runtime.prepare_modelling_request(
            **arguments, context_choice=WorkflowContextChoice(interpretation_allowed=True),
        )
    with pytest.raises(ValueError, match="does not request accepted examples"):
        await runtime.prepare_modelling_request(
            **arguments, context_choice=WorkflowContextChoice(example_count=1),
        )


@pytest.mark.asyncio
async def test_two_sources_empty_cq_catalogue_and_frozen_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    settings, build = _fixture(monkeypatch, prompt_tools=True)
    prepared = await runtime.prepare_modelling_request(
        document_ids=("first", "second"), intent="Model the people.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
    )
    inputs = prepared.inputs
    assert inputs.tool_mode == "emulated"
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
async def test_core_without_artifacts_uses_explicit_new_shape_and_cq_paths(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(
        monkeypatch, core_only=True, target_shapes_path="new-shapes.ttl",
        target_cqs_path="new-cqs.json",
    )
    prepared = await runtime.prepare_modelling_request(
        document_ids=("first",), intent="Model the people.", branch="main",
        selection=CompletionSelection(provider="test", model="test"),
        scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
    )
    assert prepared.inputs.base.cqs == ()
    assert prepared.inputs.base.cq_catalogues == {}
    assert prepared.inputs.shape_modules == ()
    assert prepared.inputs.target_shapes_path == "new-shapes.ttl"
    assert prepared.inputs.target_cqs_path == "new-cqs.json"


@pytest.mark.asyncio
async def test_core_without_catalogue_requires_explicit_new_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch, core_only=True)
    with pytest.raises(ValueError, match="explicit owned path"):
        await runtime.prepare_modelling_request(
            document_ids=("first",), intent="Model the people.", branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            scope=ThreadScope(project_id="rg", owner_id="operator"), settings=settings,
        )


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
    from src.datamodel_workflow.threads.worker import ExecutionContext

    content, valid = await generation_runtime.WorkflowExecutor(1)(
        prepared.model_dump(mode="json"), ExecutionContext("operator", "thread", "attempt", "claim"),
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
    assert capabilities["saved_extraction_ready"] is False
    assert capabilities["saved_extraction_reasons"] == ["extraction_unconfigured"]
    assert capabilities["max_batch_documents"] == settings.workflow.max_batch_documents
    assert capabilities["context_options"]["max_example_count"] == settings.workflow.max_examples
    assert capabilities["context_options"]["default_example_count"] is None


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
async def test_annotation_starter_cannot_prepare_without_installed_core_labels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(
        monkeypatch, annotate=True,
        guidelines_text="Keep unresolved identity explicit.",
    )
    with pytest.raises(ValueError, match="annotation guidelines contain no label headings"):
        await runtime.prepare_modelling_request(
            document_ids=("first",), intent="Model the people.", branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            scope=ThreadScope(project_id="rg", owner_id="operator"),
            settings=settings,
        )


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
    accepted_text = "Alice"
    accepted_document = document_reference(
        project_id="rg", corpus_id="rg", document_id="accepted",
        revision=utf8_sha256(accepted_text), text=accepted_text,
    )
    accepted_output = {
        "section_spans": [[0, len(accepted_text)]],
        "draft": {"header": [{"type": "Person", "value": "Alice",
                             "start": 0, "end": 5}], "subentries": []},
        "report": {"valid": True, "issues": []},
    }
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
    accepted_output["draft"]["header"][0]["value"] = "Changed later"
    assert len(calls) == 1
    assert prepared.inputs.examples[0].accepted_output["draft"]["header"][0]["value"] == "Alice"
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
    assert '"value": "Alice"' in visible["examples"][0]["accepted_output"]["text"]
