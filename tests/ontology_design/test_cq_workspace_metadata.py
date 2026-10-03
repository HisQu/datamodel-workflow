"""Workspace questions retain authority facts and stale human edits conflict."""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.core.artifacts import SavedArtifactOrigin, artifact_ref
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.datamodel.design.checking import DraftEditScope
from datamodel_workflow.datamodel.design.proposals import CQProposal, ProposedQuestion
from datamodel_workflow.datamodel.design.proposals import (
    ModelProposal,
    PlanProposal,
    ProposedQuery,
)
from datamodel_workflow.routes.pipeline import create_pipeline_router
from datamodel_workflow.routes.thread_publishing import (
    PublicationTarget,
    create_publishing_router,
)
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.threads.pipeline import (
    PipelineConflict,
    PipelineService,
    RecipeThread,
    PreparedBody,
    PipelineItem,
)
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ExpectedAnswer,
)
from datamodel_workflow.datamodel.validation.models import RdfInput, ValidationInput
from datamodel_workflow.datamodel.validation.review import (
    CQReviewIdentity,
    cq_review_questions,
    question_view,
)


def test_catalogue_and_draft_question_metadata_never_infer_review_from_a_query():
    catalogue = CompetencyQuestion(
        cq_id="catalogue",
        question="Who?",
        origin="research-catalogue",
        revision="cq-revision-4",
        module_id="own",
        scope="document",
        query="ASK {}",
        expected=ExpectedAnswer("oracle-v3", ask=True),
        reviewed_revision="review-v2",
    )
    row = cq_review_questions((catalogue,))[0]
    assert (row.origin, row.revision, row.status, row.reviewed_revision) == (
        "research-catalogue",
        "cq-revision-4",
        "reviewed",
        "review-v2",
    )
    proposal = CQProposal(
        questions=(
            ProposedQuestion(
                id="draft", question="Where?", rationale="Research intent"
            ),
        )
    )
    plain = artifact_ref("cq", "cqs", proposal)
    reference = plain.model_copy(
        update={
            "origin": SavedArtifactOrigin(
                thread_id="thread",
                attempt_id="attempt",
                item_id="checkpoint",
                stage_id="cq",
                sha256=plain.sha256,
                draft_revision=1,
            )
        }
    )
    draft = question_view(
        "draft",
        "Where?",
        "document",
        "ASK {}",
        identity=CQReviewIdentity(
            origin="pipeline:cq",
            revision=reference.sha256,
            status="unreviewed",
            artifact=reference,
        ),
    )
    assert draft.status == "unreviewed" and draft.reviewed_revision is None
    assert draft.artifact.origin.draft_revision == 1
    assert draft.artifact.origin.attempt_id == "attempt"
    assert (
        cq_review_questions((replace(catalogue, reviewed_revision=None),))[0].status
        == "unreviewed"
    )
    assert catalogue.expected.reviewed_revision == "oracle-v3"


@pytest.mark.asyncio
async def test_cq_edit_at_stale_thread_revision_cannot_append_or_overwrite():
    scope = ThreadScope(project_id="project", owner_id="historian")
    current = SimpleNamespace(
        revision=8,
        status="paused",
        pending_step_id="edit",
        prepared=SimpleNamespace(run_id="attempt"),
    )
    store = SimpleNamespace(
        get=AsyncMock(return_value=current), append=AsyncMock(return_value=current)
    )
    service = PipelineService(store)
    edit = HumanInput(
        step_id="edit",
        actor_id=scope.owner_id,
        reason="Correct question wording",
        payload={},
    )
    await service.human("thread", scope, 8, edit)
    recorded = store.append.await_args.args[1]
    assert recorded.input == edit and recorded.run_id == "attempt"
    current.revision = 9
    with pytest.raises(PipelineConflict) as conflict:
        await service.human("thread", scope, 8, edit)
    assert conflict.value.code == "thread.revision_conflict"
    assert store.append.await_count == 1


