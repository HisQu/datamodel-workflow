"""Server preparation freezes two exact sources and a verified modelling closure."""

from __future__ import annotations

from datamodel_workflow.runtime.modelling_requests import ModellingRequest

from dataclasses import replace

import pytest
from pydantic import ValidationError
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
import yaml
from fastapi import HTTPException

import datamodel_workflow.runtime.modelling as runtime
from datamodel_workflow.runtime import generation as generation_runtime
from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.generation.context import (
    CompletionSelection,
    WorkflowContextChoice,
)
from datamodel_workflow.generation.examples import (
    AcceptedExampleRevision,
    Example,
    ExampleSelection,
)
from datamodel_workflow.generation.prompts import (
    PersonalPromptChoice,
    PromptSource,
    bundled_annotation_prompt,
    bundled_modelling_prompt,
)
from datamodel_workflow.generation.modelling_render import (
    _values,
    render_modelling_stage_messages,
)
from datamodel_workflow.generation.stages.modelling import (
    PlanProposal,
    ProposedQuestion,
)
from datamodel_workflow.generation.starters import build_starters
from datamodel_workflow.generation.request_tools import execute_request_tool
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.prepared import prepared_evidence_documents
from datamodel_workflow.threads.run_preview import prepared_preview
from tests.support.modelling_runtime import (
    COMMIT,
)
from tests.support.modelling_runtime import (
    modelling_runtime_fixture as _fixture,
)
from tests.support.modelling import typed_modelling_recipe


@pytest.mark.asyncio
async def test_selected_annotation_reads_public_scope_after_fresh_source_grant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from MongoDBAPI import database_connector

    settings, build = _fixture(monkeypatch, annotate=True)
    document = document_reference(
        project_id="rg",
        corpus_id=settings.project.corpus_id,
        document_id="first",
        revision="v1",
        text="Alice",
    )
    source = runtime.source_document(document, ("Alice",))
    content = {
        "draft": {
            "header": [{"type": "Person", "value": "Alice", "start": 0, "end": 5}],
            "subentries": [],
        },
        "report": {"valid": True, "issues": []},
        "section_spans": [[0, 5]],
    }
    database = object()
    calls: list[str] = []
    available = True

    async def get_db(_name: str) -> object:
        return database

    async def check(self, owner_id: str, refs) -> None:
        assert refs == (document,)
        calls.append(f"grant:{owner_id}")

    class Accepted:
        def __init__(self, provided: object, *, bounded_executor) -> None:
            assert provided is database

        async def accepted_many(self, scopes):
            assert len(scopes) == 1
            assert scopes[0].document == document
            assert scopes[0].task == "annotation"
            assert scopes[0].snapshot_sha256 == build.closure_sha256
            calls.append("accepted")
            if not available:
                return [None]
            return [
                {
                    "revision": 3,
                    "content": content,
                    "provenance": {
                        "thread_id": "private-alice-thread",
                        "snapshot": {"closure_sha256": build.closure_sha256},
                    },
                }
            ]

    monkeypatch.setattr(database_connector, "get_db", get_db)
    monkeypatch.setattr(runtime.CurrentCorpusAccess, "require_frozen_sources", check)
    monkeypatch.setattr(runtime, "AcceptanceService", Accepted)
    selected = await runtime._selected_source_annotations(
        (source,),
        branch="main",
        snapshot_sha256=build.closure_sha256,
        scope=ThreadScope(project_id="rg", owner_id="bob"),
        settings=settings,
    )
    assert calls == ["grant:bob", "accepted"]
    assert selected[0].accepted_revision == 3
    assert selected[0].content_sha256 == json_sha256(content)
    assert "private-alice-thread" not in selected[0].model_dump_json()

    available = False
    with pytest.raises(InvalidRequest) as failure:
        await runtime._selected_source_annotations(
            (source,),
            branch="main",
            snapshot_sha256=build.closure_sha256,
            scope=ThreadScope(project_id="rg", owner_id="bob"),
            settings=settings,
        )
    assert failure.value.code == ("modelling.annotation.missing")
    available = True
    content["report"]["valid"] = False
    with pytest.raises(IntegrityViolation) as failure:
        await runtime._selected_source_annotations(
            (source,),
            branch="main",
            snapshot_sha256=build.closure_sha256,
            scope=ThreadScope(project_id="rg", owner_id="bob"),
            settings=settings,
        )
    assert failure.value.code == "integrity_violation"
    content["report"]["valid"] = True

    async def denied(self, owner_id: str, refs) -> None:
        raise CorpusReadAccessDenied("revoked")

    monkeypatch.setattr(runtime.CurrentCorpusAccess, "require_frozen_sources", denied)
    calls.clear()
    with pytest.raises(CorpusReadAccessDenied):
        await runtime._selected_source_annotations(
            (source,),
            branch="main",
            snapshot_sha256=build.closure_sha256,
            scope=ThreadScope(project_id="rg", owner_id="bob"),
            settings=settings,
        )
    assert calls == []


