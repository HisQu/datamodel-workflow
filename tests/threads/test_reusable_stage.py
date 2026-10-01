"""Both reuse adapters verify the same frozen stage without sharing access policy."""

from datamodel_workflow.threads.saved_artifacts import SavedArtifactContext
from types import SimpleNamespace
from datetime import UTC, datetime

import pytest

from datamodel_workflow.content_hash import json_sha256
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.generation.context import ValidationReport
from datamodel_workflow.generation.modelling import prepare_modelling
from datamodel_workflow.generation.modelling_output import DurableStage, ModellingOutput
from datamodel_workflow.generation.stages.modelling import CQProposal, PlanProposal
from datamodel_workflow.threads.cq.contracts import CQSourceSelection, DraftCQSource
from datamodel_workflow.threads.cq.sources import resolve_cq_sources
from datamodel_workflow.threads.modelling_drafts import verified_reusable_stage
from datamodel_workflow.threads.models import ThreadScope
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.prepared import make_attempt, prepared_run
from datamodel_workflow.threads.saved_artifacts import (
    SavedArtifactSelector,
    resolve_saved_artifact,
)
from tests.support.modelling import (
    SOURCE,
    cq_only_recipe,
    cq_response,
    modelling_inputs,
    plan_response,
)
from tests.support.threads import decode_fixture_item, stored_preparation, thread_record


def frozen_output():
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=cq_only_recipe(), source=SOURCE
    )
    stage = DurableStage(
        stage_id=prepared.resolved_workflow.stages[0].id,
        source_id=None,
        proposal_kind="cq",
        proposal=CQProposal.model_validate_json(cq_response()),
        report=ValidationReport(valid=True),
        transcript=(),
        usage_by_call=(),
        rounds=(),
        candidate=None,
    )
    output = ModellingOutput(
        kind="cqs",
        status="proposed",
        input_sha256=prepared.input_sha256,
        prompt_sha256=prepared.prompt_sha256,
        report=ValidationReport(valid=True),
        stages=(stage,),
        assistant_messages=(),
    )
    return prepared, output


@pytest.mark.asyncio
async def test_cq_and_artifact_adapters_use_shared_stage_leaf_and_keep_owner_and_corpus_checks(
    monkeypatch,
):
    import datamodel_workflow.threads.cq.sources as cq_sources
    import datamodel_workflow.threads.saved_artifacts as artifact_sources

    prepared, output = frozen_output()
    references = tuple(source.document for source in prepared.inputs.evidence.sources)
    at = datetime(2026, 9, 29, tzinfo=UTC)
    attempt = make_attempt(prepared, ("producer:initial",)).model_copy(
        update={"attempt_id": "attempt"}
    )
    records = {
        "draft": ThreadRepository.item_document(
            "producer",
            "draft",
            2,
            "draft",
            {
                "revision": 1,
                "attempt_id": "attempt",
                "content": output.model_dump(mode="json"),
            },
            at,
        ),
        "attempt": ThreadRepository.item_document(
            "producer",
            "attempt",
            1,
            "attempt",
            {
                **attempt.model_dump(mode="json"),
                "kind": "datamodel",
                "input_sha256": prepared.input_sha256,
                "prompt_sha256": prepared.prompt_sha256,
                "prepared": stored_preparation(prepared).model_dump(mode="json"),
            },
            at,
        ),
    }

    class Items:
        async def find_one(self, query):
            return (
                records.get(query.get("item_id"))
                if query.get("thread_id") == "producer"
                else None
            )

    class Repository:
        items = Items()
        item_for = ThreadRepository.item_for
        decode_item = staticmethod(decode_fixture_item)

        async def prepared_for(self, thread, attempt_id=None):
            assert attempt_id == "attempt"
            return prepared

        async def get(self, _thread_id, scope):
            if scope.owner_id != "owner":
                raise ResourceNotFound("thread not found")
            return thread_record(
                thread_id="producer",
                owner_id=scope.owner_id,
                task="datamodel",
                branch="proposal",
            )

        async def recover_item(self, *_args):
            return None

    repository = Repository()
    calls = []

    def verify(*args, **kwargs):
        calls.append(kwargs["expected_kinds"])
        return verified_reusable_stage(*args, **kwargs)

    monkeypatch.setattr(cq_sources, "verified_reusable_stage", verify)
    monkeypatch.setattr(artifact_sources, "verified_reusable_stage", verify)
    visible = True
    checked = []

    async def check(_repository, _scope, documents):
        checked.append(documents)
        if not visible:
            raise CorpusReadAccessDenied("source revoked")

    scope = ThreadScope(project_id="rg", owner_id="owner")
    stage = output.stages[0]
    selection = CQSourceSelection(
        source=DraftCQSource(
            kind="draft", item_id="draft", revision=1, stage_id=stage.stage_id
        ),
        source_question_ids=("q1",),
    )
    selector = SavedArtifactSelector(
        thread_id="producer",
        item_id="draft",
        stage_id=stage.stage_id,
        sha256=json_sha256(stage.proposal.model_dump(mode="json")),
    )

    async def cqs(selected_scope=scope):
        return await resolve_cq_sources(
            SimpleNamespace(repository=repository),
            "producer",
            selected_scope,
            "proposal",
            (selection,),
            check,
        )

    async def artifact(selected_scope=scope, primary=references):
        return await resolve_saved_artifact(
            repository,
            selected_scope,
            SavedArtifactContext(
                branch="proposal",
                snapshot_sha256=prepared.inputs.scope.snapshot.closure_sha256,
                primary_sources=primary,
            ),
            alias="saved",
            kind="cqs",
            selector=selector,
            check_frozen_sources=check,
        )

    (snapshot,) = await cqs()
    resolved = await artifact()
    assert snapshot.attempt_item_id == resolved.selected.origin.attempt_id == "attempt"
    assert snapshot.collection.questions == resolved.selected.proposal.questions
    assert calls == [{"cq", "plan"}, {"cq"}]
    assert checked and all(documents == references for documents in checked)
    with pytest.raises(InvalidRequest) as rejection:
        await artifact(primary=references[:1])
    assert rejection.value.code == "thread.saved_artifact.source_mismatch"
    other_owner = scope.model_copy(update={"owner_id": "other"})
    for resolve in (cqs, artifact):
        with pytest.raises(ResourceNotFound):
            await resolve(other_owner)
    visible = False
    for resolve in (cqs, artifact):
        with pytest.raises(CorpusReadAccessDenied):
            await resolve()


