"""Durable batch manifests whose jobs are ordinary queued threads."""

from __future__ import annotations

from ..errors import IntegrityViolation, InvalidRequest, ResourceNotFound

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Literal, cast

from pymongo.errors import DuplicateKeyError
from pymongo.write_concern import WriteConcern

from ..content_hash import json_sha256
from ..extraction.config import ExtractionLimits
from ..extraction.prepared import PreparedExtractionRun
from ..generation.context import CompletionSelection, PreparedRun, WorkflowContextChoice
from ..generation.modelling import PreparedModellingRun
from ..generation.prompts import PersonalPromptChoice
from .models import ModellingDraftRef, ThreadCreate, ThreadScope
from .prepared import (CheckFrozenSources, PreparedWork, make_attempt, prepared_documents,
                       prepared_evidence_documents, prepared_payload)
from .queue import queued_work
from .repository import MongoDocument, ThreadConflict, check_document_budget
from .run_preview import prepared_input_sha256, prepared_preview
from .service import ThreadService

BatchTask = Literal["annotation", "datamodel", "extraction"]
PrepareBatch = Callable[
    [str, str, str, CompletionSelection, PersonalPromptChoice | None, ThreadScope],
    Awaitable[PreparedWork],
]
SUMMARY_FIELDS = {"_id": 1, "owner_id": 1, "project_id": 1, "branch": 1,
                  "task": 1, "document_ids": 1, "created_at": 1,
                  "candidate_sha256": 1, "model_draft": 1}
THREAD_STATUS_FIELDS = {"_id": 1, "branch": 1, "status": 1, "current_draft.item_id": 1,
                        "pending_stage_review": 1, "work.last_error": 1, "work.ready": 1}


def batch_thread_id(batch_id: str, position: int) -> str:
    return f"{batch_id}_{position:03d}"


def batch_state(manifest: MongoDocument, threads: list[MongoDocument | None]) -> MongoDocument:
    items = []
    for position, (document_id, thread) in enumerate(zip(manifest["document_ids"], threads)):
        if thread is None or not (thread.get("work") or {}).get("ready"):
            raise RuntimeError("committed batch child is missing executable work")
        items.append({
            "document_id": document_id,
            "thread_id": batch_thread_id(manifest["_id"], position),
            "status": thread["status"],
            "draft_item_id": (thread.get("current_draft") or {}).get("item_id"),
            "pending_stage_review": thread.get("pending_stage_review"),
            "last_error": (thread.get("work") or {}).get("last_error"),
        })
    result = {
        "batch_id": manifest["_id"], "branch": manifest["branch"],
        "task": manifest["task"], "created_at": manifest["created_at"],
        "items": items, "total": len(items),
        "finished": sum(item["status"] not in {"queued", "running"}
                        and item["pending_stage_review"] is None for item in items),
    }
    if manifest["task"] == "extraction":
        result.update({"authority": "draft", "release_authorized": False,
                       "candidate_sha256": manifest["candidate_sha256"],
                       "model_draft": manifest["model_draft"]})
    return result


def _shared_identity(run: PreparedWork) -> tuple[object, ...]:
    """One frozen batch contract; per-document source/input hashes may differ."""
    if isinstance(run, PreparedExtractionRun):
        return ("extraction", run.candidate.candidate_sha256,
                run.candidate.prompt_sha256, run.candidate.contract_sha256,
                run.candidate.model_draft, run.selection,
                run.model_dump(include=set(ExtractionLimits.model_fields)))
    if isinstance(run, PreparedModellingRun):
        inputs = run.inputs
        return ("datamodel", run.prompt_source, run.prompt_sha256,
                inputs.snapshot, inputs.configuration_sha256, inputs.selection,
                inputs.context_choice, inputs.target_module_id, inputs.target_module_path)
    return ("annotation", run.snapshot, run.configuration_sha256,
            run.prompt_sha256, run.selection)


