"""Two-step publication API: inspect exact checked bytes, then acknowledge them."""

from __future__ import annotations

from ..core.execution import BoundedExecutor
from datamodel_workflow.core.errors import InvalidRequest

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import asdict
from ..publishing.core import PublicationCandidate

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from ..generation.modelling_inputs import PreparedModellingRun
from ..generation.modelling_output import ModellingOutput, selected_proposals
from ..ontology_versions import build_scoped_tag_name
from ..publishing.core import (
    GitPublisher,
    PublicationOperations,
    check_candidate,
    publish,
)
from ..threads.publication import (
    PublicationReviews,
    PublicationTarget,
    reviewed_thread_candidate,
)
from ..threads.modelling_drafts import require_draft_sources
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.prepared import CheckFrozenSources
from ..threads.service import ThreadService
from ..validation.models import ExpectedAnswer, applicable_cqs
from ..validation.review import ReviewedCQ as ReviewedCQ, reviewed_answers as _answers
from ..validation.review import CQReviewQuestion, question_view
from .thread_responses import (
    PublicationReadiness,
    PublicationPreparation,
    PublicationReceipt,
)
from .validation_responses import ValidationReportView
from .thread_contracts import RevisionRequest, thread_errors


class ReviewedFixtureCQ(ReviewedCQ):
    fixture_id: str = Field(min_length=1, max_length=120)


class PreparePublication(RevisionRequest):
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)
    expected_head_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    shapes_review_revision: str = Field(min_length=1, max_length=120)
    reviewed_cqs: list[ReviewedCQ]
    current_sample_cqs: list[ReviewedCQ] = Field(default_factory=list)
    reviewed_fixture_cqs: list[ReviewedFixtureCQ] = Field(default_factory=list)


class PublishPublication(RevisionRequest):
    draft_item_id: str = Field(min_length=1, max_length=120)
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
                "duplicate reviewed fixture CQ decision",
                code="thread.publication.fixture_cq_duplicate",
            )
        fixture[item.question_id] = _answers([item])[item.question_id]
    return result


def _question_view(
    question_id: str, question: str, scope: str, query: str
) -> CQReviewQuestion:
    return question_view(question_id, question, scope, query)


def _draft_questions(
    work: PreparedModellingRun | None,
    output: ModellingOutput,
) -> tuple[list[CQReviewQuestion], list[str]]:
    """Expose proposed questions and their publication blockers without accepting them."""
    questions: list[CQReviewQuestion] = []
    blockers: list[str] = []
    selected = (
        selected_proposals(work, output)
        if work and output.kind == "datamodel"
        else None
    )
    plan, model = (selected.plan, selected.model) if selected else (None, None)
    if output.kind != "datamodel":
        blockers.append(
            f"independent {output.kind} draft cannot be published as an ontology"
        )
    elif plan is None or model is None:
        blockers.append("draft has no parsed plan and model")
    else:
        queries = {query.question_id: query.query for query in model.queries}
        questions = [
            _question_view(item.id, item.question, item.scope, queries.get(item.id, ""))
            for item in plan.questions
        ]
        if any(question.query_kind == "unsupported" for question in questions):
            blockers.append(
                "some generated questions lack supported ASK/SELECT queries"
            )
    if not output.report.valid:
        blockers.append("draft technical checks failed")
    return questions, blockers


