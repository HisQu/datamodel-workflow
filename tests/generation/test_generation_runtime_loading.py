"""Offline request preparation with real pinned vectors and source-aware context."""

from __future__ import annotations
import pytest
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from fastapi import HTTPException
import datamodel_workflow.runtime.generation as runtime
import datamodel_workflow.runtime.inputs as workflow_inputs
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.core.scopes import ThreadScope

from tests.support.annotation_runtime import configure_annotation_runtime


@pytest.mark.asyncio
async def test_runtime_prepares_real_index_example_and_pinned_context(
    tmp_path, monkeypatch
):
    settings, body, scope, accepted, collection = configure_annotation_runtime(
        tmp_path, monkeypatch
    )
    result = await runtime.prepare_request(body, scope, settings)
    assert result.context_identity_sha256 is not None
    assert result.example_selection_reason is None
    assert len(result.example_documents) == 1
    assert result.example_requested_count == 5
    assert result.example_sources is not None
    assert result.example_sources[0].accepted is not None
    assert result.example_sources[0].accepted.revision == 2
    assert result.example_sources[0].accepted.draft_revision == 3
    assert "Abardus" in result.messages[1].content
    assert "Person <https://example.test/model#Person>" in result.messages[1].content
    assert accepted.eligibility_calls == accepted.batch_calls == 1
    assert collection.calls == 2


@pytest.mark.asyncio
async def test_annotation_context_choice_uses_ranked_terms_and_can_disable_examples(
    tmp_path,
    monkeypatch,
):
    settings, body, scope, accepted, _ = configure_annotation_runtime(
        tmp_path, monkeypatch
    )
    legacy = await runtime.prepare_request(body, scope, settings)
    assert "context_choice" not in legacy.model_dump(mode="json")
    assert '"context_choice"' not in legacy.model_dump_json()
    selected = await runtime.prepare_request(
        body.model_copy(update={"intent": "Find Person mentions"}),
        scope,
        settings,
        context_choice=WorkflowContextChoice(knowledge_mode="ranked", example_count=0),
    )
    assert selected.context_choice is not None
    assert selected.example_documents == ()
    assert selected.example_selection_reason == "disabled_by_context_choice"
    assert "Person <https://example.test/model#Person>" in selected.messages[1].content
    assert accepted.eligibility_calls == 1
    with pytest.raises(InvalidRequest) as failure:
        await runtime.prepare_request(
            body,
            scope,
            settings,
            context_choice=WorkflowContextChoice(example_count=6),
        )
    assert failure.value.code == ("annotation.examples.limit")


@pytest.mark.asyncio
async def test_runtime_branch_isolated_and_source_mismatch_fails(tmp_path, monkeypatch):
    settings, body, scope, accepted, collection = configure_annotation_runtime(
        tmp_path, monkeypatch
    )
    other_branch = body.model_copy(update={"branch": "feature"})
    result = await runtime.prepare_request(other_branch, scope, settings)
    assert result.example_documents == ()
    assert result.example_selection_reason == "no_accepted_examples"
    assert accepted.eligibility_calls == 1 and collection.calls == 1
    wrong, body, scope, _, _ = configure_annotation_runtime(
        tmp_path,
        monkeypatch,
        knowledge_path="other.ttl",
    )
    with pytest.raises(IntegrityViolation) as rejected:
        await runtime.prepare_request(body, scope, wrong)
    assert rejected.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_runtime_missing_guidelines_is_explicit(tmp_path, monkeypatch):
    settings, body, scope, _, _ = configure_annotation_runtime(
        tmp_path, monkeypatch, guidelines=False
    )
    with pytest.raises(HTTPException) as failure:
        await runtime.prepare_request(body, scope, settings)
    assert failure.value.status_code == 409


@pytest.mark.asyncio
async def test_configured_missing_index_has_distinct_reason(tmp_path, monkeypatch):
    settings, body, scope, accepted, collection = configure_annotation_runtime(
        tmp_path, monkeypatch
    )
    index_path = tmp_path / "index.json"
    index_path.unlink()
    result = await runtime.prepare_request(body, scope, settings)
    assert result.example_documents == ()
    assert result.example_selection_reason == "configured_index_missing"
    assert accepted.eligibility_calls == 1 and collection.calls == 2
    assert accepted.batch_calls == 0


@pytest.mark.asyncio
async def test_shared_example_selection_reuses_one_scoped_candidate_read(
    tmp_path,
    monkeypatch,
):
    settings, _, scope, accepted, collection = configure_annotation_runtime(
        tmp_path, monkeypatch
    )
    first = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="target",
        revision=utf8_sha256("Target"),
        text="Target",
    )
    second = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="other",
        revision=utf8_sha256("Other"),
        text="Other",
    )
    result = await workflow_inputs.load_workflow_examples(
        queries=((first, "Target"), (second, "Other")),
        branch="main",
        requests=(workflow_inputs.WorkflowExampleRequest("annotation", 5),),
        snapshot_sha256=accepted.closure,
        scope=scope,
        settings=settings,
    )
    assert [
        example.document.document_id for example in result["annotation"].examples
    ] == ["accepted"]
    assert accepted.eligibility_calls == collection.calls == 1


