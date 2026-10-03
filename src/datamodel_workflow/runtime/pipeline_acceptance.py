"""Recoverable result-type acceptance using the existing accepted collections."""

from __future__ import annotations

import json

from typing import Any
from pydantic import TypeAdapter, ValidationError
from pydantic_settings import SettingsError
from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.extraction.release import AcceptedExtraction
from datamodel_workflow.extraction.acceptance import DatasetReview
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.pipeline_results import PipelineResults
from datamodel_workflow.runtime.result_grants import ResultGrants
from datamodel_workflow.runtime.pipeline_release import (
    ExtractionAcceptance,
    PipelineRelease,
)
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.inputs import CurrentCorpusAccess

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.pipeline.results import StoredResult
from datamodel_workflow.steps.registry import StepRegistry
from datamodel_workflow.runtime.snapshot_content_cache import AsyncSnapshotBlobs
from datamodel_workflow.steps.kinds.human import AcceptedRecord, SupersededAcceptance
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.steps.models import StepResult, StepServices
from datamodel_workflow.steps.kinds.context import SourcesContext
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.runtime.project_settings import require_project_permission


def build_result_resolver(
    store: PipelineStore, registry: StepRegistry, access: CurrentCorpusAccess
) -> tuple[PipelineResults, PipelineRelease]:
    async def check_sources(
        scope: ThreadScope, documents: tuple[DocumentRef, ...]
    ) -> None:
        await access.require_frozen_sources(scope.owner_id, documents)

    async def readonly_sources(
        scope: ThreadScope, documents: tuple[DocumentRef, ...]
    ) -> None:
        await access.require_readonly_sources(scope.owner_id, documents)

    def sharing_enabled() -> bool:
        try:
            return bool(
                access.settings
                and access.settings.current().workflow.result_sharing_enabled
            )
        except (SettingsError, ValidationError):
            return False

    async def load_release(reference: ArtifactRef, scope: ThreadScope) -> StoredResult:
        return await release.load_result(reference, scope)

    async def load_candidate(
        reference: ArtifactRef, scope: ThreadScope
    ) -> StoredResult:
        return await release.load_candidate(reference, scope)

    results = PipelineResults(
        store,
        registry,
        check_sources,
        external_loaders={"release": load_release, "candidate": load_candidate},
        grants=ResultGrants(store.database, is_enabled=sharing_enabled),
        readonly_sources=readonly_sources,
    )
    release = PipelineRelease(
        store.database, results, run_bounded, settings=access.settings
    )
    return results, release


class AcceptedExampleState(FrozenModel):
    eligible: bool
    shared: bool
    accepted_revision: int