@pytest.mark.asyncio
async def test_prepared_model_consumes_current_accepted_annotations_without_regeneration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from MongoDBAPI import database_connector

    recipe = yaml.safe_load(typed_modelling_recipe())
    recipe["stages"][0]["inputs"] = {"annotations": "prepared.annotations"}
    recipe["stages"][0]["messages"][-1]["template"] += (
        "\nSelected source annotations: {input.annotations}"
    )
    settings, build = _fixture(
        monkeypatch,
        annotate=True,
        personal_prompt=yaml.safe_dump(recipe),
    )
    revision = 1

    async def get_db(_name: str) -> object:
        return object()

    async def check(self, owner_id: str, refs) -> None:
        assert owner_id == "bob" and len(refs) == 2

    class Accepted:
        def __init__(self, _database: object, *, bounded_executor) -> None:
            pass

        async def accepted_many(self, scopes):
            assert len(scopes) == 2
            assert all(
                item.task == "annotation"
                and item.branch == "main"
                and item.snapshot_sha256 == build.closure_sha256
                for item in scopes
            )
            return [
                {
                    "revision": revision,
                    "content": {
                        "draft": {"header": [], "subentries": [[]]},
                        "report": {"valid": True, "issues": []},
                        "section_spans": [
                            [0, len("Header " + item.document.document_id)],
                            [
                                len("Header " + item.document.document_id) + 1,
                                len(
                                    "Header "
                                    + item.document.document_id
                                    + "\nEntry "
                                    + item.document.document_id
                                ),
                            ],
                        ],
                    },
                    "provenance": {
                        "snapshot": {"closure_sha256": build.closure_sha256}
                    },
                }
                for item in scopes
            ]

    async def no_index(**_kwargs):
        raise AssertionError(
            "accepted source annotation must not load the example index"
        )

    monkeypatch.setattr(database_connector, "get_db", get_db)
    monkeypatch.setattr(runtime.CurrentCorpusAccess, "require_frozen_sources", check)
    monkeypatch.setattr(runtime, "AcceptanceService", Accepted)
    monkeypatch.setattr(runtime, "load_workflow_examples", no_index)

    first = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first", "second"),
            intent="Model these people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            personal_prompt=PersonalPromptChoice(
                owner_id="colleague",
                set_id=recipe["id"],
                commit_sha=COMMIT,
            ),
        ),
        scope=ThreadScope(project_id="rg", owner_id="bob"),
        settings=settings,
    )
    assert [
        item.accepted_revision for item in first.inputs.reuse.selected_annotations
    ] == [1, 1]
    assert [stage.stage_id for stage in prepared_preview(first).stages] == [
        "plan",
        "model_a",
        "replan",
        "model_b",
    ]
    messages = prepared_preview(first).stages[0].messages
    assert messages is not None
    assert "Header first" in messages[-1].content
    revision = 2
    second = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first", "second"),
            intent="Model these people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            personal_prompt=PersonalPromptChoice(
                owner_id="colleague",
                set_id=recipe["id"],
                commit_sha=COMMIT,
            ),
        ),
        scope=ThreadScope(project_id="rg", owner_id="bob"),
        settings=settings,
    )
    assert second.input_sha256 != first.input_sha256
    assert [
        item.accepted_revision for item in second.inputs.reuse.selected_annotations
    ] == [2, 2]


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
    ],
)
async def test_recipe_example_pool_respects_counts_and_variable_annotation_choice(
    monkeypatch: pytest.MonkeyPatch,
    version: int,
    markers: tuple[str, ...],
    chosen_count: int | None,
    requested: int | None,
    error: str | None,
) -> None:
    recipe = yaml.safe_load(
        typed_modelling_recipe() if version == 2 else bundled_modelling_prompt()
    )
    recipe["stages"][0]["messages"][-1]["template"] += "\n" + "\n".join(markers)
    settings, _ = _fixture(
        monkeypatch,
        similar_examples=True,
        personal_prompt=yaml.safe_dump(recipe, sort_keys=False),
    )
    selected_counts: list[int] = []

    async def select(**kwargs):
        (request,) = kwargs["requests"]
        selected_counts.append(request.count)
        return {
            request.task: ExampleSelection(
                (),
                reason="no_accepted_examples",
                requested_count=request.count,
            )
        }

    monkeypatch.setattr(runtime, "load_workflow_examples", select)

    if error is not None:
        with pytest.raises(InvalidRequest) as failure:
            await runtime.prepare_modelling_request(
                ModellingRequest(
                    document_ids=("first",),
                    intent="Model the people.",
                    branch="main",
                    selection=CompletionSelection(provider="test", model="test"),
                    personal_prompt=PersonalPromptChoice(
                        owner_id="colleague",
                        set_id=recipe["id"],
                        commit_sha=COMMIT,
                    ),
                    context_choice=WorkflowContextChoice(example_count=chosen_count)
                    if chosen_count is not None
                    else None,
                ),
                scope=ThreadScope(project_id="rg", owner_id="operator"),
                settings=settings,
            )
        assert failure.value.code == (
            "modelling.examples.recipe_controlled"
            if error == "recipe controls"
            else "modelling.examples.recipe_limit"
        )
        assert not selected_counts
        return
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            personal_prompt=PersonalPromptChoice(
                owner_id="colleague",
                set_id=recipe["id"],
                commit_sha=COMMIT,
            ),
            context_choice=WorkflowContextChoice(example_count=chosen_count)
            if chosen_count is not None
            else None,
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert selected_counts == ([requested] if requested is not None else [])
    assert prepared.inputs.reuse.example_groups[0].requested_count == (requested or 0)
    if chosen_count == 0 and requested is None:
        assert (
            prepared.inputs.reuse.example_groups[0].selection_reason
            == "disabled_by_context_choice"
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("annotation_marker", "chosen_count", "expected_requests"),
    [
        ("{examples:1}", None, (("annotation", 1), ("datamodel", 1))),
        ("{examples}", 0, (("datamodel", 1),)),
    ],
)
async def test_mixed_legacy_and_model_markers_freeze_both_groups(
    monkeypatch: pytest.MonkeyPatch,
    annotation_marker: str,
    chosen_count: int | None,
    expected_requests: tuple[tuple[str, int], ...],
) -> None:
    recipe = yaml.safe_load(typed_modelling_recipe())
    recipe["stages"][0]["messages"][-1]["template"] += (
        "\n" + annotation_marker + "\n{examples.datamodel:1}"
    )
    settings, _ = _fixture(
        monkeypatch,
        similar_examples=True,
        personal_prompt=yaml.safe_dump(recipe),
    )
    calls = []

    async def select(**kwargs):
        requests = kwargs["requests"]
        calls.append(tuple((request.task, request.count) for request in requests))
        return {
            request.task: ExampleSelection((), requested_count=request.count)
            for request in requests
        }

    monkeypatch.setattr(runtime, "load_workflow_examples", select)
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            personal_prompt=PersonalPromptChoice(
                owner_id="colleague",
                set_id=recipe["id"],
                commit_sha=COMMIT,
            ),
            context_choice=WorkflowContextChoice(example_count=chosen_count)
            if chosen_count is not None
            else None,
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert calls == [expected_requests]
    assert [group.task for group in prepared.inputs.reuse.example_groups] == [
        "annotation",
        "datamodel",
    ]
    if chosen_count == 0:
        assert prepared.inputs.reuse.example_groups[0].requested_count == 0
        assert (
            prepared.inputs.reuse.example_groups[0].selection_reason
            == "disabled_by_context_choice"
        )


