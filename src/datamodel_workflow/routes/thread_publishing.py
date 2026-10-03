"""Publication transport for accepted typed pipeline results."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass

from fastapi import APIRouter, Depends
from pydantic import Field

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.datamodel.design.proposals import ModelProposal, PlanProposal
from datamodel_workflow.datamodel.sources.versions import build_scoped_tag_name
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.datamodel.publish.core import (
    GitPublisher,
    PublicationOperations,
)
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.runtime.pipeline_publication import PipelinePublication
from datamodel_workflow.pipeline.publication_candidate import PublicationReviews
from datamodel_workflow.datamodel.validation.models import ExpectedAnswer
from datamodel_workflow.datamodel.validation.review import (
    CQReviewIdentity,
    ReviewedCQ,
    reviewed_answers,
    question_view,
    cq_review_questions,
)
from .thread_contracts import RevisionRequest
from .thread_responses import (
    PublicationReadiness,
    PublicationPreparation,
    PublicationReceipt,
)
from .validation_responses import ValidationReportView
from datamodel_workflow.http_transport.errors import domain_errors, map_pipeline_error


class ReviewedFixtureCQ(ReviewedCQ):
    fixture_id: str = Field(min_length=1, max_length=120)


class PreparePublication(RevisionRequest):
    draft_item_id: str = Field(min_length=1, max_length=180)
    draft_revision: int = Field(strict=True, ge=1)
    expected_head_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    shapes_review_revision: str = Field(min_length=1, max_length=120)
    reviewed_cqs: list[ReviewedCQ]
    current_sample_cqs: list[ReviewedCQ] = Field(default_factory=list)
    reviewed_fixture_cqs: list[ReviewedFixtureCQ] = Field(default_factory=list)


class PublishPublication(RevisionRequest):
    draft_item_id: str = Field(min_length=1, max_length=180)
    draft_revision: int = Field(strict=True, ge=1)
    expected_head_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    acknowledgement_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    operation_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")


def _fixture_answers(
    items: list[ReviewedFixtureCQ],
) -> dict[str, dict[str, ExpectedAnswer]]:
    result: dict[str, dict[str, ExpectedAnswer]] = {}
    for item in items:
        fixture = result.setdefault(item.fixture_id, {})
        if item.question_id in fixture:
            raise InvalidRequest(
                "Duplicate fixture review",
                code="thread.publication.fixture_cq_duplicate",
            )
        fixture.update(reviewed_answers([item]))
    return result


@dataclass(frozen=True)
class PublicationTarget:
    """The configured model repository and its Git and journal ports."""

    repository: str
    git: GitPublisher
    operations_factory: Callable[[PipelineRuntime], PublicationOperations]


def create_publishing_router(
    *,
    scope: Callable[..., Awaitable[ThreadScope]],
    service_factory: Callable[[], Awaitable[PipelineRuntime]],
    check_branch: Callable[[str], Awaitable[None]],
    target: PublicationTarget,
) -> APIRouter:
    router = APIRouter()
    repository, git, operations_factory = (
        target.repository,
        target.git,
        target.operations_factory,
    )

    @router.get(
        "/{thread_id}/publication/readiness", response_model=PublicationReadiness
    )
    async def readiness(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> PublicationReadiness:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.get(thread_id, owner)
            await check_branch(thread.branch)
            head = await asyncio.to_thread(git.head, repository, thread.branch)
            if thread.prepared is None:
                return PublicationReadiness(
                    expected_head_sha=head,
                    expected_revision=thread.revision,
                    draft_item_id=None,
                    draft_revision=None,
                    questions=[],
                    existing_questions=[],
                    accepted_fixture_ids=[],
                    required_fixture_question_ids=[],
                    shape_review_status="review_required",
                    blockers=["Thread has no prepared result"],
                )
            work = await service.store.prepared_for(thread)
            checkpoints = await service.store.checkpoints(thread)
            models = [
                c
                for c in checkpoints
                if c.result is not None and c.result.reference.kind == "model"
            ]
            questions, existing, fixtures, required, blockers = [], [], [], [], []
            target = models[-1].result if models else None
            if target is None:
                blockers.append("Thread has no model result")
            else:
                results = {
                    c.step_id: c.result for c in checkpoints if c.result is not None
                }
                step = next(
                    item
                    for item in work.steps
                    if item.id == target.reference.producer_id
                )
                plan = results.get(
                    step.inputs["plan"], work.bound_inputs.get(step.inputs["plan"])
                )
                if plan is None:
                    blockers.append("Model has no bound plan")
                else:
                    proposed = PlanProposal.model_validate_json(
                        json.dumps(plan.payload)
                    )
                    model = ModelProposal.model_validate_json(
                        json.dumps(target.payload)
                    )
                    queries = {
                        query.question_id: query.query for query in model.queries
                    }
                    questions = [
                        question_view(
                            item.id,
                            item.question,
                            item.scope,
                            queries.get(item.id, ""),
                            identity=CQReviewIdentity(
                                origin=f"pipeline:{plan.reference.producer_id}",
                                revision=plan.reference.sha256,
                                status="unreviewed",
                                artifact=plan.reference,
                            ),
                        )
                        for item in proposed.questions
                    ]
                    required = [item.id for item in proposed.questions]
                context = OntologyContext.model_validate_json(
                    json.dumps(step.context["ontology"])
                )
                existing = cq_review_questions(context.base.cqs)
                fixtures = [
                    fixture.fixture_id for fixture in context.base.accepted_examples
                ]
                accepted = await service.store.database["accepted_results"].find_one(
                    {
                        "owner_id": owner.owner_id,
                        "project_id": owner.project_id,
                        "reference": target.reference.model_dump(mode="json"),
                    }
                )
                if accepted is None:
                    blockers.append("Exact model result must be accepted")
            origin = target.reference.origin if target else None
            return PublicationReadiness(
                expected_head_sha=head,
                expected_revision=thread.revision,
                draft_item_id=origin.item_id if origin else None,
                draft_revision=origin.draft_revision if origin else None,
                questions=questions,
                existing_questions=existing,
                accepted_fixture_ids=fixtures,
                required_fixture_question_ids=required,
                shape_review_status="review_required",
                blockers=blockers,
            )

    @router.post(
        "/{thread_id}/publication/prepare", response_model=PublicationPreparation
    )
    async def prepare_publication(
        thread_id: str, body: PreparePublication, owner: ThreadScope = Depends(scope)
    ) -> PublicationPreparation:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.get(thread_id, owner)
            await check_branch(thread.branch)
            candidate, evidence = await PipelinePublication(
                service.store,
                git,
                operations_factory(service),
                settings=service.settings,
            ).prepare(
                thread_id,
                owner,
                expected_revision=body.expected_revision,
                draft_item_id=body.draft_item_id,
                draft_revision=body.draft_revision,
                repository=repository,
                expected_head=body.expected_head_sha,
                reviews=PublicationReviews(
                    reviewed_answers(body.reviewed_cqs),
                    body.shapes_review_revision,
                    reviewed_answers(body.current_sample_cqs),
                    _fixture_answers(body.reviewed_fixture_cqs),
                ),
            )
            return PublicationPreparation(
                candidate_sha256=evidence.candidate_sha256,
                acknowledgement_sha256=evidence.acknowledgement_sha256,
                expected_head_sha=candidate.expected_head,
                source_and_output_hashes=dict(evidence.file_hashes),
                owned_source_review={
                    path: candidate.source_files[path].decode("utf-8")
                    for path in candidate.validation.candidate_owned_paths
                },
                report=ValidationReportView.model_validate(asdict(evidence.report)),
            )

    @router.post("/{thread_id}/publish", response_model=PublicationReceipt)
    async def publish_publication(
        thread_id: str, body: PublishPublication, owner: ThreadScope = Depends(scope)
    ) -> PublicationReceipt:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.get(thread_id, owner)
            await check_branch(thread.branch)
            tag = build_scoped_tag_name(thread.branch, body.version)
            row = await service.store.database["publication_preparations"].find_one(
                {
                    "_id": body.acknowledgement_sha256,
                    "owner_id": owner.owner_id,
                    "project_id": owner.project_id,
                    "thread_id": thread_id,
                }
            )
            if (
                row is None
                or row["reference"]["origin"]["item_id"] != body.draft_item_id
                or row["reference"]["origin"]["draft_revision"] != body.draft_revision
                or row["expected_head"] != body.expected_head_sha
            ):
                raise InvalidRequest(
                    "Publication acknowledgement differs from selected result",
                    code="publication.acknowledgement.stale",
                )
            commit = await PipelinePublication(
                service.store,
                git,
                operations_factory(service),
                settings=service.settings,
            ).publish(
                thread_id,
                owner,
                body.acknowledgement_sha256,
                operation_id=body.operation_id,
                tag=tag,
                version=body.version,
            )
            return PublicationReceipt(
                commit_sha=commit, tag=tag, candidate_sha256=row["candidate_sha256"]
            )

    return router