def create_publishing_router(
    *,
    scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ThreadService]],
    check_branch: Callable[[str], Awaitable[None]],
    repository: str,
    bounded_executor: BoundedExecutor,
    git: GitPublisher,
    operations_factory: Callable[[ThreadService], PublicationOperations],
    check_frozen_sources: CheckFrozenSources | None = None,
) -> APIRouter:
    router = APIRouter()

    @router.get(
        "/{thread_id}/publication/readiness", response_model=PublicationReadiness
    )
    async def readiness(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> PublicationReadiness:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            head = await asyncio.to_thread(git.head, repository, thread.branch)
            current = thread.current_draft
            blockers: list[str] = []
            questions: list[CQReviewQuestion] = []
            existing_questions: list[CQReviewQuestion] = []
            fixtures: list[str] = []
            required_fixture_question_ids: list[str] = []
            work = (
                await service.repository.prepared_for(thread) if thread.work else None
            )
            if thread.task != "datamodel" or not current:
                blockers.append("thread has no current modelling draft")
            elif thread.status != "accepted":
                blockers.append("current modelling draft needs owner review")
            if current:
                item = await service.repository.item_for(thread, current.item_id)
                if item is None or item.type != "draft":
                    blockers.append("current draft audit is incomplete")
                else:
                    output = item.body.content
                    if not isinstance(output, ModellingOutput):
                        raise InvalidRequest(
                            "Select a modelling draft.",
                            code="thread.publication.modelling_required",
                        )
                    if isinstance(work, PreparedModellingRun):
                        await require_draft_sources(
                            service.repository,
                            owner,
                            work,
                            output,
                            check_frozen_sources,
                        )
                    questions, draft_blockers = _draft_questions(
                        work if isinstance(work, PreparedModellingRun) else None,
                        output,
                    )
                    blockers.extend(draft_blockers)
            if isinstance(work, PreparedModellingRun):
                base = work.inputs.target.base
                existing_questions = [
                    _question_view(cq.cq_id, cq.question, cq.scope, cq.query or "")
                    for cq in applicable_cqs(base)
                ]
                if any(
                    question.query_kind == "unsupported"
                    for question in existing_questions
                ):
                    blockers.append(
                        "some existing questions lack supported ASK/SELECT queries"
                    )
                fixtures = [
                    item.fixture_id
                    for item in work.inputs.target.base.accepted_examples
                ]
                required_fixture_question_ids = [
                    question.question_id
                    for question in questions
                    if question.scope == work.inputs.target.base.policy.scope
                ]
            return PublicationReadiness.from_wire(
                {
                    "expected_head_sha": head,
                    "draft_item_id": current.item_id if current else None,
                    "draft_revision": current.revision if current else None,
                    "expected_revision": thread.revision,
                    "questions": questions,
                    "existing_questions": existing_questions,
                    "accepted_fixture_ids": fixtures,
                    "required_fixture_question_ids": required_fixture_question_ids,
                    "shape_review_status": "requires_explicit_review",
                    "blockers": blockers,
                }
            )

    async def candidate(
        thread_id: str,
        owner: ThreadScope,
        body: PreparePublication,
        service: ThreadService,
    ) -> PublicationCandidate:
        thread = await service.repository.get(thread_id, owner)
        await check_branch(thread.branch)
        return await reviewed_thread_candidate(
            service,
            owner,
            ModellingDraftRef(
                model_thread_id=thread_id,
                draft_item_id=body.draft_item_id,
                draft_revision=body.draft_revision,
            ),
            expected_revision=body.expected_revision,
            bounded_executor=bounded_executor,
            target=PublicationTarget(
                repository=repository, expected_head=body.expected_head_sha
            ),
            reviews=PublicationReviews(
                reviewed_cqs=_answers(body.reviewed_cqs),
                reviewed_current_cqs=_answers(body.current_sample_cqs),
                reviewed_fixtures=_fixture_answers(body.reviewed_fixture_cqs),
                shapes_review_revision=body.shapes_review_revision,
            ),
            check_frozen_sources=check_frozen_sources,
        )

    @router.post(
        "/{thread_id}/publication/prepare", response_model=PublicationPreparation
    )
    async def prepare(
        thread_id: str, body: PreparePublication, owner: ThreadScope = Depends(scope)
    ) -> PublicationPreparation:
        with thread_errors():
            service = await service_factory()
            proposed = await candidate(thread_id, owner, body, service)
            if (
                await asyncio.to_thread(git.head, repository, proposed.branch)
                != proposed.expected_head
            ):
                raise HTTPException(409, "branch moved since draft review")
            evidence = await asyncio.to_thread(
                check_candidate, proposed, bounded_executor=bounded_executor
            )
            collection = service.repository.threads.database["publication_preparations"]
            await collection.update_one(
                {"_id": evidence.acknowledgement_sha256},
                {
                    "$setOnInsert": {
                        "thread_id": thread_id,
                        "owner_id": owner.owner_id,
                        "project_id": owner.project_id,
                        "candidate_sha256": evidence.candidate_sha256,
                        "request": body.model_dump(mode="json"),
                    }
                },
                upsert=True,
            )
            return PublicationPreparation.from_wire(
                {
                    "candidate_sha256": evidence.candidate_sha256,
                    "acknowledgement_sha256": evidence.acknowledgement_sha256,
                    "expected_head_sha": proposed.expected_head,
                    "owned_source_review": {
                        path: proposed.source_files[path].decode("utf-8")
                        for path in proposed.validation.candidate_owned_paths
                    },
                    "source_and_output_hashes": evidence.file_hashes,
                    "report": ValidationReportView.model_validate(
                        {
                            **asdict(evidence.report),
                            "blocking": evidence.report.blocking,
                        }
                    ),
                }
            )

    @router.post("/{thread_id}/publish", response_model=PublicationReceipt)
    async def publish_route(
        thread_id: str, body: PublishPublication, owner: ThreadScope = Depends(scope)
    ) -> PublicationReceipt:
        with thread_errors():
            service = await service_factory()
            collection = service.repository.threads.database["publication_preparations"]
            stored = await collection.find_one(
                {
                    "_id": body.acknowledgement_sha256,
                    "thread_id": thread_id,
                    "owner_id": owner.owner_id,
                    "project_id": owner.project_id,
                }
            )
            if stored is None:
                raise HTTPException(
                    409, "prepare and review this exact publication first"
                )
            preparation = PreparePublication.model_validate(stored["request"])
            if (
                preparation.expected_revision != body.expected_revision
                or preparation.draft_item_id != body.draft_item_id
                or preparation.draft_revision != body.draft_revision
                or preparation.expected_head_sha != body.expected_head_sha
            ):
                raise HTTPException(409, "publication acknowledgement is stale")
            proposed = await candidate(thread_id, owner, preparation, service)
            tag = build_scoped_tag_name(proposed.branch, body.version)
            commit = await publish(
                proposed,
                body.acknowledgement_sha256,
                operation_id=body.operation_id,
                tag=tag,
                version=body.version,
                git=git,
                operations=operations_factory(service),
                bounded_executor=bounded_executor,
            )
            return PublicationReceipt.from_wire(
                {
                    "commit_sha": commit,
                    "tag": tag,
                    "candidate_sha256": stored["candidate_sha256"],
                }
            )

    return router
