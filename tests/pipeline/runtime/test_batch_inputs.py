"""Batch members reuse exact recorded outputs through the ordinary result resolver."""

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.generation.saved_artifacts import SavedArtifactSelector
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.datamodel.design.proposals import CQProposal
from datamodel_workflow.pipeline.models import PrepareCommand, Recipe
from datamodel_workflow.pipeline.batch import batch_input_sha256
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.routes.thread_batches import (
    BatchMemberInputs,
    BatchRequest,
    batch_command,
)
from datamodel_workflow.runtime.inputs import CurrentCorpusAccess
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.threads.cq.contracts import ThreadDecisionCQSource
from datamodel_workflow.threads.pipeline import CheckpointBody, StatusBody
from datamodel_workflow.threads.thread_queries import thread_name
from tests.pipeline.fixtures import (
    Database,
    SCOPE,
    SOURCE,
    model_response,
    plan_response,
    prepared,
    source_document,
)
from tests.support.pipeline_recording import checkpoint, stored_run


async def saved_cqs(database, document_id, text):
    installed = bundled_recipe("cq_shacl", SOURCE)
    recipe = Recipe(
        id="questions",
        source=SOURCE,
        steps=(installed.steps[0],),
        blocks=installed.blocks,
        block_sources=installed.block_sources,
    )
    frozen = await prepared(
        REGISTRY, recipe=recipe, documents=(source_document(document_id),)
    )
    result = REGISTRY.codec("cqs").encode(
        "cq",
        CQProposal.model_validate_json(
            json.dumps(
                {
                    "questions": [
                        {"id": "q1", "question": text, "rationale": "Exact source"}
                    ],
                }
            )
        ),
        StageReport(valid=True),
    )
    origin = SavedArtifactOrigin(
        thread_id=frozen.run_id,
        attempt_id=frozen.run_id,
        item_id=f"{frozen.run_id}:cq",
        stage_id="cq",
        sha256=result.reference.sha256,
        draft_revision=1,
    )
    result = result.model_copy(
        update={"reference": result.reference.model_copy(update={"origin": origin})}
    )
    runtime, _thread = await stored_run(
        frozen, checkpoint=checkpoint(frozen, result=result), database=database
    )
    return runtime, result


def selector(result):
    origin = result.reference.origin
    return SavedArtifactSelector(
        thread_id=origin.thread_id,
        item_id=origin.item_id,
        stage_id=origin.stage_id,
        sha256=result.reference.sha256,
    )


async def batch_runtime(monkeypatch, database, *, changed_snapshot=False):
    baseline = await prepared(REGISTRY, name="annotation")
    recipe_yaml = """schema_version: 3
id: review-cqs
external_inputs: {cqs: cqs}
steps:
- {id: review, kind: review, inputs: {target: external.cqs}}
"""
    settings = ApplicationSettings(
        project={
            "project_id": "project",
            "corpus_id": "corpus",
            "corpus_policy": {"read_user_ids": ["owner"]},
        },
        workflow={
            "max_batch_documents": 5,
            "prompt_source": {
                "repository": SOURCE.repository,
                "ref_type": "commit",
                "ref_name": SOURCE.commit_sha,
                "path": SOURCE.path,
            },
        },
    )
    runtime = PipelineRuntime(PipelineStore(database), settings, REGISTRY)
    denied = set()

    async def visible(_access, _owner, references):
        return set(references) - denied

    async def permitted(*args):
        pass

    async def context(*args, **kwargs):
        snapshot = (
            baseline.snapshot.model_copy(update={"closure_sha256": "f" * 64})
            if changed_snapshot
            else baseline.snapshot
        )
        return snapshot, {}

    async def documents(ids, scope, configuration):
        return tuple(
            (source_document(identity).document, source_document(identity))
            for identity in ids
        )

    monkeypatch.setattr(CurrentCorpusAccess, "visible_frozen_sources", visible)
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.resolve_branch_context", permitted
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.require_project_permission", permitted
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.read_pinned_prompt",
        lambda source: recipe_yaml,
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline_context.build_context", context
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.load_thread_documents", documents
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.source_document",
        lambda reference, value: value,
    )
    runtime.authorize = permitted
    return runtime, denied