@pytest.mark.asyncio
async def test_two_example_tasks_share_one_index_load(tmp_path, monkeypatch):
    settings, _, scope, accepted, _ = configure_annotation_runtime(
        tmp_path, monkeypatch
    )
    target = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="target",
        revision=utf8_sha256("Target"),
        text="Target",
    )
    original = workflow_inputs.load_document_index
    loads = []

    def load(path, revision):
        loads.append((path, revision))
        return original(path, revision)

    monkeypatch.setattr(workflow_inputs, "load_document_index", load)
    result = await workflow_inputs.load_workflow_examples(
        queries=((target, "Target"),),
        branch="main",
        requests=(
            workflow_inputs.WorkflowExampleRequest("annotation", 1),
            workflow_inputs.WorkflowExampleRequest("datamodel", 1),
        ),
        snapshot_sha256=accepted.closure,
        scope=scope,
        settings=settings,
    )
    assert len(loads) == 1
    assert set(result) == {"annotation", "datamodel"}


@pytest.mark.asyncio
async def test_example_selection_rechecks_live_grant_before_index(
    tmp_path, monkeypatch
):
    settings, _, scope, accepted, _ = configure_annotation_runtime(
        tmp_path, monkeypatch
    )
    policy_file = tmp_path / "current-project.yml"
    from datamodel_workflow.application_settings import load_application_settings

    policy_file.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: [one]\n",
        encoding="utf-8",
    )
    settings = load_application_settings(
        overrides=settings.model_dump(exclude={"project"}),
        environ={"DMW_PROJECT_CONFIG": str(policy_file)},
    )
    # Rechecks stay attached to the approved file, while its grant can change.
    replacement = tmp_path / "unapproved-project.yml"
    replacement.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: [one]\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DMW_PROJECT_CONFIG", str(replacement))
    policy_file.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: []\n",
        encoding="utf-8",
    )

    def unexpected_index(*args):
        raise AssertionError("revoked grant must stop before the example index")

    monkeypatch.setattr(workflow_inputs, "load_document_index", unexpected_index)
    target = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="target",
        revision=utf8_sha256("Target"),
        text="Target",
    )
    with pytest.raises(CorpusReadAccessDenied):
        await workflow_inputs.load_workflow_examples(
            queries=((target, "Target"),),
            branch="main",
            requests=(workflow_inputs.WorkflowExampleRequest("annotation", 1),),
            snapshot_sha256=accepted.closure,
            scope=scope,
            settings=settings,
        )


@pytest.mark.asyncio
async def test_linked_documents_use_one_read_and_preserve_requested_order(
    tmp_path, monkeypatch
):
    settings, _, scope, _, collection = configure_annotation_runtime(
        tmp_path, monkeypatch
    )
    loaded = await workflow_inputs.load_thread_documents(
        ("accepted", "target"), scope, settings
    )
    assert [document.document_id for document, _ in loaded] == ["accepted", "target"]
    assert collection.calls == 1
    with pytest.raises(ResourceNotFound) as failure:
        await workflow_inputs.load_thread_documents(
            ("target", "missing"), scope, settings
        )
    assert failure.value.code == "not_found"
    with pytest.raises(InvalidRequest) as failure:
        await workflow_inputs.load_thread_documents(
            ("target", "target"), scope, settings
        )
    assert failure.value.code == ("thread.sources.id_duplicate")


@pytest.mark.asyncio
async def test_rg_collection_cannot_be_relabelled_as_another_corpus(
    tmp_path, monkeypatch
):
    settings, _, _, _, _ = configure_annotation_runtime(tmp_path, monkeypatch)
    other = settings.model_copy(
        update={
            "project": ProjectConfig(project_id="finance", corpus_id="reports"),
        }
    )
    scope = ThreadScope(project_id="finance", owner_id="one")
    with pytest.raises(IntegrityViolation) as failure:
        await workflow_inputs.load_thread_documents(("target",), scope, other)
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_corpus_read_grant_is_checked_before_source_io(tmp_path, monkeypatch):
    from datamodel_workflow.corpus.config import CorpusPolicy

    settings, _, scope, _, collection = configure_annotation_runtime(
        tmp_path, monkeypatch
    )
    settings = settings.model_copy(
        update={
            "project": settings.project.model_copy(
                update={
                    "corpus_policy": CorpusPolicy(read_user_ids=("another-user",)),
                }
            ),
        }
    )
    with pytest.raises(HTTPException) as denied:
        await workflow_inputs.load_thread_documents(("target",), scope, settings)
    assert denied.value.status_code == 403
    assert collection.calls == 0


@pytest.mark.asyncio
async def test_shared_inputs_reject_wrong_project_and_unbounded_selection_before_io(
    tmp_path,
    monkeypatch,
):
    settings, _, scope, _, collection = configure_annotation_runtime(
        tmp_path, monkeypatch
    )
    other = ThreadScope(project_id="other", owner_id=scope.owner_id)
    with pytest.raises(HTTPException) as denied:
        await workflow_inputs.load_thread_documents(("target",), other, settings)
    assert denied.value.status_code == 403
    with pytest.raises(InvalidRequest) as failure:
        await workflow_inputs.load_thread_documents(
            tuple(str(n) for n in range(21)), scope, settings
        )
    assert failure.value.code == ("workflow.sources.count")
    foreign = document_reference(
        project_id="other",
        corpus_id="rg",
        document_id="target",
        revision=utf8_sha256("Target"),
        text="Target",
    )
    with pytest.raises(HTTPException) as denied:
        await workflow_inputs.load_workflow_examples(
            queries=((foreign, "Target"),),
            branch="main",
            requests=(workflow_inputs.WorkflowExampleRequest("annotation", 5),),
            snapshot_sha256="a" * 64,
            scope=scope,
            settings=settings,
        )
    assert denied.value.status_code == 403
    assert collection.calls == 0