class PipelineAcceptance:
    def __init__(
        self,
        database: Any,
        prepared: PreparedRun,
        *,
        branch: str,
        thread_id: str,
        access: CurrentCorpusAccess,
    ) -> None:
        self.database, self.prepared, self.branch, self.thread_id = (
            database,
            prepared,
            branch,
            thread_id,
        )
        self.access = access
        self.accepted = database["accepted_results"]
        self.operations = database["acceptance_operations"]
        self.blobs = AsyncSnapshotBlobs(database)
        self.results, self.release = build_result_resolver(
            PipelineStore(database), REGISTRY, access
        )

    async def example_state(self, *, eligible: bool) -> AcceptedExampleState:
        """Read the current run's model acceptance without inferring publication."""
        row = await self.accepted.find_one(
            {
                "project_id": self.prepared.scope.project_id,
                "owner_id": self.prepared.scope.owner_id,
                "thread_id": self.thread_id,
                "branch": self.branch,
                "run_id": self.prepared.run_id,
                "result_type": "model",
            }
        )
        if row is None:
            return AcceptedExampleState(
                eligible=eligible, shared=False, accepted_revision=0
            )
        receipt = AcceptedRecord.model_validate(row["receipt"])
        reference = ArtifactRef.model_validate(row["reference"])
        if (
            receipt.target != reference
            or receipt.actor_id != self.prepared.scope.owner_id
            or reference.kind != "model"
            or row["revision"] < 1
        ):
            raise IntegrityViolation("Accepted model state differs from its receipt")
        return AcceptedExampleState(
            eligible=eligible,
            shared=row.get("shared") is True,
            accepted_revision=row["revision"],
        )

    async def __call__(
        self, result: StepResult, actor_id: str, operation_id: str
    ) -> AcceptedRecord:
        if self.access.settings is not None:
            await require_project_permission(
                self.access.settings, self.database, actor_id, Permission.RESULT_ACCEPT
            )
        if actor_id != self.prepared.scope.owner_id or not result.report.valid:
            raise InvalidRequest(
                "Acceptance requires owner and passing checks",
                code="pipeline.accept_invalid",
            )
        guideline_revision = await self.guideline_revision(result)
        receipt = AcceptedRecord(
            target=result.reference, actor_id=actor_id, operation_id=operation_id
        )
        key = json_sha256(
            {
                "project_id": self.prepared.scope.project_id,
                "owner_id": actor_id,
                "operation_id": operation_id,
            }
        )
        prior = await self.replay_receipt(key, receipt)
        if prior is not None:
            return prior
        address = await self.blobs.put_blob(result.model_dump_json().encode())
        identity = {
            "project_id": self.prepared.scope.project_id,
            "owner_id": actor_id,
            "branch": self.branch,
            "result_type": result.reference.kind,
            "snapshot_sha256": self.prepared.snapshot.closure_sha256,
        }
        documents = tuple(document.document for document in self.prepared.documents)
        extras = {"extraction": self.prepare_extraction_review}
        prepare_policy = extras.get(result.reference.kind)
        extraction = (
            await prepare_policy(result, actor_id, operation_id)
            if prepare_policy
            else None
        )
        slot = self.accepted_slot(result, identity, documents)
        previous = await self.accepted.find_one({"_id": slot})
        supersedes = (
            extraction.supersedes
            if extraction is not None
            else self.replaced_annotation(result, previous)
        )
        receipt = receipt.model_copy(update={"supersedes": supersedes})
        revision = int(previous["revision"]) + 1 if previous is not None else 1
        row = {
            "_id": slot,
            **identity,
            "documents": [document.model_dump(mode="json") for document in documents],
            "payload_sha256": address,
            "reference": result.reference.model_dump(mode="json"),
            "receipt": receipt.model_dump(mode="json"),
            "shared": False,
            "run_id": self.prepared.run_id,
            "thread_id": self.thread_id,
            "revision": revision,
        }
        if guideline_revision is not None:
            row["guideline_revision_sha256"] = guideline_revision
        if extraction is not None:
            row["accepted_extraction"] = TypeAdapter(AcceptedExtraction).dump_python(
                extraction.accepted, mode="json"
            )
        async with (
            self.database.client.start_session() as session,
            await session.start_transaction(),
        ):
            if extraction is not None:
                dataset = await self.accepted.update_one(
                    {
                        "_id": extraction.dataset_key,
                        "revision": extraction.expected_revision,
                    },
                    {
                        "$set": {
                            key: value
                            for key, value in extraction.next_dataset.items()
                            if key != "_id"
                        }
                    },
                    upsert=extraction.expected_revision == 0,
                    session=session,
                )
                if extraction.expected_revision and not dataset.matched_count:
                    raise InvalidRequest(
                        "Accepted dataset changed",
                        code="pipeline.accept_dataset_conflict",
                    )
            changed = await self.accepted.replace_one(
                {
                    "_id": slot,
                    "revision": previous["revision"]
                    if previous
                    else {"$exists": False},
                },
                row,
                upsert=previous is None,
                session=session,
            )
            if previous is not None and not changed.matched_count:
                raise InvalidRequest(
                    "Accepted revision changed",
                    code="pipeline.accept_revision_conflict",
                )
            await self.operations.insert_one(
                {
                    **row,
                    "_id": key,
                    "accepted_id": slot,
                },
                session=session,
            )
        return receipt

    async def guideline_revision(self, result: StepResult) -> str | None:
        """Use only the producing step's consumed, frozen guideline context."""
        if result.reference.kind != "annotations" or result.reference.origin is None:
            return None
        original = await self.results.checking_frame(
            result.reference, self.prepared.scope, StepServices(run_bounded)
        )
        checked_sources = original.frozen("sources", SourcesContext).documents
        if tuple(source.document for source in checked_sources) != tuple(
            source.document for source in self.prepared.documents
        ):
            raise InvalidRequest(
                "Annotations can only be accepted for their original checked source revisions",
                code="pipeline.accept_annotation_sources",
            )
        value = original.context.get("guidelines")
        return (
            GuidelinesContext.model_validate_json(json.dumps(value)).revision_sha256
            if value is not None
            else None
        )

    async def replay_receipt(
        self, key: str, receipt: AcceptedRecord
    ) -> AcceptedRecord | None:
        recorded = await self.operations.find_one({"_id": key})
        if recorded is not None:
            prior = AcceptedRecord.model_validate_json(json.dumps(recorded["receipt"]))
            if (
                prior.target != receipt.target
                or prior.actor_id != receipt.actor_id
                or prior.operation_id != receipt.operation_id
                or recorded["branch"] != self.branch
                or recorded["run_id"] != self.prepared.run_id
                or recorded["documents"]
                != [
                    source.document.model_dump(mode="json")
                    for source in self.prepared.documents
                ]
                or recorded["snapshot_sha256"] != self.prepared.snapshot.closure_sha256
            ):
                raise InvalidRequest(
                    "Operation ID already accepted another result",
                    code="pipeline.accept_operation_conflict",
                )
            return prior
        return None

    @staticmethod
    def replaced_annotation(
        result: StepResult, previous: dict[str, Any] | None
    ) -> SupersededAcceptance | None:
        """The stable annotation slot, rather than equal hashes, defines replacement."""
        if result.reference.kind != "annotations" or previous is None:
            return None
        if not all(previous.get(key) for key in ("reference", "run_id", "receipt")):
            return None
        if not previous["receipt"].get("operation_id"):
            return None
        return SupersededAcceptance(
            target=ArtifactRef.model_validate(previous["reference"]),
            run_id=previous["run_id"],
            operation_id=previous["receipt"]["operation_id"],
        )

    def accepted_slot(
        self,
        result: StepResult,
        identity: dict[str, Any],
        documents: tuple[DocumentRef, ...],
    ) -> str:
        if result.reference.kind not in {"annotations", "model", "cqs", "extraction"}:
            raise InvalidRequest(
                "Result type has no acceptance policy", code="pipeline.accept_policy"
            )
        slot_identity = {**identity, "policy_identity": result.reference.sha256}
        if result.reference.kind == "annotations":
            if (
                len(documents) != 1
                or documents[0].project_id != self.prepared.scope.project_id
            ):
                raise InvalidRequest(
                    "Annotation acceptance requires one document in this project",
                    code="pipeline.accept_document_scope",
                )
            document = documents[0]
            slot_identity.pop("snapshot_sha256")
            slot_identity["policy_identity"] = {
                "corpus_id": document.corpus_id,
                "document_id": document.document_id,
            }
        return json_sha256(slot_identity)

    async def prepare_extraction_review(
        self, result: StepResult, actor_id: str, operation_id: str
    ) -> ExtractionAcceptance:
        from datamodel_workflow.threads.pipeline import HumanBody, HumanInputsBody

        thread = await PipelineStore(self.database).get(
            self.thread_id, self.prepared.scope
        )
        requests = []
        for item in thread.items:
            if (
                isinstance(item.body, HumanBody)
                and item.body.run_id == self.prepared.run_id
            ):
                requests.append(item.body.input)
            elif (
                isinstance(item.body, HumanInputsBody)
                and item.body.run_id == self.prepared.run_id
            ):
                requests.extend(item.body.inputs)
        payload = next(
            (
                request.payload
                for request in reversed(requests)
                if request.payload.get("operation_id") == operation_id
            ),
            {},
        )
        selected = {
            key: value
            for key, value in payload.items()
            if key in DatasetReview.model_fields
        }
        review = None
        if selected:
            try:
                review = DatasetReview.model_validate_json(json.dumps(selected))
            except ValidationError:
                raise InvalidRequest(
                    "Dataset review input is incomplete",
                    code="pipeline.dataset_review_invalid",
                ) from None
        return await self.release.prepare_acceptance(
            self.prepared,
            result,
            actor_id,
            operation_id,
            branch=self.branch,
            review=review,
        )