def test_shared_stage_leaf_rejects_wrong_selection_and_changed_producer_facts():
    prepared, output = frozen_output()
    stage = output.stages[0]
    with pytest.raises(InvalidRequest) as rejection:
        verified_reusable_stage(
            prepared, output, stage.stage_id, expected_kinds={"model"}
        )
    assert rejection.value.code == "thread.saved_artifact.kind_invalid"
    with pytest.raises(InvalidRequest) as rejection:
        verified_reusable_stage(
            prepared,
            output.model_copy(
                update={
                    "stages": (
                        stage.model_copy(
                            update={"report": ValidationReport(valid=False)}
                        ),
                    )
                }
            ),
            stage.stage_id,
            expected_kinds={"cq"},
        )
    assert rejection.value.code == "thread.saved_artifact.stage_invalid"
    with pytest.raises(IntegrityViolation) as rejection:
        verified_reusable_stage(
            prepared,
            output.model_copy(update={"prompt_sha256": "f" * 64}),
            stage.stage_id,
            expected_kinds={"cq"},
        )
    assert rejection.value.code == "integrity_violation"
    with pytest.raises(IntegrityViolation) as rejection:
        verified_reusable_stage(
            prepared,
            output.model_copy(
                update={"stages": (stage.model_copy(update={"proposal_kind": "plan"}),)}
            ),
            stage.stage_id,
            expected_kinds={"cq", "plan"},
        )
    assert rejection.value.code == "integrity_violation"
    with pytest.raises(IntegrityViolation) as rejection:
        verified_reusable_stage(
            prepared,
            output.model_copy(
                update={
                    "stages": (
                        stage.model_copy(
                            update={
                                "proposal": PlanProposal.model_validate_json(
                                    plan_response()
                                )
                            }
                        ),
                    )
                }
            ),
            stage.stage_id,
            expected_kinds={"cq", "plan"},
        )
    assert rejection.value.code == "integrity_violation"
    with pytest.raises(IntegrityViolation) as rejection:
        prepared_run(
            {
                **prepared.model_dump(mode="json"),
                "resolved_workflow": None,
                "resolved_workflow_sha256": None,
            }
        )
    assert rejection.value.code == "integrity_violation"
