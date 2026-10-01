"""A persisted Mode A proposal is sufficient for a draft extraction contract."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import modelling_target

from copy import deepcopy

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from datetime import UTC, datetime

import pytest
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter

from datamodel_workflow.extraction.candidate import prepare_candidate, verify_candidate
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.extraction.draft_bundle import candidate_from_modelling
from datamodel_workflow.extraction.engine import run_extraction
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.datamodel_snapshots.models import SourceRequest
from datamodel_workflow.extraction.config import ExtractionConfig
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import prepare_modelling, run_modelling
from datamodel_workflow.generation.modelling_output import (
    ModellingOutput,
    encode_modelling_result,
)
from datamodel_workflow.generation.prompts import PromptSource, bundled_modelling_prompt
from datamodel_workflow.threads.publication import (
    PublicationReviews,
    PublicationTarget,
    build_publication_candidate,
)
from datamodel_workflow.runtime import extraction as runtime_extraction
from datamodel_workflow.threads.config import WorkflowConfig
from datamodel_workflow.threads.modelling_drafts import load_saved_modelling_draft
from datamodel_workflow.threads.models import Draft, ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.prepared import (
    make_attempt,
    prepared_payload,
    prepared_run,
)
from datamodel_workflow.threads.preparation_storage import PreparationStorage
from datamodel_workflow.threads.records import stored_item
from datamodel_workflow.threads.repository import ThreadConflict, ThreadRepository
from datamodel_workflow.validation.models import ExpectedAnswer, ValidationPolicy
from tests.support.modelling import (
    model_response,
    modelling_base,
    modelling_inputs,
    plan_response,
    release_inputs,
    source_document,
)
from tests.support.snapshots import cache
from tests.support.threads import stored_preparation, thread_record


async def saved_repository(prepared, output, *, recorded=None):
    """Use the real scoped item adapter with complete existing audit DTOs."""
    at = datetime(2026, 9, 30, tzinfo=UTC)
    attempt = make_attempt(prepared, ("model-1:initial",)).model_copy(
        update={"attempt_id": "attempt-1"}
    )
    attempt_body = attempt.model_dump(mode="json")
    preparation = stored_preparation(prepared)
    attempt_body.update(
        prepared=preparation.model_dump(mode="json"),
        kind=preparation.kind,
        input_sha256=preparation.input_sha256,
        prompt_sha256=preparation.prompt_sha256,
    )
    rows = {
        "attempt-1": ThreadRepository.item_document(
            "model-1", "attempt-1", 2, "attempt", attempt_body, at
        ),
        "draft-1": ThreadRepository.item_document(
            "model-1",
            "draft-1",
            3,
            "draft",
            Draft(
                attempt_id="attempt-1",
                revision=1,
                content=output.model_dump(mode="json"),
            ).model_dump(mode="json"),
            at,
        ),
    }

    class SavedItems:
        async def find_one(self, query):
            return (
                rows.get(query["item_id"]) if query["thread_id"] == "model-1" else None
            )

    class SavedRepository(ThreadRepository):
        async def get(self, thread_id, scope):
            if (
                thread_id != "model-1"
                or scope.owner_id != "owner-1"
                or scope.project_id != "rg"
            ):
                raise ResourceNotFound("saved modelling thread not found")
            return thread_record(
                thread_id=thread_id,
                owner_id=scope.owner_id,
                branch=prepared.inputs.scope.branch,
            )

        async def recover_item(self, _thread_id, _scope):
            return None

        async def prepared_for(self, thread, attempt_id=None):
            await self.get(thread.thread_id, thread)
            assert attempt_id == "attempt-1"
            return prepared_run(
                recorded if recorded is not None else prepared_payload(prepared)
            )

    class CachedBlobs:
        def __init__(self):
            self.cache = cache()

        async def put_blob(self, content):
            return self.cache.put_blob(content)

        async def get_blob(self, sha256):
            return self.cache.get_blob(sha256)

    repository = SavedRepository(
        {"threads": SimpleNamespace(), "thread_items": SavedItems()},
        preparation_storage=PreparationStorage(CachedBlobs()),
    )
    rows["draft-1"] = await repository.storage.freeze(stored_item(rows["draft-1"]))
    assert set(rows["draft-1"]["body"]["content"]) == {"path", "sha256"}
    return repository


@pytest.mark.asyncio
@pytest.mark.parametrize("changed", ["input", "prompt"])
async def test_saved_draft_rejects_changed_prepared_identity(changed: str) -> None:
    prepared = prepare_modelling(
        modelling_inputs(),
        prompt_yaml=bundled_modelling_prompt(),
        source=PromptSource(
            repository="HisQu/test",
            commit_sha="a" * 40,
            path="prompts/model.yaml",
            scope="default",
        ),
    )
    output = ModellingOutput(
        status="needs_review",
        input_sha256=prepared.input_sha256,
        prompt_sha256=prepared.prompt_sha256,
        report=StageReport(valid=False),
        stages=(),
        assistant_messages=(),
    )
    stored_prepared = prepared.model_dump(mode="json")

    service = SimpleNamespace(
        repository=await saved_repository(prepared, output, recorded=stored_prepared)
    )
    scope = ThreadScope(project_id="rg", owner_id="owner-1")
    reference = ModellingDraftRef(
        model_thread_id="model-1", draft_item_id="draft-1", draft_revision=1
    )
    await load_saved_modelling_draft(
        service.repository, scope, reference, prepared.inputs.scope.branch
    )
    if changed == "input":
        stored_prepared["inputs"]["instruction"]["intent"] = (
            "Changed but schema-valid intent"
        )
    else:
        stored_prepared["prompt_yaml"] += "\n"
    with pytest.raises(IntegrityViolation) as rejected:
        await load_saved_modelling_draft(
            service.repository, scope, reference, prepared.inputs.scope.branch
        )
    assert rejected.value.code == "integrity_violation"


@pytest.mark.asyncio
@pytest.mark.parametrize("empty_core", [False, True])
async def test_saved_unreviewed_proposal_forms_draft_candidate(
    monkeypatch, empty_core: bool
) -> None:
    inputs = (
        modelling_inputs(
            target=modelling_target(
                base=replace(
                    modelling_base(),
                    cqs=(),
                    accepted_examples=(),
                )
            )
        )
        if empty_core
        else release_inputs()
    )
    prepared = prepare_modelling(
        inputs,
        prompt_yaml=bundled_modelling_prompt(),
        source=PromptSource(
            repository="HisQu/test",
            commit_sha="a" * 40,
            path="prompts/model.yaml",
            scope="default",
        ),
    )
    responses = [
        CompletionResponse(message=Message(role="assistant", content=text))
        for text in (plan_response(), model_response())
    ]
    async with CompletionService(MockAdapter(responses)) as completion:
        result = await run_modelling(
            prepared,
            execution=ProviderExecution(completion),
            bounded_executor=run_bounded,
        )
    assert result.status == "proposed"
    output = encode_modelling_result(prepared, result)
    reference = ModellingDraftRef(
        model_thread_id="model-1", draft_item_id="draft-1", draft_revision=1
    )
    service = SimpleNamespace(repository=await saved_repository(prepared, output))
    loaded = await load_saved_modelling_draft(
        service.repository,
        ThreadScope(project_id="rg", owner_id="owner-1"),
        reference,
        "proposal",
    )
    assert loaded.prepared.input_sha256 == prepared.input_sha256
    assert loaded.output.input_sha256 == output.input_sha256
    assert loaded.output.model_dump_json() == output.model_dump_json()
    with pytest.raises(ResourceNotFound):
        await load_saved_modelling_draft(
            service.repository,
            ThreadScope(project_id="rg", owner_id="another"),
            reference,
            "proposal",
        )
    with pytest.raises(ResourceNotFound):
        await load_saved_modelling_draft(
            service.repository,
            ThreadScope(project_id="rg", owner_id="owner-1"),
            reference.model_copy(update={"draft_revision": 2}),
            "proposal",
        )
    with pytest.raises(ThreadConflict):
        await load_saved_modelling_draft(
            service.repository,
            ThreadScope(project_id="rg", owner_id="owner-1"),
            reference,
            "other",
        )
    prompt = (
        Path(__file__).parents[2] / "src/datamodel_workflow/generation/prompt_sets/"
        "extraction_v1.yaml"
    ).read_text(encoding="utf-8")
    monkeypatch.setattr(
        runtime_extraction,
        "get_snapshot_source",
        lambda: SimpleNamespace(
            read_pinned_file=lambda *_args: SimpleNamespace(
                content=prompt.encode("utf-8")
            ),
        ),
    )
    settings = ApplicationSettings(
        workflow=WorkflowConfig(
            extraction=ExtractionConfig(
                prompt_source=SourceRequest(
                    "HisQu/test", "commit", "b" * 40, "prompts/extraction_v1.yaml"
                ),
                policy=ValidationPolicy(
                    require_reviewed=False, require_shapes=True, scope="document"
                ),
            )
        )
    )
    assert runtime_extraction.saved_extraction_reasons(settings) == []
    assert "core_snapshot_unconfigured" in runtime_extraction.extraction_reasons(
        settings
    )
    resolved = await runtime_extraction.prepare_saved_modelling_candidate(
        settings,
        service,
        ThreadScope(project_id="rg", owner_id="owner-1"),
        reference,
        "proposal",
    )
    candidate = candidate_from_modelling(
        prepared,
        output,
        prompt_source=PromptSource(
            repository="HisQu/test",
            commit_sha="b" * 40,
            path="prompts/extraction_v1.yaml",
            scope="default",
        ),
        prompt_text=prompt,
        policy=ValidationPolicy(
            require_reviewed=False, require_shapes=True, scope="document"
        ),
        model_draft=reference,
    )
    verify_candidate(candidate)
    assert resolved.candidate_sha256 == candidate.candidate_sha256
    with pytest.raises(InvalidRequest) as invalid:
        candidate_from_modelling(
            prepared,
            output.model_copy(update={"status": "needs_review"}),
            prompt_source=candidate.prompt_source,
            prompt_text=prompt,
            policy=candidate.contract.policy,
            model_draft=reference,
        )
    assert invalid.value.code == "extraction.draft.valid_proposal_required"
    assert candidate.authority == "draft" and candidate.model_draft == reference
    assert any(
        cq.cq_id.startswith("proposal:") and cq.expected is None
        for cq in candidate.contract.cqs
    )
    assert candidate.contract.candidate_tree_sha256 is not None
    checked_model = next(
        stage for stage in output.stages if stage.proposal_kind == "model"
    )
    assert checked_model.candidate is not None
    reviewed = build_publication_candidate(
        prepared=prepared,
        output=output,
        durable=checked_model.candidate,
        target=PublicationTarget(repository="HisQu/test", expected_head="a" * 40),
        branch="proposal",
        draft=ModellingDraftRef(
            model_thread_id="model-1", draft_item_id="draft-1", draft_revision=1
        ),
        scope=ThreadScope(project_id="rg", owner_id="owner-1"),
        reviews=PublicationReviews(
            reviewed_cqs={"q1": ExpectedAnswer("cq:1", ask=True)},
            shapes_review_revision="shape:1",
            reviewed_current_cqs={}
            if empty_core
            else {
                "known": ExpectedAnswer("current:1", ask=True),
            },
            reviewed_fixtures={}
            if empty_core
            else {
                "accepted-1": {"q1": ExpectedAnswer("fixture:1", ask=True)},
            },
        ),
    )
    proposed_id = next(
        cq.cq_id for cq in candidate.contract.cqs if cq.cq_id.startswith("proposal:")
    )
    assert proposed_id == next(
        cq.cq_id for cq in reviewed.validation.cqs if cq.cq_id.startswith("proposal:")
    )
    if not empty_core:
        assert reviewed.validation.current_sample_expectations[
            "known"
        ] == ExpectedAnswer(
            "current:1",
            ask=True,
        )
    assert checked_model.candidate.contract_report is not None
    assert proposed_id in {
        item.cq_id for item in checked_model.candidate.contract_report.cqs
    }
    if empty_core:
        assert set(candidate.contract.cq_catalogues) == {"own"}
        assert candidate.contract.cq_catalogues["own"].path == "own-cqs.json"
        assert candidate.contract.candidate_owned_paths == (
            "own.ttl",
            "own-cqs.json",
            "own-shapes.ttl",
        )
        invalid_contract = replace(
            candidate.contract,
            candidate_owned_paths=(
                "own.ttl",
                "own-shapes.ttl",
            ),
        )
        before = deepcopy(invalid_contract)
        with pytest.raises(InvalidRequest) as rejected:
            prepare_candidate(
                prompt_source=candidate.prompt_source,
                prompt_text=prompt,
                contract=invalid_contract,
                model_draft=reference,
            )
        assert (
            rejected.value.code == "validation.candidate.new_source_ownership_required"
        )
        assert invalid_contract == before
    frozen = prepare_extraction(
        candidate,
        source=source_document("s1", "Alice petitioned."),
        intent="Extract petitioners.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    async with CompletionService(
        MockAdapter(
            [
                CompletionResponse(
                    message=Message(
                        role="assistant",
                        content='{"summary":"No certain assertions.","abox":"","evidence":[]}',
                    )
                )
            ]
        )
    ) as completion:
        extraction = await run_extraction(
            frozen, service=completion, bounded_executor=run_bounded
        )
    assert extraction.candidate_sha256 == candidate.candidate_sha256
    assert extraction.proposal is not None and extraction.proposal.abox == ""
    assert any(cq.startswith("proposal:") for cq in extraction.unassessed_cqs)