class Session:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def start_transaction(self):
        return self


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ("same", "new", "compact"))
async def test_batch_continuation_retains_exact_personal_recipe_and_authored_context(
    monkeypatch, mode
):
    database = Database()
    database.client = SimpleNamespace(start_session=Session)
    runtime, _denied = await batch_runtime(monkeypatch, database)
    _producer, cqs = await saved_cqs(database, "doc1", "Question?")
    source = SOURCE.model_copy(
        update={
            "scope": "personal",
            "owner_id": SCOPE.owner_id,
            "path": "prompts/personal/owner/review-cqs.yaml",
        }
    )
    context_choice = WorkflowContextChoice(example_count=0, knowledge_mode="ranked")
    intent = "Review this exact personal recipe\nKeep the authored correction"
    command = PrepareCommand(
        recipe_id="review-cqs",
        recipe_source=source,
        intent=intent,
        context_choice=context_choice,
        bound_inputs={"cqs": cqs},
    )
    (queued,) = await runtime.start_batch(
        SCOPE, command, branch="main", document_ids=("doc1",)
    )
    frozen = await runtime.store.prepared_for(queued)
    assert queued.recipe_source == frozen.recipe.source == source
    assert queued.context_choice == frozen.context_choice == context_choice
    assert queued.intent == intent
    assert [item.body.type for item in queued.items] == ["created", "prepared"]
    assert [item.sequence for item in queued.items] == [1, 2]
    assert queued.revision == 2
    assert queued.items[0].actor_id == SCOPE.owner_id
    assert queued.items[0].body.intent == intent
    assert thread_name(queued) == intent.split("\n", 1)[0]
    completed = await runtime.store.append(
        queued,
        StatusBody(status="complete"),
        actor_id="dmw",
        changes={"status": "complete"},
    )
    continued = await runtime.continue_run(
        completed.thread_id,
        SCOPE,
        completed.revision,
        new_thread_id="continued-personal" if mode == "new" else None,
        compact=mode == "compact",
    )
    configured = replace(
        runtime.settings.workflow.prompt_source,
        ref_type="branch",
        ref_name="moved-main",
    )
    runtime.settings = runtime.settings.model_copy(
        update={
            "workflow": runtime.settings.workflow.model_copy(
                update={"prompt_source": configured}
            )
        }
    )
    reads = []
    instructions = []

    def read(selected):
        reads.append(selected)
        assert selected == source
        return """schema_version: 3
id: review-cqs
external_inputs: {cqs: cqs}
steps:
- {id: review, kind: review, inputs: {target: external.cqs}}
"""

    async def context(*args, **kwargs):
        instructions.append(kwargs["instruction"])
        assert kwargs["context_choice"] == context_choice
        return frozen.snapshot, {}

    monkeypatch.setattr("datamodel_workflow.runtime.pipeline.read_pinned_prompt", read)
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline_context.build_context", context
    )
    next_run = await runtime.prepare(
        continued.thread_id, SCOPE, PrepareCommand(recipe_id="review-cqs")
    )
    assert reads == [source]
    assert next_run.recipe.source == source
    assert next_run.context_choice == context_choice
    assert instructions[0].intent == intent
    assert (await runtime.store.prepared_for(completed)) == frozen


@pytest.mark.asyncio
@pytest.mark.parametrize("common_alias", ("cqs", "external.cqs"))
@pytest.mark.parametrize("member_alias", ("cqs", "external.cqs"))
async def test_member_alias_override_beats_common_bound_and_reference_selections(
    monkeypatch, common_alias, member_alias
):
    database = Database()
    runtime, _denied = await batch_runtime(monkeypatch, database)
    _producer, common = await saved_cqs(database, "doc1", "Common question?")
    _producer, selected = await saved_cqs(database, "doc1", "Selected question?")
    command = PrepareCommand(
        recipe_id="review-cqs",
        recipe_source=SOURCE,
        bound_inputs={common_alias: common},
        input_references={common_alias: common.reference},
        document_bound_inputs={"doc1": {member_alias: selected}},
    )
    runs = await runtime.preview_batch(
        SCOPE, command, branch="main", document_ids=("doc1",)
    )
    assert runs[0].bound_inputs == {"external.cqs": selected}
    with pytest.raises(InvalidRequest) as duplicate:
        await runtime.preview_batch(
            SCOPE,
            command.model_copy(
                update={
                    "document_bound_inputs": {
                        "doc1": {"cqs": selected, "external.cqs": common},
                    }
                }
            ),
            branch="main",
            document_ids=("doc1",),
        )
    assert duplicate.value.code == "pipeline.external_input_alias_duplicate"