@pytest.mark.asyncio
async def test_typed_annotation_marker_selects_without_legacy_fallback_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recipe = yaml.safe_load(typed_modelling_recipe())
    recipe["stages"][0]["messages"][-1]["template"] += (
        "\n{examples}\n{examples.annotation:1}"
    )
    settings, _ = _fixture(
        monkeypatch,
        personal_prompt=yaml.safe_dump(recipe),
        guidelines_text="### Kategorie: Names\n#### Label: Person",
    )
    assert settings.workflow.modelling.example_task is None
    calls = []

    async def select(**kwargs):
        calls.append(
            tuple((request.task, request.count) for request in kwargs["requests"])
        )
        return {"annotation": ExampleSelection((), requested_count=1)}

    monkeypatch.setattr(runtime, "load_workflow_examples", select)
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            personal_prompt=PersonalPromptChoice(
                owner_id="colleague",
                set_id=recipe["id"],
                commit_sha=COMMIT,
            ),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert calls == [(("annotation", 1),)]
    assert prepared.inputs.reuse.example_groups[0].requested_count == 1


@pytest.mark.asyncio
async def test_unconfigured_bare_marker_freezes_reason_without_index(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recipe = yaml.safe_load(typed_modelling_recipe())
    recipe["stages"][0]["messages"][-1]["template"] += "\n{examples}"
    settings, _ = _fixture(monkeypatch, personal_prompt=yaml.safe_dump(recipe))

    async def unexpected_selection(**kwargs):
        raise AssertionError("unconfigured legacy example task must not open the index")

    monkeypatch.setattr(runtime, "load_workflow_examples", unexpected_selection)
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            personal_prompt=PersonalPromptChoice(
                owner_id="colleague",
                set_id=recipe["id"],
                commit_sha=COMMIT,
            ),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert prepared.inputs.reuse.example_groups[0].selection_reason == (
        "accepted_example_task_unconfigured"
    )


@pytest.mark.asyncio
async def test_personal_modelling_recipe_is_frozen_at_selected_revision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    content = bundled_modelling_prompt().replace(
        "Help a historian develop a model",
        "Help a researcher develop a model",
    )
    settings, _ = _fixture(monkeypatch, personal_prompt=content)
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            personal_prompt=PersonalPromptChoice(
                owner_id="colleague",
                set_id="rg_modelling_v1",
                commit_sha=COMMIT,
            ),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert prepared.prompt_source.scope == "personal"
    assert prepared.prompt_source.owner_id == "colleague"
    assert (
        prepared.prompt_source.path == "prompts/personal/colleague/rg_modelling_v1.yaml"
    )
    assert prepared.prompt_yaml == content
    assert prepared.prompt_sha256 == utf8_sha256(content)


@pytest.mark.asyncio
async def test_context_choice_is_frozen_without_changing_legacy_input_hash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch)

    legacy = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model Person evidence.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert "context_choice" not in legacy.inputs.context.model_dump(mode="json")
    assert '"context_choice"' not in legacy.inputs.model_dump_json()
    assert "corpus_search_policy" not in legacy.inputs.evidence.model_dump(mode="json")
    assert '"corpus_search_policy"' not in legacy.inputs.model_dump_json()
    assert legacy.input_sha256 == utf8_sha256(legacy.inputs.model_dump_json())
    choice = WorkflowContextChoice(
        knowledge_mode="ranked",
        example_count=0,
        interpretation_allowed=False,
    )
    selected = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model Person evidence.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            context_choice=choice,
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert selected.inputs.context.context_choice == choice
    assert selected.inputs.reuse.example_groups == ()
    assert selected.inputs.instruction.evidence.interpretation_allowed is False
    assert "Person" in selected.inputs.context.context_text
    assert (
        selected.inputs.model_dump(mode="json")["context"]["context_choice"]
        == choice.model_dump()
    )
    assert selected.input_sha256 != legacy.input_sha256


