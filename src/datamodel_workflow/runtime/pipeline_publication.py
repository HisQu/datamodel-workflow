"""Publication storage, access and Git composition over pure candidate assembly."""

from __future__ import annotations

import asyncio

from pydantic import TypeAdapter

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.pipeline.publication_candidate import (
    PublicationReviews,
    build_candidate,
)
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.datamodel.publish.core import (
    PublicationCandidate,
    PublicationEvidence,
    GitPublisher,
    PublicationOperations,
    check_candidate,
    publish,
)
from .bounded_execution import run_bounded
from .pipeline_storage import PipelineStore
from .project_settings import require_project_permission
from .settings.application import ApplicationSettings


class PipelinePublication:
    def __init__(
        self,
        store: PipelineStore,
        git: GitPublisher,
        operations: PublicationOperations,
        *,
        settings: ApplicationSettings | None = None,
    ) -> None:
        self.store, self.git, self.operations = store, git, operations
        self.settings = settings

    async def prepare(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        expected_revision: int,
        draft_item_id: str,
        draft_revision: int,
        repository: str,
        expected_head: str,
        reviews: PublicationReviews,
    ) -> tuple[PublicationCandidate, PublicationEvidence]:
        if self.settings is not None:
            await require_project_permission(
                self.settings,
                self.store.database,
                scope.owner_id,
                Permission.RESULT_REVIEW,
            )
        thread = await self.store.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise InvalidRequest(
                "Thread changed before publication preparation",
                code="thread.revision_conflict",
            )
        prepared = await self.store.prepared_for(thread)
        checkpoints = await self.store.checkpoints(thread)
        results = {
            checkpoint.step_id: checkpoint.result
            for checkpoint in checkpoints
            if checkpoint.result is not None
        }
        target = next(
            (
                result
                for result in results.values()
                if result.reference.origin
                and result.reference.origin.item_id == draft_item_id
            ),
            None,
        )
        if target is None or target.reference.kind != "model":
            raise InvalidRequest(
                "Select a model result checkpoint",
                code="publication.draft.plan_model_required",
            )
        if (
            target.reference.origin is None
            or target.reference.origin.draft_revision != draft_revision
        ):
            raise InvalidRequest(
                "Publication result revision changed",
                code="publication.draft.revision_conflict",
            )
        accepted = await self.store.database["accepted_results"].find_one(
            {
                "project_id": scope.project_id,
                "owner_id": scope.owner_id,
                "reference": target.reference.model_dump(mode="json"),
                "snapshot_sha256": prepared.snapshot.closure_sha256,
            }
        )
        if accepted is None:
            raise InvalidRequest(
                "Publication requires this exact accepted result",
                code="publication.draft.accepted_required",
            )
        step = next(
            item for item in prepared.steps if item.id == target.reference.producer_id
        )
        plan = results.get(
            step.inputs["plan"], prepared.bound_inputs.get(step.inputs["plan"])
        )
        if plan is None:
            raise IntegrityViolation("Publication model plan is absent")
        candidate = await asyncio.to_thread(
            build_candidate,
            prepared,
            target,
            plan,
            repository=repository,
            branch=thread.branch,
            expected_head=expected_head,
            thread_id=thread_id,
            revision=draft_revision,
            reviews=reviews,
        )
        evidence = await asyncio.to_thread(
            check_candidate, candidate, bounded_executor=run_bounded
        )
        address = await self.store.blobs.put_blob(
            TypeAdapter(PublicationCandidate).dump_json(candidate)
        )
        await self.store.database["publication_preparations"].replace_one(
            {"_id": evidence.acknowledgement_sha256},
            {
                "_id": evidence.acknowledgement_sha256,
                "owner_id": scope.owner_id,
                "project_id": scope.project_id,
                "thread_id": thread_id,
                "candidate_sha256": evidence.candidate_sha256,
                "payload_sha256": address,
                "reference": target.reference.model_dump(mode="json"),
                "snapshot_sha256": prepared.snapshot.closure_sha256,
                "expected_head": expected_head,
            },
            upsert=True,
        )
        return candidate, evidence

    async def publish(
        self,
        thread_id: str,
        scope: ThreadScope,
        acknowledgement: str,
        *,
        operation_id: str,
        tag: str,
        version: str,
    ) -> str:
        if self.settings is not None:
            await require_project_permission(
                self.settings,
                self.store.database,
                scope.owner_id,
                Permission.ONTOLOGY_PUBLISH,
            )
        row = await self.store.database["publication_preparations"].find_one(
            {
                "_id": acknowledgement,
                "owner_id": scope.owner_id,
                "project_id": scope.project_id,
                "thread_id": thread_id,
            }
        )
        if row is None:
            raise InvalidRequest(
                "Publication preparation is unavailable",
                code="publication.acknowledgement.stale",
            )
        content = await self.store.blobs.get_blob(row["payload_sha256"])
        if content is None:
            raise IntegrityViolation("Publication preparation bytes are missing")
        candidate = TypeAdapter(PublicationCandidate).validate_json(content)
        accepted = await self.store.database["accepted_results"].find_one(
            {
                "owner_id": scope.owner_id,
                "project_id": scope.project_id,
                "reference": row["reference"],
                "snapshot_sha256": row["snapshot_sha256"],
            }
        )
        if accepted is None:
            raise InvalidRequest(
                "Publication requires the recorded accepted result",
                code="publication.draft.accepted_required",
            )
        return await publish(
            candidate,
            acknowledgement,
            operation_id=operation_id,
            tag=tag,
            version=version,
            git=self.git,
            operations=self.operations,
            bounded_executor=run_bounded,
        )