class BatchService:
    """One atomic manifest/child publication; each child owns its frozen work."""

    def __init__(self, service: ThreadService, *, max_batch_documents: int) -> None:
        if max_batch_documents < 1:
            raise ValueError("configured batch document limit must be positive")
        self.service = service
        self.max_batch_documents = max_batch_documents
        self.batches = service.repository.threads.database["thread_batches"]

    async def ensure_indexes(self) -> None:
        await self.batches.create_index([
            ("owner_id", 1), ("project_id", 1), ("branch", 1), ("created_at", -1),
        ])

    @staticmethod
    def _scope(batch_id: str, scope: ThreadScope) -> MongoDocument:
        return {"_id": batch_id, **scope.model_dump()}

    async def summary(self, batch_id: str, scope: ThreadScope) -> MongoDocument:
        manifest = await self.batches.find_one(self._scope(batch_id, scope), SUMMARY_FIELDS)
        if manifest is None:
            raise ResourceNotFound("batch not found in owner/project scope")
        return cast(MongoDocument, manifest)

    @staticmethod
    def _validate_prepared(prepared: list[PreparedWork], document_ids: list[str],
                           scope: ThreadScope, branch: str, intent: str, selection: CompletionSelection,
                           task: BatchTask, model_draft: ModellingDraftRef | None,
                           candidate_sha256: str | None) -> None:
        if any(len(prepared_documents(run)) != 1
               or prepared_documents(run)[0].document_id != document_id
               for run, document_id in zip(prepared, document_ids)):
            raise IntegrityViolation("prepared source does not match requested document")
        first = prepared[0]
        if any(
            prepared_documents(run)[0].project_id != scope.project_id
            or (run.inputs.intent if isinstance(run, PreparedModellingRun) else run.intent) != intent
            or (isinstance(run, PreparedModellingRun) and run.inputs.branch != branch)
            or (run.inputs.selection if isinstance(run, PreparedModellingRun) else run.selection) != selection
            or _shared_identity(run) != _shared_identity(first)
            for run in prepared
        ):
            raise IntegrityViolation("batch inputs must share owner scope, intent, model and frozen configuration")
        if task == "extraction":
            if (not isinstance(first, PreparedExtractionRun)
                    or first.candidate.candidate_sha256 != candidate_sha256
                    or first.candidate.model_draft != model_draft):
                raise IntegrityViolation("batch extraction candidate differs from requested saved draft")
        elif task == "datamodel":
            if any(not isinstance(run, PreparedModellingRun) for run in prepared):
                raise IntegrityViolation("batch datamodel inputs must be prepared modelling runs")
        elif any(not isinstance(run, PreparedRun) for run in prepared):
            raise IntegrityViolation("batch annotation inputs must be prepared annotations")

    async def _prepare_children(
        self, *, document_ids: list[str], branch: str, intent: str, selection: CompletionSelection,
        personal_prompt: PersonalPromptChoice | None, scope: ThreadScope, prepare: PrepareBatch, task: BatchTask,
        model_draft: ModellingDraftRef | None, candidate_sha256: str | None,
    ) -> list[PreparedWork]:
        if (not 1 <= len(document_ids) <= self.max_batch_documents
                or len(set(document_ids)) != len(document_ids)):
            raise InvalidRequest("select distinct documents within the configured batch limit")
        prepared = [await prepare(document_id, branch, intent, selection, personal_prompt, scope)
                    for document_id in document_ids]
        self._validate_prepared(prepared, document_ids, scope, branch, intent, selection,
                                task, model_draft, candidate_sha256)
        return prepared

    @staticmethod
    def _preview_hash(document_ids: list[str], prepared: list[PreparedWork]) -> str:
        return json_sha256({"task": "datamodel", "items": [
            {"document_id": document_id, "prepared_input_sha256": prepared_input_sha256(run)}
            for document_id, run in zip(document_ids, prepared)
        ]})

    async def preview(
        self, *, scope: ThreadScope, branch: str, intent: str, document_ids: list[str],
        selection: CompletionSelection, personal_prompt: PersonalPromptChoice | None, prepare: PrepareBatch,
    ) -> MongoDocument:
        prepared = await self._prepare_children(
            document_ids=document_ids, branch=branch, intent=intent, selection=selection,
            personal_prompt=personal_prompt, scope=scope, prepare=prepare, task="datamodel",
            model_draft=None, candidate_sha256=None,
        )
        return {"task": "datamodel", "prepared_input_sha256": self._preview_hash(document_ids, prepared),
                "items": [{"document_id": document_id,
                           "preview": prepared_preview(cast(PreparedModellingRun, run))}
                          for document_id, run in zip(document_ids, prepared)]}

    def _child_documents(self, batch_id: str, scope: ThreadScope, branch: str,
                         intent: str, prepared: list[PreparedWork], at: datetime,
                         task: BatchTask, model_draft: ModellingDraftRef | None,
                         ) -> list[tuple[MongoDocument, MongoDocument, MongoDocument]]:
        repository = self.service.repository
        children = []
        for position, run in enumerate(prepared):
            payload = prepared_payload(run)
            thread_id = batch_thread_id(batch_id, position)
            request = ThreadCreate(
                **scope.model_dump(), thread_id=thread_id, task=task,
                branch=branch, documents=prepared_documents(run), initial_message=intent,
                lane="batch", model_draft=model_draft,
            )
            thread, first = repository.initial_documents(request, at)
            attempt = make_attempt(run, (first["item_id"],))
            body, changes = repository.attempt_state(attempt,
                queued_work(payload, self.service.policy, at))
            thread.update({
                "revision": 2, "next_sequence": 3, "pending_item": None,
                **changes,
            })
            audit = repository.item_document(thread_id, attempt.attempt_id, 2,
                "attempt", body, at)
            check_document_budget(thread)
            check_document_budget(audit)
            children.append((thread, first, audit))
        return children

    async def start(
        self, *, batch_id: str, scope: ThreadScope, branch: str, intent: str,
        document_ids: list[str], selection: CompletionSelection, personal_prompt: PersonalPromptChoice | None,
        prepare: PrepareBatch, task: BatchTask = "annotation",
        model_draft: ModellingDraftRef | None = None,
        candidate_sha256: str | None = None,
        context_choice: WorkflowContextChoice | None = None,
        expected_prepared_sha256: str | None = None,
        check_frozen_sources: CheckFrozenSources,
    ) -> MongoDocument:
        identity = {
            "branch": branch, "task": task, "intent": intent,
            "document_ids": document_ids,
            "selection": selection.model_dump(mode="json"),
            "personal_prompt": personal_prompt.model_dump(mode="json") if personal_prompt else None,
            "model_draft": model_draft.model_dump(mode="json") if model_draft else None,
            "candidate_sha256": candidate_sha256,
            **({"context_choice": context_choice.model_dump(mode="json") if context_choice else None,
                "expected_prepared_sha256": expected_prepared_sha256} if task == "datamodel" else {}),
        }
        existing = await self.batches.find_one({"_id": batch_id})
        if existing is not None:
            self._check_identity(existing, scope, identity)
            return await self.status(batch_id, scope)
        prepared = await self._prepare_children(
            document_ids=document_ids, branch=branch, intent=intent, selection=selection,
            personal_prompt=personal_prompt, scope=scope, prepare=prepare, task=task,
            model_draft=model_draft, candidate_sha256=candidate_sha256,
        )
        if task == "datamodel":
            if expected_prepared_sha256 != self._preview_hash(document_ids, prepared):
                raise ThreadConflict("prepared cohort changed since preview")
        repository = self.service.repository
        at = datetime.now(UTC)
        children = self._child_documents(batch_id, scope, branch, intent, prepared, at,
                                         task, model_draft)
        references = tuple(dict.fromkeys(
            document for run in prepared for document in prepared_evidence_documents(run)
        ))
        await check_frozen_sources(self.service.repository, scope, references)
        manifest = {
            "_id": batch_id, **scope.model_dump(), **identity,
            "created_at": at,
        }

        async def publish(session: Any) -> None:
            await self.batches.insert_one(manifest, session=session)
            for thread, first, audit in children:
                await repository.threads.insert_one(thread, session=session)
                await repository.items.insert_one(first, session=session)
                await repository.items.insert_one(audit, session=session)

        try:
            async with self.batches.database.client.start_session() as session:
                await session.with_transaction(publish, write_concern=WriteConcern("majority"))
        except DuplicateKeyError as error:
            manifest = await self.batches.find_one({"_id": batch_id})
            if manifest is None:
                raise ThreadConflict("batch child ID already exists") from error
            self._check_identity(manifest, scope, identity)
        return await self.status(batch_id, scope)

    @staticmethod
    def _check_identity(manifest: MongoDocument, scope: ThreadScope, identity: MongoDocument) -> None:
        if any(manifest.get(key) != value for key, value in {**scope.model_dump(), **identity}.items()):
            raise ThreadConflict("batch ID reused with different scope or frozen request")

    async def status(self, batch_id: str, scope: ThreadScope) -> MongoDocument:
        manifest = await self.summary(batch_id, scope)
        return (await self._states([manifest], scope))[0]

    async def _states(self, manifests: list[MongoDocument], scope: ThreadScope) -> list[MongoDocument]:
        if not manifests:
            return []
        ids = [batch_thread_id(manifest["_id"], position)
               for manifest in manifests for position in range(len(manifest["document_ids"]))]
        rows = await self.service.repository.threads.find({
            "_id": {"$in": ids}, **scope.model_dump(), "lane": "batch",
        }, THREAD_STATUS_FIELDS).to_list(len(ids))
        by_id = {row["_id"]: row for row in rows}
        results = []
        for manifest in manifests:
            children = []
            for position in range(len(manifest["document_ids"])):
                row = by_id.get(batch_thread_id(manifest["_id"], position))
                children.append(row if row and row["branch"] == manifest["branch"] else None)
            results.append(batch_state(manifest, children))
        return results

    async def list_for(self, scope: ThreadScope, branch: str | None = None) -> list[MongoDocument]:
        query = {**scope.model_dump(), **({"branch": branch} if branch else {})}
        manifests = await self.batches.find(query, SUMMARY_FIELDS).sort("created_at", -1).limit(50).to_list(50)
        return await self._states(manifests, scope)
