"""Two-step publication API: inspect exact checked bytes, then acknowledge them."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, model_validator
from pyparsing import ParseException
from rdflib.plugins.sparql.algebra import translateQuery
from rdflib.plugins.sparql.parser import parseQuery

from ..generation.modelling_inputs import PreparedModellingRun
from ..generation.modelling_output import ModellingOutput, selected_proposals
from ..ontology_versions import build_scoped_tag_name
from ..publishing import GitPublisher, PublicationOperations, check_candidate, publish
from ..publishing.preparation import reviewed_thread_candidate
from ..threads.modelling_drafts import require_draft_sources
from ..threads.models import ThreadScope
from ..threads.prepared import CheckFrozenSources, prepared_run
from ..threads.service import ThreadService
from ..validation.models import ExpectedAnswer, RdfTerm, applicable_cqs
from .thread_contracts import RequestModel, RevisionRequest, thread_errors


class ReviewedCQ(RequestModel):
    question_id: str = Field(min_length=1, max_length=120)
    reviewed_revision: str = Field(min_length=1, max_length=120)
    ask: bool | None = None
    rows: list[dict[str, RdfTerm]] | None = None

    @model_validator(mode="after")
    def outcome(self) -> ReviewedCQ:
        if (self.ask is None) == (self.rows is None):
            raise ValueError("select exactly one reviewed ASK or SELECT outcome")
        return self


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
    operation_id: str = Field(min_length=1, max_length=120,
                              pattern=r"^[a-zA-Z0-9_-]+$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")


def _answers(items: list[ReviewedCQ]) -> dict[str, ExpectedAnswer]:
    if len({item.question_id for item in items}) != len(items):
        raise ValueError("duplicate reviewed CQ decision")
    return {item.question_id: ExpectedAnswer(
        reviewed_revision=item.reviewed_revision, ask=item.ask,
        rows=tuple(item.rows) if item.rows is not None else None,
    ) for item in items}


def _query_details(query: str) -> tuple[str, list[str]]:
    if not query:
        return "unsupported", []
    try:
        parsed = parseQuery(query)
        operation = parsed[1].name
        if operation == "SelectQuery":
            variables = [str(item) for item in translateQuery(parsed).algebra.PV]
            return "SELECT", variables
    except (ParseException, ValueError, TypeError):
        return "unsupported", []
    return ("ASK", []) if operation == "AskQuery" else ("unsupported", [])


def _fixture_answers(items: list[ReviewedFixtureCQ]) -> dict[str, dict[str, ExpectedAnswer]]:
    result: dict[str, dict[str, ExpectedAnswer]] = {}
    for item in items:
        fixture = result.setdefault(item.fixture_id, {})
        if item.question_id in fixture:
            raise ValueError("duplicate reviewed fixture CQ decision")
        fixture[item.question_id] = _answers([item])[item.question_id]
    return result


def create_publishing_router(
    *, scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ThreadService]],
    check_branch: Callable[[str], Awaitable[None]], repository: str,
    git: GitPublisher,
    operations_factory: Callable[[ThreadService], PublicationOperations],
    check_frozen_sources: CheckFrozenSources | None = None,
) -> APIRouter:
    router = APIRouter()

    @router.get("/{thread_id}/publication/readiness")
    async def readiness(thread_id: str,
                        owner: ThreadScope = Depends(scope)) -> dict[str, Any]:  # noqa: B008
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread["branch"])
            head = await asyncio.to_thread(git.head, repository, thread["branch"])
            current = thread.get("current_draft")
            blockers: list[str] = []
            questions: list[dict[str, Any]] = []
            existing_questions: list[dict[str, Any]] = []
            fixtures: list[str] = []
            required_fixture_question_ids: list[str] = []
            work = prepared_run(thread["work"]["prepared"]) if thread.get("work") else None
            if thread.get("task") != "datamodel" or not current:
                blockers.append("thread has no current modelling draft")
            elif thread.get("status") != "accepted":
                blockers.append("current modelling draft needs owner review")
            if current:
                item = await service.repository.items.find_one({
                    "thread_id": thread_id, "item_id": current["item_id"], "type": "draft"})
                if item is None:
                    blockers.append("current draft audit is incomplete")
                else:
                    output = ModellingOutput.model_validate_json(json.dumps(item["body"]["content"]))
                    if isinstance(work, PreparedModellingRun):
                        await require_draft_sources(
                            service.repository, owner, work, output, check_frozen_sources,
                        )
                    selected = (
                        selected_proposals(work, output)
                        if isinstance(work, PreparedModellingRun) and output.kind == "datamodel" else None
                    )
                    plan, model = (selected.plan, selected.model) if selected else (None, None)
                    if output.kind != "datamodel":
                        blockers.append(f"independent {output.kind} draft cannot be published as an ontology")
                    elif plan is None or model is None:
                        blockers.append("draft has no parsed plan and model")
                    else:
                        queries = {query.question_id: query.query for query in model.queries}
                        for question in plan.questions:
                            query = queries.get(question.id, "")
                            kind, variables = _query_details(query)
                            questions.append({"question_id": question.id,
                                              "question": question.question,
                                              "scope": question.scope,
                                              "query": query, "query_kind": kind,
                                              "variables": variables})
                        if any(question["query_kind"] == "unsupported" for question in questions):
                            blockers.append("some generated questions lack supported ASK/SELECT queries")
                    if not output.report.valid:
                        blockers.append("draft technical checks failed")
            if isinstance(work, PreparedModellingRun):
                base = work.inputs.base
                for cq in applicable_cqs(base):
                    kind, variables = _query_details(cq.query or "")
                    existing_questions.append({
                        "question_id": cq.cq_id, "question": cq.question,
                        "scope": cq.scope, "query": cq.query or "",
                        "query_kind": kind, "variables": variables,
                    })
                if any(question["query_kind"] == "unsupported"
                       for question in existing_questions):
                    blockers.append("some existing questions lack supported ASK/SELECT queries")
                fixtures = [item.fixture_id for item in work.inputs.base.accepted_examples]
                required_fixture_question_ids = [question["question_id"]
                    for question in questions
                    if question["scope"] == work.inputs.base.policy.scope]
            return {"expected_head_sha": head,
                    "draft_item_id": current["item_id"] if current else None,
                    "draft_revision": current["revision"] if current else None,
                    "expected_revision": thread["revision"],
                    "questions": questions,
                    "existing_questions": existing_questions,
                    "accepted_fixture_ids": fixtures,
                    "required_fixture_question_ids": required_fixture_question_ids,
                    "shape_review_status": "requires_explicit_review",
                    "blockers": blockers}

    async def candidate(thread_id: str, owner: ThreadScope, body: PreparePublication,
                        service: ThreadService) -> Any:
        thread = await service.repository.get(thread_id, owner)
        await check_branch(thread["branch"])
        return await reviewed_thread_candidate(
            service, thread_id, owner, expected_revision=body.expected_revision,
            draft_item_id=body.draft_item_id, draft_revision=body.draft_revision,
            expected_head=body.expected_head_sha, repository=repository,
            reviewed_cqs=_answers(body.reviewed_cqs),
            reviewed_current_cqs=_answers(body.current_sample_cqs),
            reviewed_fixtures=_fixture_answers(body.reviewed_fixture_cqs),
            shapes_review_revision=body.shapes_review_revision,
            check_frozen_sources=check_frozen_sources)

    @router.post("/{thread_id}/publication/prepare")
    async def prepare(thread_id: str, body: PreparePublication,
                      owner: ThreadScope = Depends(scope)) -> dict[str, Any]:  # noqa: B008
        with thread_errors():
            service = await service_factory()
            proposed = await candidate(thread_id, owner, body, service)
            if await asyncio.to_thread(git.head, repository, proposed.branch) != proposed.expected_head:
                raise HTTPException(409, "branch moved since draft review")
            evidence = await asyncio.to_thread(check_candidate, proposed)
            collection = service.repository.threads.database["publication_preparations"]
            await collection.update_one(
                {"_id": evidence.acknowledgement_sha256},
                {"$setOnInsert": {"thread_id": thread_id,
                                   "owner_id": owner.owner_id,
                                   "project_id": owner.project_id,
                                   "candidate_sha256": evidence.candidate_sha256,
                                   "request": body.model_dump(mode="json")}},
                upsert=True)
            return {"candidate_sha256": evidence.candidate_sha256,
                    "acknowledgement_sha256": evidence.acknowledgement_sha256,
                    "expected_head_sha": proposed.expected_head,
                    "owned_source_review": {
                        path: proposed.source_files[path].decode("utf-8")
                        for path in proposed.validation.candidate_owned_paths},
                    "source_and_output_hashes": evidence.file_hashes,
                    "report": asdict(evidence.report)}

    @router.post("/{thread_id}/publish")
    async def publish_route(thread_id: str, body: PublishPublication,
                            owner: ThreadScope = Depends(scope)) -> dict[str, str]:  # noqa: B008
        with thread_errors():
            service = await service_factory()
            collection = service.repository.threads.database["publication_preparations"]
            stored = await collection.find_one({"_id": body.acknowledgement_sha256,
                                                "thread_id": thread_id,
                                                "owner_id": owner.owner_id,
                                                "project_id": owner.project_id})
            if stored is None:
                raise HTTPException(409, "prepare and review this exact publication first")
            preparation = PreparePublication.model_validate(stored["request"])
            if (preparation.expected_revision != body.expected_revision
                    or preparation.draft_item_id != body.draft_item_id
                    or preparation.draft_revision != body.draft_revision
                    or preparation.expected_head_sha != body.expected_head_sha):
                raise HTTPException(409, "publication acknowledgement is stale")
            proposed = await candidate(thread_id, owner, preparation, service)
            tag = build_scoped_tag_name(proposed.branch, body.version)
            commit = await publish(proposed, body.acknowledgement_sha256,
                                   operation_id=body.operation_id,
                                   tag=tag, version=body.version,
                                   git=git, operations=operations_factory(service))
            return {"commit_sha": commit, "tag": tag,
                    "candidate_sha256": stored["candidate_sha256"]}

    return router