@pytest.mark.asyncio
async def test_search_recipe_requires_installed_policy_and_freezes_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recipe = yaml.safe_load(bundled_modelling_prompt())
    recipe["stages"][0]["tools"] = ["corpus_search"]
    settings, _ = _fixture(monkeypatch, personal_prompt=yaml.safe_dump(recipe))

    with pytest.raises(HTTPException) as denied:
        await runtime.prepare_modelling_request(
            ModellingRequest(
                document_ids=("first",),
                intent="Model the people.",
                branch="main",
                selection=CompletionSelection(provider="test", model="test"),
                personal_prompt=PersonalPromptChoice(
                    owner_id="colleague",
                    set_id=recipe["id"],
                    commit_sha=COMMIT,
                ),
            ),
            scope=ThreadScope(project_id="rg", owner_id="operator"),
            settings=settings,
        )
    assert denied.value.status_code == 409
    modelling = settings.workflow.modelling
    assert modelling is not None
    configured = settings.model_copy(
        update={
            "workflow": settings.workflow.model_copy(
                update={
                    "modelling": modelling.model_copy(
                        update={
                            "corpus_search": CorpusSearchPolicy(),
                        }
                    )
                },
            )
        }
    )
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            personal_prompt=PersonalPromptChoice(
                owner_id="colleague",
                set_id=recipe["id"],
                commit_sha=COMMIT,
            ),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=configured,
    )
    assert prepared.inputs.evidence.corpus_search_policy == CorpusSearchPolicy()
    assert prepared.inputs.execution.tool_mode == "emulated"
    assert "corpus_search_policy" in prepared.inputs.evidence.model_dump(mode="json")


