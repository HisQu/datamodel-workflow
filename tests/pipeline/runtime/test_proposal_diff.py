"""The diff composes two authorized exact reads and recorded human input."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.core.artifacts import artifact_ref
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.datamodel.design.proposals import CQProposal, ProposedQuestion
from datamodel_workflow.runtime.pipeline_results import PipelineResults
from datamodel_workflow.routes.recipe_editor import create_recipe_editor_router
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput


def setup_diff():
    before = CQProposal(
        questions=(ProposedQuestion(id="who", question="Who?", rationale="Purpose"),)
    )
    after = CQProposal(
        questions=(
            ProposedQuestion(
                id="who", question="Which petitioner?", rationale="Purpose"
            ),
        )
    )
    original = REGISTRY.codec("cqs").encode("cq", before, StageReport(valid=True))
    revised = REGISTRY.codec("cqs").encode("edit", after, StageReport(valid=True))
    action = HumanInput(
        step_id="edit",
        actor_id="historian",
        reason="Keep the petitioner identifiable",
        payload={},
    )
    step = SimpleNamespace(
        inputs={"target": "original"},
        context={
            "instruction": {
                "intent": "Original request",
                "correction": "Clarify petitioner",
            }
        },
    )
    earlier = SimpleNamespace(stored=SimpleNamespace(result=original))
    later = SimpleNamespace(
        stored=SimpleNamespace(result=revised),
        prepared=SimpleNamespace(bound_inputs={"original": original}, steps=(step,)),
        checkpoints=(SimpleNamespace(ordinal=0, action=action),),
    )
    results = PipelineResults(SimpleNamespace(), REGISTRY, AsyncMock())
    results.recorded = AsyncMock(side_effect=[earlier, later])
    return results, original, revised, action


@pytest.mark.asyncio
async def test_exact_two_reads_and_recorded_reason_without_writes():
    results, original, revised, action = setup_diff()
    scope = ThreadScope(project_id="project", owner_id="historian")
    check = AsyncMock()
    diff = await results.proposal_diff(
        original.reference, revised.reference, scope, check_sources=check
    )
    assert [call.args for call in results.recorded.await_args_list] == [
        (original.reference, scope),
        (revised.reference, scope),
    ]
    assert all(
        call.kwargs == {"check_sources": check}
        for call in results.recorded.await_args_list
    )
    assert (
        diff.reason.reason == action.reason and diff.reason.actor_id == action.actor_id
    )
    assert diff.instruction.intent == "Original request"
    assert diff.changes[0].kind == "revised"


@pytest.mark.asyncio
async def test_other_private_revision_denial_is_not_a_partial_diff():
    results, original, revised, _ = setup_diff()
    results.recorded.side_effect = [
        SimpleNamespace(stored=SimpleNamespace(result=original)),
        ResourceNotFound("Private result does not exist"),
    ]
    with pytest.raises(ResourceNotFound):
        await results.proposal_diff(
            original.reference,
            revised.reference,
            ThreadScope(project_id="project", owner_id="other"),
            check_sources=AsyncMock(),
        )


@pytest.mark.asyncio
async def test_non_question_result_rejected_before_reads():
    results, original, _, _ = setup_diff()
    with pytest.raises(InvalidRequest) as failure:
        await results.proposal_diff(
            original.reference,
            artifact_ref("model", "model", {}),
            ThreadScope(project_id="project", owner_id="historian"),
            check_sources=AsyncMock(),
        )
    assert failure.value.code == "pipeline.result_diff_type"
    results.recorded.assert_not_called()


@pytest.mark.asyncio
async def test_diff_endpoint_serializes_changes_and_scopes_both_references():
    results, original, revised, _ = setup_diff()
    scope = ThreadScope(project_id="project", owner_id="historian")

    async def diff(before, after, owner):
        return await results.proposal_diff(
            before, after, owner, check_sources=AsyncMock()
        )

    async def factory():
        return SimpleNamespace(result_diff=diff)

    async def unused_layouts():
        pytest.fail("Result reads do not use recipe layout persistence")

    app = FastAPI()
    app.include_router(
        create_recipe_editor_router(
            service_factory=factory, layout_factory=unused_layouts, scope=lambda: scope
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http:
        response = await http.post(
            "/api/results/diff",
            json={
                "before": original.reference.model_dump(mode="json"),
                "after": revised.reference.model_dump(mode="json"),
            },
        )
        assert response.status_code == 200, response.text
        assert response.json()["reason"]["reason"] == "Keep the petitioner identifiable"
        assert response.json()["changes"][0]["kind"] == "revised"
        assert response.json()["authority"] == "draft_comparison"
        assert [call.args[1] for call in results.recorded.await_args_list] == [
            scope,
            scope,
        ]
        results.recorded.side_effect = ResourceNotFound("Private result does not exist")
        denied = await http.post(
            "/api/results/diff",
            json={
                "before": original.reference.model_dump(mode="json"),
                "after": revised.reference.model_dump(mode="json"),
            },
        )
        assert denied.status_code == 404


@pytest.mark.asyncio
async def test_ai_revision_exposes_frozen_instruction_but_has_no_human_reason():
    results, original, revised, _ = setup_diff()
    earlier, later = results.recorded.side_effect
    later.checkpoints[0].action = None
    results.recorded.side_effect = [earlier, later]
    diff = await results.proposal_diff(
        original.reference,
        revised.reference,
        ThreadScope(project_id="project", owner_id="historian"),
        check_sources=AsyncMock(),
    )
    assert diff.reason is None
    assert diff.instruction.correction == "Clarify petitioner"
    assert diff.changes[0].before.question == "Who?"
