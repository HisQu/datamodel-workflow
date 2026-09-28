"""Manual, revision-bound CQ decisions in an owner's existing thread history."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal, cast

from pydantic import Field, model_validator

from ..content_hash import json_sha256, utf8_sha256
from ..generation.context import FrozenModel
from ..generation.modelling import SelectedCQs
from ..generation.pipelines import resolve_installed_pipeline
from ..generation.prompts import parse_prompt_set
from ..generation.stages.modelling import (
    MAX_PROPOSED_QUESTIONS, CQProposal, PlanProposal, ProposedQuestion,
)
from ..text_references import DocumentRef
from .models import ModellingDraftRef, ThreadScope
from .modelling_drafts import draft_evidence_documents, load_saved_modelling_draft
from .prepared import CheckFrozenSources
from .repository import MongoDocument, ThreadConflict
from .service import ThreadService


class DraftCQSource(FrozenModel):
    kind: Literal["draft"]
    item_id: str = Field(min_length=1, max_length=120)
    revision: int = Field(strict=True, ge=1)
    stage_id: str = Field(min_length=1, max_length=120)


class DecisionCQSource(FrozenModel):
    kind: Literal["decision"]
    item_id: str = Field(min_length=1, max_length=120)


class IntentCQSource(FrozenModel):
    kind: Literal["intent"]
    item_id: str = Field(min_length=1, max_length=120)


@dataclass(frozen=True)
class LoadedCQDecision:
    item: MongoDocument
    evidence_documents: tuple[DocumentRef, ...]


class CQDecisionRequest(FrozenModel):
    operation_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    source: DraftCQSource | DecisionCQSource | IntentCQSource = Field(discriminator="kind")
    action: Literal["author", "keep", "reword", "merge", "split", "defer", "retire"]
    source_question_ids: tuple[str, ...] = Field(
        max_length=MAX_PROPOSED_QUESTIONS,
    )
    results: tuple[ProposedQuestion, ...] = Field(
        default=(), max_length=MAX_PROPOSED_QUESTIONS,
    )
    reason: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def bounded_decision(self) -> CQDecisionRequest:
        if len(set(self.source_question_ids)) != len(self.source_question_ids):
            raise ValueError("select each source question once")
        if isinstance(self.source, IntentCQSource) != (self.action == "author"):
            raise ValueError("author requires saved initial intent; other actions require CQ sources")
        if self.action == "author":
            if self.source_question_ids or not self.results:
                raise ValueError("author requires resulting questions and no source question IDs")
        elif not self.source_question_ids:
            raise ValueError("select at least one source question")
        if not self.reason.strip():
            raise ValueError("decision reason must contain text")
        return self


def transform_questions(
    source: dict[str, Any], request: CQDecisionRequest,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Apply one explicit operation and retain every unselected question in order."""
    questions = tuple(ProposedQuestion.model_validate(value) for value in source["questions"])
    if request.action == "author":
        if questions:
            raise ValueError("author requires an initial intent source")
        collection = {"questions": [question.model_dump(mode="json") for question in request.results],
                      "unresolved": []}
        CQProposal.model_validate_json(json.dumps(collection))
        return collection, []
    selected = set(request.source_question_ids)
    source_by_id = {question.id: question for question in questions}
    if len(source_by_id) != len(questions) or not selected <= source_by_id.keys():
        raise ValueError("selected question IDs must exist in the exact source")
    results = request.results
    action = request.action
    count = len(selected)
    if action in {"keep", "reword"}:
        if count != 1 or len(results) != 1 or results[0].id != request.source_question_ids[0]:
            raise ValueError("keep/reword requires one source and one result with the same ID")
        unchanged = results[0] == source_by_id[request.source_question_ids[0]]
        if unchanged != (action == "keep"):
            raise ValueError("keep must preserve the exact question; reword must change it")
    elif action == "merge":
        if count < 2 or len(results) != 1:
            raise ValueError("merge requires multiple sources and one result")
    elif action == "split":
        if count != 1 or len(results) < 2:
            raise ValueError("split requires one source and multiple results")
    elif results:
        raise ValueError("defer/retire cannot create result questions")
    result_ids = [question.id for question in results]
    untouched = [question for question in questions if question.id not in selected]
    if len(set(result_ids)) != len(result_ids) or set(result_ids) & {q.id for q in untouched}:
        raise ValueError("result question IDs must be distinct from each other and retained questions")
    if len(untouched) + len(results) > MAX_PROPOSED_QUESTIONS:
        raise ValueError("result has too many questions")
    first = next(index for index, question in enumerate(questions) if question.id in selected)
    insertion = sum(question.id not in selected for question in questions[:first])
    combined = untouched[:insertion] + list(results) + untouched[insertion:]
    collection = {
        "questions": [question.model_dump(mode="json") for question in combined],
        "unresolved": list(source.get("unresolved", ())),
    }
    links = [
        {"source_question_id": source_id, "result_question_id": result.id}
        for source_id in request.source_question_ids for result in results
    ]
    return collection, links