@pytest.mark.asyncio
async def test_context_choice_cannot_raise_example_or_interpretation_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch)

    with pytest.raises(InvalidRequest) as failure:
        await runtime.prepare_modelling_request(
            ModellingRequest(
                document_ids=("first",),
                intent="Model Person evidence.",
                branch="main",
                selection=CompletionSelection(provider="test", model="test"),
                context_choice=WorkflowContextChoice(example_count=6),
            ),
            scope=ThreadScope(project_id="rg", owner_id="operator"),
            settings=settings,
        )
    assert failure.value.code == ("modelling.examples.limit")
    with pytest.raises(InvalidRequest) as failure:
        await runtime.prepare_modelling_request(
            ModellingRequest(
                document_ids=("first",),
                intent="Model Person evidence.",
                branch="main",
                selection=CompletionSelection(provider="test", model="test"),
                context_choice=WorkflowContextChoice(interpretation_allowed=True),
            ),
            scope=ThreadScope(project_id="rg", owner_id="operator"),
            settings=settings,
        )
    assert failure.value.code == ("modelling.interpretation.forbidden")
    with pytest.raises(InvalidRequest) as failure:
        await runtime.prepare_modelling_request(
            ModellingRequest(
                document_ids=("first",),
                intent="Model Person evidence.",
                branch="main",
                selection=CompletionSelection(provider="test", model="test"),
                context_choice=WorkflowContextChoice(example_count=1),
            ),
            scope=ThreadScope(project_id="rg", owner_id="operator"),
            settings=settings,
        )
    assert failure.value.code == ("modelling.examples.not_requested")