@pytest.mark.asyncio
async def test_distinct_member_selections_freeze_distinct_previews_and_guard_start(
    monkeypatch,
):
    database = Database()
    runtime, denied = await batch_runtime(monkeypatch, database)
    _first_runtime, first = await saved_cqs(database, "doc1", "First question?")
    _second_runtime, second = await saved_cqs(database, "doc2", "Second question?")
    body = BatchRequest(
        document_ids=["doc1", "doc2"],
        recipe_id="review-cqs",
        intent="Review",
        member_inputs={
            "doc1": BatchMemberInputs(artifact_inputs={"cqs": selector(first)}),
            "doc2": BatchMemberInputs(
                cq_decision=ThreadDecisionCQSource(
                    kind="thread_decision",
                    thread_id=second.reference.origin.thread_id,
                    item_id=second.reference.origin.item_id,
                )
            ),
        },
    )
    command = await batch_command(runtime, body, SCOPE)
    frozen = await runtime.preview_batch(
        SCOPE, command, branch="main", document_ids=tuple(body.document_ids)
    )
    assert [run.bound_inputs["external.cqs"].reference for run in frozen] == [
        first.reference,
        second.reference,
    ]
    altered = command.model_copy(
        update={
            "document_bound_inputs": {
                "doc1": {"external.cqs": second},
                "doc2": {"external.cqs": second},
            }
        }
    )
    changed = await runtime.preview_batch(
        SCOPE, altered, branch="main", document_ids=tuple(body.document_ids)
    )
    assert frozen[0].input_sha256 != changed[0].input_sha256
    assert frozen[1].input_sha256 == changed[1].input_sha256
    started = []

    async def start(value):
        started.append(value)
        return value

    with pytest.raises(InvalidRequest) as mismatch:
        await runtime._batch(
            SCOPE,
            altered.model_copy(
                update={"expected_prepared_sha256": batch_input_sha256(frozen)}
            ),
            branch="main",
            document_ids=tuple(body.document_ids),
            start=start,
        )
    assert mismatch.value.code == "pipeline.preview_changed" and not started
    denied.add(source_document("doc2").document)
    with pytest.raises(CorpusReadAccessDenied):
        await runtime._batch(
            SCOPE,
            command,
            branch="main",
            document_ids=tuple(body.document_ids),
            start=start,
        )
    assert not started


@pytest.mark.asyncio
async def test_member_results_recheck_scope_snapshot_and_exact_selector(monkeypatch):
    database = Database()
    runtime, _denied = await batch_runtime(monkeypatch, database, changed_snapshot=True)
    _producer, result = await saved_cqs(database, "doc1", "Question?")
    body = BatchRequest(
        document_ids=["doc1"],
        intent="Review",
        recipe_id="review-cqs",
        member_inputs={
            "doc1": BatchMemberInputs(artifact_inputs={"cqs": selector(result)})
        },
    )
    with pytest.raises(ResourceNotFound):
        await batch_command(
            runtime, body, SCOPE.model_copy(update={"owner_id": "other"})
        )
    changed = selector(result).model_copy(update={"sha256": "e" * 64})
    with pytest.raises(InvalidRequest) as exact:
        await batch_command(
            runtime,
            body.model_copy(
                update={
                    "member_inputs": {
                        "doc1": BatchMemberInputs(artifact_inputs={"cqs": changed})
                    }
                }
            ),
            SCOPE,
        )
    assert exact.value.code == "pipeline.result_selector"
    command = await batch_command(runtime, body, SCOPE)
    duplicate_body = body.model_copy(
        update={
            "member_inputs": {
                "doc1": BatchMemberInputs(
                    artifact_inputs={
                        "cqs": selector(result),
                        "external.cqs": selector(result),
                    }
                )
            }
        }
    )
    with pytest.raises(InvalidRequest) as duplicate:
        await batch_command(runtime, duplicate_body, SCOPE)
    assert duplicate.value.code == "pipeline.external_input_alias_duplicate"
    with pytest.raises(InvalidRequest) as snapshot:
        await runtime.preview_batch(
            SCOPE, command, branch="main", document_ids=("doc1",)
        )
    assert snapshot.value.code == "pipeline.result_snapshot"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "ids,members,code",
    [
        (["doc1", "doc1"], {}, "pipeline.batch_documents_duplicate"),
        (["doc1"], {"unknown": BatchMemberInputs()}, "pipeline.batch_member_unknown"),
    ],
)
async def test_batch_preflight_rejects_duplicate_or_unknown_member_before_io(
    ids, members, code
):
    body = BatchRequest(document_ids=ids, intent="Review", member_inputs=members)
    with pytest.raises(InvalidRequest) as error:
        await batch_command(SimpleNamespace(), body, SCOPE)
    assert error.value.code == code
    runtime = PipelineRuntime.__new__(PipelineRuntime)
    runtime.settings = SimpleNamespace(workflow=SimpleNamespace(max_batch_documents=5))
    with pytest.raises(InvalidRequest) as direct:
        await runtime.preview_batch(
            SCOPE,
            PrepareCommand(
                recipe_id="review-cqs",
                document_bound_inputs={key: {} for key in members},
            ),
            branch="main",
            document_ids=tuple(ids),
        )
    assert direct.value.code == code