@pytest.mark.asyncio
async def test_workspace_readiness_mixes_exact_draft_catalogue_identity_and_stale_edit_conflicts():
    scope = ThreadScope(project_id="project", owner_id="historian")
    proposed = PlanProposal(
        summary="Design",
        questions=(
            ProposedQuestion(id="draft", question="Where?", rationale="Purpose"),
        ),
    )
    plan = REGISTRY.codec("plan").encode("plan", proposed, StageReport(valid=True))
    plan = plan.model_copy(
        update={
            "reference": plan.reference.model_copy(
                update={
                    "origin": SavedArtifactOrigin(
                        thread_id="thread",
                        attempt_id="attempt",
                        item_id="attempt:plan",
                        stage_id="plan",
                        sha256=plan.reference.sha256,
                        draft_revision=1,
                    )
                }
            )
        }
    )
    model = REGISTRY.codec("model").encode(
        "model",
        ModelProposal(
            summary="Design",
            tbox="<urn:Class> a <http://www.w3.org/2002/07/owl#Class> .",
            abox="<urn:s> a <urn:Class> .",
            shapes="",
            queries=(ProposedQuery(question_id="draft", query="ASK {}"),),
        ),
        StageReport(valid=True),
    )
    catalogue = CompetencyQuestion(
        cq_id="catalogue",
        question="Who?",
        origin="research-catalogue",
        revision="cq-v4",
        module_id="own",
        scope="document",
        query="ASK {}",
        reviewed_revision="review-v2",
    )
    empty = RdfInput("empty.ttl", b"", utf8_sha256(""))
    context = OntologyContext(
        base=ValidationInput(
            closure_sha256="a" * 64, modules=(empty,), abox=empty, cqs=(catalogue,)
        ),
        edit=DraftEditScope(target_module_path="empty.ttl", owned_namespaces=("urn:",)),
        target_module_id="own",
    )
    work = SimpleNamespace(
        steps=(
            SimpleNamespace(
                id="model",
                inputs={"plan": "plan"},
                context={"ontology": context.model_dump(mode="json")},
            ),
        ),
        bound_inputs={},
    )
    initial = RecipeThread(
        **scope.model_dump(),
        thread_id="thread",
        branch="main",
        recipe_id="questions",
        revision=8,
        status="paused",
        pending_step_id="edit",
        prepared=PreparedBody(
            run_id="attempt",
            payload_sha256="b" * 64,
            input_sha256="c" * 64,
            closure_sha256="a" * 64,
        ),
        items=(),
    )
    current = initial

    async def get(thread_id, owner):
        assert thread_id == "thread" and owner == scope
        return current

    async def append(thread, body, *, actor_id, changes):
        nonlocal current
        assert thread.revision == current.revision
        current = thread.model_copy(
            update={
                **changes,
                "revision": thread.revision + 1,
                "items": (
                    *thread.items,
                    PipelineItem(
                        sequence=len(thread.items) + 1,
                        created_at="2026-10-03T00:00:00Z",
                        actor_id=actor_id,
                        body=body,
                    ),
                ),
            }
        )
        return current

    store = SimpleNamespace(
        get=get,
        append=append,
        prepared_for=AsyncMock(return_value=work),
        checkpoints=AsyncMock(
            return_value=(
                SimpleNamespace(step_id="plan", result=plan),
                SimpleNamespace(step_id="model", result=model),
            )
        ),
        database={
            "accepted_results": SimpleNamespace(
                find_one=AsyncMock(return_value={"accepted": True})
            )
        },
    )
    service = PipelineService(store)

    async def factory():
        return service

    app = FastAPI()
    app.include_router(
        create_publishing_router(
            scope=lambda: scope,
            service_factory=factory,
            check_branch=AsyncMock(),
            target=PublicationTarget(
                repository="owner/model",
                git=SimpleNamespace(head=Mock(return_value="a" * 40)),
                operations_factory=Mock(),
            ),
        )
    )
    app.include_router(
        create_pipeline_router(service_factory=factory, scope=lambda: scope)
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http:
        response = await http.get("/thread/publication/readiness")
        assert response.status_code == 200, response.text
        draft, existing = (
            response.json()["questions"][0],
            response.json()["existing_questions"][0],
        )
        assert (draft["origin"], draft["revision"], draft["status"]) == (
            "pipeline:plan",
            plan.reference.sha256,
            "unreviewed",
        )
        assert draft["artifact"]["origin"]["draft_revision"] == 1
        assert (
            existing["origin"],
            existing["revision"],
            existing["status"],
            existing["reviewed_revision"],
        ) == ("research-catalogue", "cq-v4", "reviewed", "review-v2")
        edit = {
            "expected_revision": 8,
            "input": {
                "step_id": "edit",
                "actor_id": "historian",
                "reason": "Correct the location question",
                "payload": {},
            },
        }
        submitted = await http.post("/api/runs/thread/human-input", json=edit)
        assert submitted.status_code == 202, submitted.text
        stale = await http.post("/api/runs/thread/human-input", json=edit)
        assert stale.status_code == 409
        assert (
            len(current.items) == 1
            and current.items[0].body.input.reason == edit["input"]["reason"]
        )
        assert initial.revision == 8 and initial.items == ()
        assert catalogue.revision == "cq-v4" and catalogue.query == "ASK {}"