@pytest.mark.asyncio
async def test_two_sources_empty_cq_catalogue_and_frozen_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, build = _fixture(monkeypatch, prompt_tools=True)

    async def unexpected_selection(**kwargs):
        raise AssertionError("recipe without examples must not open the example index")

    monkeypatch.setattr(runtime, "load_workflow_examples", unexpected_selection)
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first", "second"),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    inputs = prepared.inputs
    assert inputs.execution.tool_mode == "emulated"
    assert len(inputs.evidence.sources) == 2
    assert inputs.evidence.sources[1].segments[1].segment_id == "subentry-1"
    assert (
        inputs.evidence.sources[1].text[inputs.evidence.sources[1].segments[1].start :]
        == "Entry second"
    )
    assert inputs.target.base.cqs == ()
    assert inputs.reuse.example_groups == ()
    assert inputs.target.base.closure_sha256 == build.closure_sha256
    assert {item.path for item in inputs.target.shape_modules} == {"shapes.ttl"}
    assert inputs.target.edit.target_module_path == "core.ttl"
    tools = runtime.rebuild_modelling_tool_context(prepared)
    assert tools is not None
    assert tools.index.identity_sha256 == inputs.context.index_identity_sha256
    assert tools.sources == inputs.evidence.sources


@pytest.mark.asyncio
async def test_core_without_artifacts_uses_explicit_new_shape_and_cq_paths(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(
        monkeypatch,
        core_only=True,
        target_shapes_path="new-shapes.ttl",
        target_cqs_path="new-cqs.json",
    )
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert prepared.inputs.target.base.cqs == ()
    assert prepared.inputs.target.base.cq_catalogues == {}
    assert prepared.inputs.target.shape_modules == ()
    assert prepared.inputs.target.edit.target_shapes_path == "new-shapes.ttl"
    assert prepared.inputs.target.edit.target_cqs_path == "new-cqs.json"


@pytest.mark.asyncio
async def test_core_without_catalogue_requires_explicit_new_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch, core_only=True)
    with pytest.raises(ValidationError) as failure:
        await runtime.prepare_modelling_request(
            ModellingRequest(
                document_ids=("first",),
                intent="Model the people.",
                branch="main",
                selection=CompletionSelection(provider="test", model="test"),
            ),
            scope=ThreadScope(project_id="rg", owner_id="operator"),
            settings=settings,
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


@pytest.mark.asyncio
async def test_preflight_requires_configured_core(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    del monkeypatch
    with pytest.raises(HTTPException) as failure:
        await runtime.prepare_modelling_request(
            ModellingRequest(
                document_ids=("first",),
                intent="Model people.",
                branch="main",
                selection=CompletionSelection(provider="test", model="test"),
            ),
            scope=ThreadScope(project_id="rg", owner_id="operator"),
            settings=ApplicationSettings(),
        )
    assert failure.value.status_code == 409


@pytest.mark.asyncio
async def test_shared_executor_persists_test_provider_modelling_draft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch)
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first", "second"),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    from datamodel_workflow.threads.worker import ExecutionContext

    content, valid = await generation_runtime.WorkflowExecutor(1)(
        prepared,
        ExecutionContext("operator", "thread", "attempt", "claim", project_id="rg"),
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
    assert (
        capabilities["context_options"]["max_example_count"]
        == settings.workflow.max_examples
    )
    assert capabilities["context_options"]["default_example_count"] is None


@pytest.mark.asyncio
async def test_composed_starter_freezes_and_renders_both_example_tasks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = PromptSource(
        repository="owner/model",
        commit_sha=COMMIT,
        path="modelling.yaml",
        scope="default",
    )
    starter = build_starters(
        source,
        bundled_modelling_prompt(),
        (
            source.model_copy(update={"path": "annotation.yaml"}),
            bundled_annotation_prompt(),
        ),
    )[0]
    assert starter.id == "rg_ner_opa_v2"
    recipe = starter.prompt_set.model_copy(update={"id": "rg_modelling_v1"})
    settings, build = _fixture(
        monkeypatch,
        annotate=True,
        personal_prompt=yaml.safe_dump(recipe.model_dump(mode="json"), sort_keys=False),
    )
    annotation_text, model_text, auxiliary_text = "Alice", "Bob", "Archive"
    annotation_document = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="accepted-annotation",
        revision=utf8_sha256(annotation_text),
        text=annotation_text,
    )
    model_document = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="accepted-model",
        revision=utf8_sha256(model_text),
        text=model_text,
    )
    auxiliary_document = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="model-auxiliary",
        revision=utf8_sha256(auxiliary_text),
        text=auxiliary_text,
    )
    accepted = AcceptedExampleRevision(
        revision=1,
        thread_id="reviewed",
        attempt_id="attempt",
        draft_item_id="draft",
        draft_revision=1,
        operation_id="share",
    )
    annotation = Example(
        document=annotation_document,
        source_text=annotation_text,
        accepted_output={
            "section_spans": [[0, 5]],
            "draft": {
                "header": [{"type": "Person", "value": "Alice", "start": 0, "end": 5}],
                "subentries": [],
            },
            "report": {"valid": True, "issues": []},
        },
        snapshot_sha256=build.closure_sha256,
        score=0.9,
    )
    model = Example(
        document=model_document,
        source_text=model_text,
        accepted_output={
            "explanation": "Reviewed person design",
            "tbox": "TBox precedent",
            "abox": "ABox precedent",
        },
        snapshot_sha256=build.closure_sha256,
        score=0.8,
        accepted=accepted,
        evidence_documents=(auxiliary_document,),
    )
    calls: list[tuple[tuple[str, int], ...]] = []

    async def select(**kwargs):
        requests = kwargs["requests"]
        calls.append(tuple((request.task, request.count) for request in requests))
        return {
            "annotation": ExampleSelection((annotation,), requested_count=1),
            "datamodel": ExampleSelection((model,), requested_count=1),
        }

    monkeypatch.setattr(runtime, "load_workflow_examples", select)
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            personal_prompt=PersonalPromptChoice(
                owner_id="colleague",
                set_id="rg_modelling_v1",
                commit_sha=COMMIT,
            ),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert calls == [(("annotation", 1), ("datamodel", 1))]
    assert [group.task for group in prepared.inputs.reuse.example_groups] == [
        "annotation",
        "datamodel",
    ]
    assert "example_groups" in prepared.inputs.reuse.model_dump(mode="json")
    assert "examples" not in prepared.inputs.model_dump(mode="json")
    assert auxiliary_document in prepared_evidence_documents(prepared)
    preview = prepared_preview(prepared)
    assert [group.actual_count for group in preview.example_groups] == [1, 1]
    assert preview.example_groups[1].example_sources[0].evidence_documents == (
        auxiliary_document,
    )
    annotation_stage, _plan, model_stage = recipe.stages
    annotation_messages = render_modelling_stage_messages(
        recipe,
        annotation_stage,
        prepared.inputs,
        _values(prepared.inputs),
        source_id=prepared.inputs.evidence.sources[0].source_id,
    )
    plan = PlanProposal(
        summary="Person plan",
        questions=(
            ProposedQuestion(
                id="person",
                question="Who appears?",
                rationale="Trace evidence.",
            ),
        ),
    )
    model_messages = render_modelling_stage_messages(
        recipe,
        model_stage,
        prepared.inputs,
        _values(prepared.inputs),
        artifacts={"plan": plan},
    )
    assert "Alice" in annotation_messages[-1].content
    assert "TBox precedent" not in annotation_messages[-1].content
    assert "TBox precedent" in model_messages[-1].content
    assert "Alice" not in model_messages[-1].content