async def _draft_source(
    service: ThreadService, thread_id: str, scope: ThreadScope, branch: str,
    source: DraftCQSource, check_frozen_sources: CheckFrozenSources | None,
) -> tuple[dict[str, Any], dict[str, Any], tuple[DocumentRef, ...]]:
    prepared, output = await load_saved_modelling_draft(
        service, scope, ModellingDraftRef(
            model_thread_id=thread_id, draft_item_id=source.item_id,
            draft_revision=source.revision,
        ), branch, check_frozen_sources=check_frozen_sources,
    )
    stage = next((item for item in output.stages if item.stage_id == source.stage_id), None)
    frozen_stage = next((item for item in resolve_installed_pipeline(
        parse_prompt_set(prepared.prompt_yaml), "datamodel",
    ) if item.id == source.stage_id), None)
    if (stage is None or frozen_stage is None or frozen_stage.parser not in {"cq", "plan"}
            or stage.proposal_kind != frozen_stage.parser or not stage.report.valid
            or not isinstance(stage.proposal, (CQProposal, PlanProposal))):
        raise ValueError("select a valid CQ or plan stage from this saved draft")
    proposal = stage.proposal
    collection = {
        "questions": [question.model_dump(mode="json") for question in proposal.questions],
        "unresolved": list(proposal.unresolved),
    }
    item = await service.repository.items.find_one({
        "thread_id": thread_id, "item_id": source.item_id,
        "type": "draft", "body.revision": source.revision,
    })
    if item is None:
        raise LookupError("selected modelling draft not found")
    identity = {
        "attempt_item_id": item["body"]["attempt_id"],
        "input_sha256": output.input_sha256,
        "prompt_sha256": output.prompt_sha256,
        "proposal_kind": stage.proposal_kind,
    }
    references = draft_evidence_documents(prepared, output)
    return collection, identity, references


async def require_cq_decision_lineage(
    service: ThreadService, thread_id: str, scope: ThreadScope, branch: str,
    item: MongoDocument, check_frozen_sources: CheckFrozenSources | None,
) -> tuple[DocumentRef, ...]:
    """Recheck exact discovered evidence behind every reused CQ decision."""
    seen: set[str] = set()
    repository = service.repository
    while True:
        item_id = item["item_id"]
        if item_id in seen:
            raise ValueError("saved CQ decision lineage contains a cycle")
        seen.add(item_id)
        body = item["body"]
        if json_sha256(body["result"]) != body["result_sha256"]:
            raise ValueError("saved CQ decision result differs from its hash")
        source = body["source"]
        kind = source["kind"]
        if kind == "decision":
            previous = await repository.items.find_one({
                "thread_id": thread_id, "item_id": source["item_id"],
                "type": "cq_decision",
            })
            if previous is None:
                raise LookupError("saved CQ decision source is missing")
            if (source["source_decision_sha256"] != previous["body"]["result_sha256"]
                    or source["source_sha256"] != json_sha256(source["collection"])
                    or source["collection"] != previous["body"]["result"]):
                raise ValueError("saved CQ decision source differs from its lineage")
            item = previous
            continue
        if kind == "draft":
            draft = DraftCQSource.model_validate({
                key: source[key] for key in ("kind", "item_id", "revision", "stage_id")
            })
            collection, identity, references = await _draft_source(
                service, thread_id, scope, branch, draft, check_frozen_sources,
            )
            if (source["source_sha256"] != json_sha256(collection)
                    or source["collection"] != collection
                    or any(source[key] != value for key, value in identity.items())):
                raise ValueError("saved CQ decision draft source differs from its lineage")
            return references
        if kind == "intent":
            if source["item_id"] != f"{thread_id}:initial":
                raise ValueError("saved CQ decision intent source differs from its lineage")
            initial = await repository.items.find_one({
                "thread_id": thread_id, "item_id": source["item_id"],
                "type": "user_message",
            })
            if initial is None:
                raise LookupError("saved initial intent source is missing")
            text = initial["body"]["text"]
            if (source["source_sha256"] != utf8_sha256(text)
                    or source["intent_text"] != text
                    or source["intent_sequence"] != initial["sequence"]
                    or source["collection"] != {"questions": [], "unresolved": []}):
                raise ValueError("saved CQ decision intent source differs from its lineage")
            return ()
        raise ValueError("saved CQ decision source has an unknown kind")


