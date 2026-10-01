"""Durable batch manifests whose jobs are ordinary queued threads."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
import re
from typing import Any, cast

from pymongo.errors import DuplicateKeyError
from pymongo.write_concern import WriteConcern

from datamodel_workflow.core.content_hash import json_sha256
from ..extraction.prepared import PreparedExtractionRun, extraction_configuration_sha256
from ..generation.context import CompletionSelection, PreparedRun
from ..generation.modelling import PreparedModellingRun
from ..generation.prompts import PersonalPromptChoice
from datamodel_workflow.threads.models import Status, ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from .batch_inputs import (
    BatchPreparationRequest,
    BatchStartRequest,
    BatchTask as BatchTask,
)
from .discovery import (
    HISTORY_PAGE_SIZE,
    HISTORY_QUERY_TIMEOUT_MS,
    HistoryPage,
    HistoryFilters,
    created_at_filter,
    history_search,
    older_than,
)
from .prepared import (
    CheckFrozenSources,
    PreparedWork,
    make_attempt,
    prepared_documents,
    prepared_evidence_documents,
)
from .queue import queued_work
from .repository import MongoDocument, ThreadConflict, check_document_budget
from .run_preview import prepared_input_sha256, prepared_preview
from .service import ThreadService

PrepareBatch = Callable[
    [
        str,
        str,
        str,
        CompletionSelection | None,
        PersonalPromptChoice | None,
        ThreadScope,
    ],
    Awaitable[PreparedWork],
]
SUMMARY_FIELDS = {
    "_id": 1,
    "owner_id": 1,
    "project_id": 1,
    "branch": 1,
    "task": 1,
    "document_ids": 1,
    "created_at": 1,
    "candidate_sha256": 1,
    "model_draft": 1,
    "release_sha256": 1,
}
THREAD_STATUS_FIELDS = {
    "_id": 1,
    "branch": 1,
    "status": 1,
    "current_draft.item_id": 1,
    "pending_stage_review": 1,
    "work.last_error": 1,
    "work.ready": 1,
}


def batch_thread_id(batch_id: str, position: int) -> str:
    return f"{batch_id}_{position:03d}"


def batch_state(
    manifest: MongoDocument, threads: list[MongoDocument | None]
) -> MongoDocument:
    items = []
    for position, (document_id, thread) in enumerate(
        zip(manifest["document_ids"], threads, strict=True)
    ):
        if thread is None or not (thread.get("work") or {}).get("ready"):
            raise RuntimeError("committed batch child is missing executable work")
        items.append(
            {
                "document_id": document_id,
                "thread_id": batch_thread_id(manifest["_id"], position),
                "status": thread["status"],
                "draft_item_id": (thread.get("current_draft") or {}).get("item_id"),
                "pending_stage_review": thread.get("pending_stage_review"),
                "last_error": (thread.get("work") or {}).get("last_error"),
            }
        )
    result = {
        "batch_id": manifest["_id"],
        "branch": manifest["branch"],
        "task": manifest["task"],
        "created_at": manifest["created_at"],
        "items": items,
        "total": len(items),
        "finished": sum(
            item["status"] not in {"queued", "running"}
            and item["pending_stage_review"] is None
            for item in items
        ),
    }
    if manifest["task"] == "extraction":
        released = manifest.get("release_sha256") is not None
        result.update(
            {
                "authority": "released" if released else "draft",
                "release_authorized": released,
                "candidate_sha256": manifest["candidate_sha256"],
                "model_draft": manifest["model_draft"],
            }
        )
        if released:
            result["release_sha256"] = manifest["release_sha256"]
    return result


def _shared_identity(run: PreparedWork) -> tuple[object, ...]:
    """One frozen batch contract; per-document source/input hashes may differ."""
    if isinstance(run, PreparedExtractionRun):
        return ("extraction", extraction_configuration_sha256(run))
    if isinstance(run, PreparedModellingRun):
        inputs = run.inputs
        return (
            "datamodel",
            run.prompt_source,
            run.prompt_sha256,
            inputs.scope.snapshot,
            inputs.scope.configuration_sha256,
            inputs.execution.selection,
            inputs.context.context_choice,
            inputs.target.target_module_id,
            inputs.target.edit.target_module_path,
            inputs.execution.limits.max_output_tokens,
            inputs.execution.limits.estimated_output_tokens,
        )
    return (
        "annotation",
        run.snapshot,
        run.configuration_sha256,
        run.prompt_sha256,
        run.selection,
        run.max_output_tokens,
        run.estimated_output_tokens,
    )


class BatchService:
    """One atomic manifest/child publication; each child owns its frozen work."""

    def __init__(self, service: ThreadService, *, max_batch_documents: int) -> None:
        if max_batch_documents < 1:
            raise IntegrityViolation("configured batch document limit must be positive")
        self.service = service
        self.max_batch_documents = max_batch_documents
        self.batches = service.repository.threads.database["thread_batches"]

    async def ensure_indexes(self) -> None:
        await self.batches.create_index(
            [
                ("owner_id", 1),
                ("project_id", 1),
                ("branch", 1),
                ("created_at", -1),
                ("_id", -1),
            ]
        )
        await self.service.repository.threads.create_index(
            [
                ("batch_id", 1),
                ("owner_id", 1),
                ("project_id", 1),
                ("branch", 1),
                ("status", 1),
            ]
        )

    async def migrate_links(
        self, *, after: str = "", limit: int = HISTORY_PAGE_SIZE, apply: bool = False
    ) -> MongoDocument:
        """Explicit bounded upgrade of parent references, without changing audit facts."""
        history_search(None, limit)
        manifests = (
            await self.batches.find({"_id": {"$gt": after}})
            .sort("_id", 1)
            .limit(limit + 1)
            .max_time_ms(HISTORY_QUERY_TIMEOUT_MS)
            .to_list(limit + 1)
        )
        page = manifests[:limit]
        plans: list[tuple[MongoDocument, int]] = []
        for manifest in page:
            identifiers = [
                batch_thread_id(manifest["_id"], position)
                for position in range(len(manifest["document_ids"]))
            ]
            query = {
                "_id": {"$in": identifiers},
                "owner_id": manifest["owner_id"],
                "project_id": manifest["project_id"],
                "branch": manifest["branch"],
                "lane": "batch",
            }
            children = (
                await self.service.repository.threads.find(query, {"batch_id": 1})
                .max_time_ms(HISTORY_QUERY_TIMEOUT_MS)
                .to_list(len(identifiers))
            )
            if len(children) != len(identifiers):
                raise IntegrityViolation(
                    "batch migration cannot resolve every child in its original scope"
                )
            if any(
                child.get("batch_id") not in {None, manifest["_id"]}
                for child in children
            ):
                raise IntegrityViolation(
                    "batch migration found a conflicting parent reference"
                )
            plans.append(
                (
                    {
                        **query,
                        "$or": [{"batch_id": None}, {"batch_id": manifest["_id"]}],
                    },
                    sum(child.get("batch_id") is None for child in children),
                )
            )
        linked = 0
        if apply:
            for manifest, (query, _) in zip(page, plans, strict=True):
                result = await self.service.repository.threads.update_many(
                    query, {"$set": {"batch_id": manifest["_id"]}}
                )
                if result.matched_count != len(manifest["document_ids"]):
                    raise IntegrityViolation(
                        "batch parent references changed during migration"
                    )
                linked += result.modified_count
        return {
            "scanned": len(page),
            "pending": sum(count for _, count in plans),
            "linked": linked,
            "next_after": page[-1]["_id"] if len(manifests) > limit else None,
        }

    @staticmethod
    def _scope(batch_id: str, scope: ThreadScope) -> MongoDocument:
        return {"_id": batch_id, **scope.model_dump()}

    async def summary(self, batch_id: str, scope: ThreadScope) -> MongoDocument:
        manifest = await self.batches.find_one(
            self._scope(batch_id, scope), SUMMARY_FIELDS
        )
        if manifest is None:
            raise ResourceNotFound("batch not found in owner/project scope")
        return cast(MongoDocument, manifest)

    @staticmethod
    def _validate_prepared(
        prepared: list[PreparedWork],
        scope: ThreadScope,
        request: BatchPreparationRequest,
    ) -> None:
        document_ids, branch, intent = (
            request.document_ids,
            request.branch,
            request.intent,
        )
        selection, task, model_draft = (
            request.selection,
            request.task,
            request.model_draft,
        )
        candidate_sha256, release_sha256 = (
            request.candidate_sha256,
            request.release_sha256,
        )
        if any(
            len(prepared_documents(run)) != 1
            or prepared_documents(run)[0].document_id != document_id
            for run, document_id in zip(prepared, document_ids, strict=True)
        ):
            raise IntegrityViolation(
                "prepared source does not match requested document"
            )
        first = prepared[0]
        if any(
            prepared_documents(run)[0].project_id != scope.project_id
            or (
                run.inputs.instruction.intent
                if isinstance(run, PreparedModellingRun)
                else run.intent
            )
            != intent
            or (
                isinstance(run, PreparedModellingRun)
                and run.inputs.scope.branch != branch
            )
            or (
                run.inputs.execution.selection
                if isinstance(run, PreparedModellingRun)
                else run.selection
            )
            != selection
            or _shared_identity(run) != _shared_identity(first)
            for run in prepared
        ):
            raise IntegrityViolation(
                "batch inputs must share owner scope, intent, model and frozen configuration"
            )
        if task == "extraction":
            if (
                not isinstance(first, PreparedExtractionRun)
                or first.candidate.candidate_sha256 != candidate_sha256
                or (first.release.release_sha256 if first.release is not None else None)
                != release_sha256
                or (
                    release_sha256 is None
                    and first.candidate.model_draft != model_draft
                )
            ):
                raise IntegrityViolation(
                    "batch extraction candidate differs from requested saved draft"
                )
        elif task == "datamodel":
            if any(not isinstance(run, PreparedModellingRun) for run in prepared):
                raise IntegrityViolation(
                    "batch datamodel inputs must be prepared modelling runs"
                )
        elif any(not isinstance(run, PreparedRun) for run in prepared):
            raise IntegrityViolation(
                "batch annotation inputs must be prepared annotations"
            )

    async def _prepare_children(
        self,
        scope: ThreadScope,
        request: BatchPreparationRequest,
        prepare: PrepareBatch,
    ) -> list[PreparedWork]:
        document_ids = request.document_ids
        if not 1 <= len(document_ids) <= self.max_batch_documents:
            raise InvalidRequest(
                "select documents within the configured batch limit",
                code="thread.batch.documents_count",
            )
        if len(set(document_ids)) != len(document_ids):
            raise InvalidRequest(
                "select distinct source documents", code="thread.sources.id_duplicate"
            )
        prepared = [
            await prepare(
                document_id,
                request.branch,
                request.intent,
                request.selection,
                request.personal_prompt,
                scope,
            )
            for document_id in document_ids
        ]
        self._validate_prepared(prepared, scope, request)
        return prepared

    @staticmethod
    def _preview_hash(document_ids: list[str], prepared: list[PreparedWork]) -> str:
        return json_sha256(
            {
                "task": "datamodel",
                "items": [
                    {
                        "document_id": document_id,
                        "prepared_input_sha256": prepared_input_sha256(run),
                    }
                    for document_id, run in zip(document_ids, prepared, strict=True)
                ],
            }
        )

    async def preview(
        self,
        scope: ThreadScope,
        request: BatchPreparationRequest,
        prepare: PrepareBatch,
    ) -> MongoDocument:
        if request.task != "datamodel":
            raise InvalidRequest(
                "cohort preview requires a datamodel task",
                code="thread.batch.datamodel_required",
            )
        document_ids = request.document_ids
        prepared = await self._prepare_children(scope, request, prepare)
        return {
            "task": "datamodel",
            "prepared_input_sha256": self._preview_hash(document_ids, prepared),
            "items": [
                {
                    "document_id": document_id,
                    "preview": prepared_preview(
                        cast(PreparedModellingRun, run)
                    ).model_dump(mode="json", exclude_unset=True),
                }
                for document_id, run in zip(document_ids, prepared, strict=True)
            ],
        }

    async def _child_documents(
        self,
        scope: ThreadScope,
        request: BatchStartRequest,
        prepared: list[PreparedWork],
        at: datetime,
    ) -> list[tuple[MongoDocument, MongoDocument, MongoDocument]]:
        repository = self.service.repository
        batch_id, branch, intent = request.batch_id, request.branch, request.intent
        task, model_draft = request.task, request.model_draft
        children = []
        for position, run in enumerate(prepared):
            stored = await repository.store_prepared(run)
            thread_id = batch_thread_id(batch_id, position)
            child_request = ThreadCreate(
                **scope.model_dump(),
                thread_id=thread_id,
                task=task,
                branch=branch,
                documents=prepared_documents(run),
                initial_message=intent,
                lane="batch",
                model_draft=model_draft,
            )
            thread, first = repository.initial_documents(child_request, at)
            attempt = make_attempt(run, (first["item_id"],))
            body, changes = repository.attempt_state(
                attempt, queued_work(stored, self.service.policy, at), stored
            )
            thread.update(
                {
                    "revision": 2,
                    "next_sequence": 3,
                    "pending_item": None,
                    "batch_id": batch_id,
                    **changes,
                }
            )
            audit = repository.item_document(
                thread_id, attempt.attempt_id, 2, "attempt", body, at
            )
            check_document_budget(thread)
            check_document_budget(audit)
            children.append((thread, first, audit))
        return children

    async def start(
        self,
        scope: ThreadScope,
        request: BatchStartRequest,
        *,
        prepare: PrepareBatch,
        check_frozen_sources: CheckFrozenSources,
    ) -> MongoDocument:
        batch_id, branch, intent = request.batch_id, request.branch, request.intent
        document_ids, selection, personal_prompt = (
            request.document_ids,
            request.selection,
            request.personal_prompt,
        )
        task, model_draft = request.task, request.model_draft
        candidate_sha256, release_sha256 = (
            request.candidate_sha256,
            request.release_sha256,
        )
        context_choice, expected_prepared_sha256 = (
            request.context_choice,
            request.expected_prepared_sha256,
        )
        member_inputs, output_choice = request.member_inputs, request.output_choice
        identity = {
            "branch": branch,
            "task": task,
            "intent": intent,
            "document_ids": document_ids,
            "selection": selection.model_dump(mode="json")
            if selection is not None
            else None,
            "personal_prompt": personal_prompt.model_dump(mode="json")
            if personal_prompt
            else None,
            "model_draft": model_draft.model_dump(mode="json") if model_draft else None,
            "candidate_sha256": candidate_sha256,
            **(
                {"release_sha256": release_sha256} if release_sha256 is not None else {}
            ),
            **(
                {"output_choice": output_choice.model_dump(mode="json")}
                if output_choice is not None
                else {}
            ),
            **(
                {
                    "member_inputs": {
                        document_id: inputs.model_dump(mode="json")
                        for document_id, inputs in member_inputs.items()
                    }
                }
                if member_inputs
                else {}
            ),
            **(
                {
                    "context_choice": context_choice.model_dump(mode="json")
                    if context_choice
                    else None,
                    "expected_prepared_sha256": expected_prepared_sha256,
                }
                if task == "datamodel"
                else {}
            ),
        }
        existing = await self.batches.find_one({"_id": batch_id})
        if existing is not None:
            self._check_identity(existing, scope, identity)
            return await self.status(batch_id, scope)
        prepared = await self._prepare_children(scope, request, prepare)
        if task == "datamodel" and expected_prepared_sha256 != self._preview_hash(
            document_ids, prepared
        ):
            raise ThreadConflict("prepared cohort changed since preview")
        repository = self.service.repository
        at = datetime.now(UTC)
        children = await self._child_documents(scope, request, prepared, at)
        references = tuple(
            dict.fromkeys(
                document
                for run in prepared
                for document in prepared_evidence_documents(run)
            )
        )
        await check_frozen_sources(self.service.repository, scope, references)
        manifest = {
            "_id": batch_id,
            **scope.model_dump(),
            **identity,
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
                await session.with_transaction(
                    publish, write_concern=WriteConcern("majority")
                )
        except DuplicateKeyError as error:
            manifest = await self.batches.find_one({"_id": batch_id})
            if manifest is None:
                raise ThreadConflict("batch child ID already exists") from error
            self._check_identity(manifest, scope, identity)
        return await self.status(batch_id, scope)

    @staticmethod
    def _check_identity(
        manifest: MongoDocument, scope: ThreadScope, identity: MongoDocument
    ) -> None:
        expected = {**scope.model_dump(), **identity}
        # Old manifests omitted these extension keys; absence has one canonical
        # meaning, while removing a previously selected input changes identity.
        if (
            any(manifest.get(key) != value for key, value in expected.items())
            or manifest.get("member_inputs", {}) != identity.get("member_inputs", {})
            or manifest.get("release_sha256") != identity.get("release_sha256")
            or manifest.get("output_choice") != identity.get("output_choice")
        ):
            raise ThreadConflict(
                "batch ID reused with different scope or frozen request"
            )

    async def status(self, batch_id: str, scope: ThreadScope) -> MongoDocument:
        manifest = await self.summary(batch_id, scope)
        return (await self._states([manifest], scope))[0]

    async def _states(
        self, manifests: list[MongoDocument], scope: ThreadScope
    ) -> list[MongoDocument]:
        if not manifests:
            return []
        ids = [
            batch_thread_id(manifest["_id"], position)
            for manifest in manifests
            for position in range(len(manifest["document_ids"]))
        ]
        rows = await self.service.repository.threads.find(
            {
                "_id": {"$in": ids},
                **scope.model_dump(),
                "lane": "batch",
            },
            THREAD_STATUS_FIELDS,
        ).to_list(len(ids))
        by_id = {row["_id"]: row for row in rows}
        results = []
        for manifest in manifests:
            children = []
            for position in range(len(manifest["document_ids"])):
                row = by_id.get(batch_thread_id(manifest["_id"], position))
                children.append(
                    row if row and row["branch"] == manifest["branch"] else None
                )
            results.append(batch_state(manifest, children))
        return results

    def _discovery_stages(
        self, scope: ThreadScope, status: Status | None, corpus_id: str | None
    ) -> list[MongoDocument]:
        if status is None and corpus_id is None:
            return []
        child_filter = {
            **scope.model_dump(),
            "lane": "batch",
            **({"status": status} if status is not None else {}),
            **({"documents.corpus_id": corpus_id} if corpus_id is not None else {}),
        }
        return [
            {
                "$lookup": {
                    "from": "threads",
                    "localField": "_id",
                    "foreignField": "batch_id",
                    "let": {"branch": "$branch"},
                    "pipeline": [
                        {
                            "$match": {
                                **child_filter,
                                "$expr": {"$eq": ["$branch", "$$branch"]},
                            }
                        },
                        {"$limit": 1},
                        {"$project": {"_id": 1}},
                    ],
                    "as": "matching_child",
                }
            },
            {"$match": {"matching_child.0": {"$exists": True}}},
            {"$unset": "matching_child"},
        ]

    async def list_for(
        self,
        scope: ThreadScope,
        *,
        page: HistoryPage = HistoryPage(),
        filters: HistoryFilters = HistoryFilters(),
    ) -> list[MongoDocument]:
        after, limit = page.after, page.limit
        branch, task, document_id, status = (
            filters.branch,
            filters.task,
            filters.document_id,
            filters.status,
        )
        q, corpus_id = filters.q, filters.corpus_id
        created_after, created_before = filters.created_after, filters.created_before
        needle = history_search(q, limit)
        query = {
            **scope.model_dump(),
            **({"branch": branch} if branch else {}),
            **created_at_filter(created_after, created_before),
            **({"task": task} if task is not None else {}),
            **({"document_ids": document_id} if document_id is not None else {}),
        }
        if needle:
            query["$or"] = [
                {field: {"$regex": re.escape(needle), "$options": "i"}}
                for field in ("_id", "document_ids", "intent")
            ]
        stages = self._discovery_stages(scope, status, corpus_id)
        if after:
            cursor_rows = await self.batches.aggregate(
                [
                    {"$match": {**query, "_id": after}},
                    *stages,
                    {"$project": {"created_at": 1}},
                ],
                maxTimeMS=HISTORY_QUERY_TIMEOUT_MS,
            )
            cursor = await cursor_rows.to_list(1)
            if not cursor:
                raise ResourceNotFound("batch cursor not found in this listing scope")
            query = {
                "$and": [
                    query,
                    older_than("created_at", cursor[0]["created_at"], after),
                ]
            }
        rows = await self.batches.aggregate(
            [
                {"$match": query},
                {"$sort": {"created_at": -1, "_id": -1}},
                *stages,
                {"$limit": limit},
                {"$project": SUMMARY_FIELDS},
            ],
            maxTimeMS=HISTORY_QUERY_TIMEOUT_MS,
        )
        manifests = await rows.to_list(limit)
        return await self._states(manifests, scope)