@pytest.mark.asyncio
async def test_annotation_first_prepares_each_exact_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch, annotate=True)
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first", "second"),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert [item.source_id for item in prepared.inputs.evidence.annotation_sources] == [
        item.source_id for item in prepared.inputs.evidence.sources
    ]
    assert all(
        item.allowed_labels == ("Person",)
        for item in prepared.inputs.evidence.annotation_sources
    )
    assert (
        prepared.inputs.evidence.annotation_sources[1].subentries[0].start
        == len("Header second") + 1
    )


@pytest.mark.asyncio
async def test_annotation_starter_cannot_prepare_without_installed_core_labels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(
        monkeypatch,
        annotate=True,
        guidelines_text="Keep unresolved identity explicit.",
    )
    frozen_state = settings.model_dump_json()
    with pytest.raises(IntegrityViolation) as failure:
        await runtime.prepare_modelling_request(
            ModellingRequest(
                document_ids=("first",),
                intent="Model the people.",
                branch="main",
                selection=CompletionSelection(provider="test", model="test"),
            ),
            scope=ThreadScope(project_id="rg", owner_id="operator"),
            settings=settings,
        )
    assert failure.value.code == "integrity_violation"
    assert settings.model_dump_json() == frozen_state


@pytest.mark.asyncio
async def test_explicit_new_shape_path_can_create_first_owned_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch, target_shapes_path="new-shapes.ttl")
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first",),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    assert prepared.inputs.target.edit.target_shapes_path == "new-shapes.ttl"
    assert {item.path for item in prepared.inputs.target.shape_modules} == {
        "shapes.ttl"
    }