async def _resolved_source(
    service: ThreadService, thread_id: str, scope: ThreadScope,
    branch: str, source: DraftCQSource | DecisionCQSource | IntentCQSource,
    check_frozen_sources: CheckFrozenSources | None,
) -> dict[str, Any]:
    repository = service.repository
    source_sha256: str | None = None
    if isinstance(source, DraftCQSource):
        collection, identity, _references = await _draft_source(
            service, thread_id, scope, branch, source, check_frozen_sources,
        )
    elif isinstance(source, IntentCQSource):
        if source.item_id != f"{thread_id}:initial":
            raise ValueError("select the saved initial intent")
        item = await repository.items.find_one({
            "thread_id": thread_id, "item_id": source.item_id, "type": "user_message",
        })
        if item is None:
            raise LookupError("saved initial intent not found in this thread")
        text = item["body"]["text"]
        collection = {"questions": [], "unresolved": []}
        identity = {"intent_text": text, "intent_sequence": item["sequence"]}
        source_sha256 = utf8_sha256(text)
    else:
        item = await repository.items.find_one({
            "thread_id": thread_id, "item_id": source.item_id, "type": "cq_decision",
        })
        if item is None:
            raise LookupError("selected CQ decision not found in this thread")
        await require_cq_decision_lineage(
            service, thread_id, scope, branch, item, check_frozen_sources,
        )
        collection = item["body"]["result"]
        identity = {"source_decision_sha256": item["body"]["result_sha256"]}
    return {
        **source.model_dump(mode="json"), "collection": collection,
        "source_sha256": source_sha256 or json_sha256(collection),
        **identity,
    }


async def save_cq_decision(
    service: ThreadService, thread_id: str, scope: ThreadScope,
    *, expected_revision: int, request: CQDecisionRequest,
    check_frozen_sources: CheckFrozenSources | None = None,
) -> MongoDocument:
    """Replay by operation identity or append one immutable decision with CAS."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    canonical = request.model_dump(mode="json")
    existing = await repository.items.find_one({
        "thread_id": thread_id, "item_id": request.operation_id,
    })
    if existing is not None:
        if existing["type"] == "cq_decision" and existing["body"]["request"] == canonical:
            return cast(MongoDocument, existing)
        raise ThreadConflict("CQ operation ID reused with different request", thread)
    if thread["revision"] != expected_revision:
        raise ThreadConflict("stale thread revision", thread)
    if thread["task"] != "datamodel":
        raise ThreadConflict("thread is not a modelling thread", thread)
    source = await _resolved_source(service, thread_id, scope, thread["branch"],
                                    request.source, check_frozen_sources)
    result, links = transform_questions(source["collection"], request)
    body = {
        "request": canonical, "source": source,
        "links": links,
        "result": result, "result_sha256": json_sha256(result),
        "actor_id": scope.owner_id,
    }
    try:
        return await repository._record(
            thread_id, scope, item_id=request.operation_id, kind="cq_decision",
            body=body, expected_revision=expected_revision,
            required={"task": "datamodel", "accept_operation_id": None},
        )
    except ThreadConflict:
        existing = await repository.items.find_one({
            "thread_id": thread_id, "item_id": request.operation_id,
        })
        if existing is not None and existing["type"] == "cq_decision" and existing["body"]["request"] == canonical:
            return cast(MongoDocument, existing)
        raise


def selected_cqs_from_item(
    item: MongoDocument, *, evidence_documents: tuple[DocumentRef, ...] = (),
) -> SelectedCQs:
    """Freeze an already scoped decision item; empty results cannot generate."""
    if item["type"] != "cq_decision":
        raise ValueError("selected item is not a CQ decision")
    body = item["body"]
    if json_sha256(body["result"]) != body["result_sha256"]:
        raise ValueError("saved CQ decision result differs from its hash")
    proposal = CQProposal.model_validate_json(json.dumps(body["result"]))
    return SelectedCQs(
        thread_id=item["thread_id"], decision_item_id=item["item_id"],
        result_sha256=body["result_sha256"], proposal=proposal,
        evidence_documents=evidence_documents,
    )


async def load_cq_decision_item(
    service: ThreadService, thread_id: str, scope: ThreadScope, item_id: str,
    *, branch: str, expected_revision: int | None = None,
    check_frozen_sources: CheckFrozenSources | None = None,
) -> LoadedCQDecision:
    """Read exact decision metadata, including sequence for a later modelling turn."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    if expected_revision is not None and thread["revision"] != expected_revision:
        raise ThreadConflict("stale thread revision", thread)
    if thread["task"] != "datamodel" or thread["branch"] != branch:
        raise ThreadConflict("selected CQ decision differs from task or branch", thread)
    item = await repository.items.find_one({
        "thread_id": thread_id, "item_id": item_id, "type": "cq_decision",
    })
    if item is None:
        raise LookupError("selected CQ decision not found in this thread")
    references = await require_cq_decision_lineage(
        service, thread_id, scope, branch, item, check_frozen_sources,
    )
    return LoadedCQDecision(cast(MongoDocument, item), references)