@pytest.mark.asyncio
async def test_model_draft_uses_exact_recorded_revision_and_rejects_conflicting_authority(
    monkeypatch,
):
    database = Database()
    runtime, _denied = await batch_runtime(monkeypatch, database)
    frozen = await prepared(REGISTRY)
    producer, thread = await stored_run(frozen, database=database)
    from datamodel_workflow.annotation.models import AnnotationDraft
    from datamodel_workflow.datamodel.design.proposals import (
        ModelProposal,
        PlanProposal,
    )

    payloads = (
        ("annotations", AnnotationDraft(header=(), subentries=())),
        ("plan", PlanProposal.model_validate_json(json.dumps(plan_response()))),
        ("model", ModelProposal.model_validate_json(json.dumps(model_response()))),
    )
    for ordinal, (kind, payload) in enumerate(payloads):
        step_id = frozen.steps[ordinal].id
        result = REGISTRY.codec(kind).encode(step_id, payload, StageReport(valid=True))
        origin = SavedArtifactOrigin(
            thread_id=frozen.run_id,
            attempt_id=frozen.run_id,
            item_id=f"{frozen.run_id}:{step_id}",
            stage_id=step_id,
            sha256=result.reference.sha256,
            draft_revision=ordinal + 1,
        )
        result = result.model_copy(
            update={"reference": result.reference.model_copy(update={"origin": origin})}
        )
        point = checkpoint(frozen, result=result).model_copy(
            update={
                "ordinal": ordinal,
                "step_id": step_id,
                "calls_used": (ordinal + 1) * 2,
                "estimated_tokens_used": (ordinal + 1) * 10,
            }
        )
        address = await producer.store.blobs.put_blob(point.model_dump_json().encode())
        thread = await producer.store.append(
            thread,
            CheckpointBody(
                run_id=frozen.run_id,
                ordinal=ordinal,
                item_id=origin.item_id,
                payload_sha256=address,
            ),
            actor_id="owner",
        )
    draft = {
        "model_thread_id": frozen.run_id,
        "draft_item_id": origin.item_id,
        "draft_revision": 3,
    }
    body = BatchRequest(
        document_ids=["doc1"],
        intent="Extract",
        recipe_id="extraction",
        model_draft=draft,
    )
    command = await batch_command(runtime, body, SCOPE)
    assert command.bound_inputs["model"].reference == result.reference
    with pytest.raises(InvalidRequest) as revision:
        await batch_command(
            runtime,
            body.model_copy(
                update={
                    "model_draft": body.model_draft.model_copy(
                        update={"draft_revision": 2}
                    )
                }
            ),
            SCOPE,
        )
    assert revision.value.code == "pipeline.result_selector"
    with pytest.raises(InvalidRequest) as conflict:
        await batch_command(
            SimpleNamespace(),
            body.model_copy(update={"candidate_sha256": "a" * 64}),
            SCOPE,
        )
    assert conflict.value.code == "pipeline.model_source_conflict"