@pytest.mark.asyncio
async def test_shape_target_cannot_replace_other_artifact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch, target_shapes_path="guidelines.md")
    frozen_state = settings.model_dump_json()
    with pytest.raises(HTTPException) as failure:
        await runtime.prepare_modelling_request(
            ModellingRequest(
                document_ids=("first",),
                intent="Model the people.",
                branch="main",
                selection=CompletionSelection(provider="test", model="test"),
            ),
            scope=ThreadScope(project_id="rg", owner_id="operator"),
            settings=settings,
        )
    assert failure.value.status_code == 409
    assert settings.model_dump_json() == frozen_state


@pytest.mark.asyncio
async def test_source_aliases_do_not_change_when_selection_is_reordered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch)

    first = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first", "second"),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    reversed_run = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("second", "first"),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    aliases = {
        item.document.document_id: item.source_id
        for item in first.inputs.evidence.sources
    }
    assert aliases == {
        item.document.document_id: item.source_id
        for item in reversed_run.inputs.evidence.sources
    }
    assert len(set(aliases.values())) == 2


@pytest.mark.asyncio
async def test_similar_examples_are_selected_once_then_replayed_from_frozen_inputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, build = _fixture(monkeypatch, similar_examples=True)
    accepted_text = "Alice"
    accepted_document = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="accepted",
        revision=utf8_sha256(accepted_text),
        text=accepted_text,
    )
    accepted_output = {
        "section_spans": [[0, len(accepted_text)]],
        "draft": {
            "header": [{"type": "Person", "value": "Alice", "start": 0, "end": 5}],
            "subentries": [],
        },
        "report": {"valid": True, "issues": []},
    }
    calls = []

    async def select(**kwargs):
        calls.append(kwargs)
        assert kwargs["branch"] == "main"
        assert [(item.task, item.count) for item in kwargs["requests"]] == [
            ("annotation", settings.workflow.max_examples),
        ]
        assert kwargs["scope"].project_id == "rg"
        assert kwargs["snapshot_sha256"] == build.closure_sha256
        assert {document.document_id for document, _ in kwargs["queries"]} == {
            "first",
            "second",
        }
        return {
            "annotation": ExampleSelection(
                (
                    Example(
                        document=accepted_document,
                        source_text=accepted_text,
                        accepted_output=accepted_output,
                        snapshot_sha256=build.closure_sha256,
                        score=0.9,
                    ),
                )
            )
        }

    monkeypatch.setattr(runtime, "load_workflow_examples", select)
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first", "second"),
            intent="Model the people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
        ),
        scope=ThreadScope(project_id="rg", owner_id="operator"),
        settings=settings,
    )
    accepted_output["draft"]["header"][0]["value"] = "Changed later"
    assert len(calls) == 1
    assert (
        prepared.inputs.reuse.example_groups[0]
        .examples[0]
        .accepted_output["draft"]["header"][0]["value"]
        == "Alice"
    )
    context = runtime.rebuild_modelling_tool_context(prepared)
    assert context is not None
    assert context.example_groups == prepared.inputs.reuse.example_groups
    assert context.example_groups[0].task == "annotation"
    assert context.resolved_references == {
        item.document.document_id: item.source_id
        for item in prepared.inputs.evidence.sources
    }
    visible = execute_request_tool(
        "similar_examples",
        {},
        replace(context, enabled_tools=("similar_examples",)),
    )
    assert visible["task"] == "annotation"
    assert '"value": "Alice"' in visible["examples"][0]["accepted_output"]["text"]
