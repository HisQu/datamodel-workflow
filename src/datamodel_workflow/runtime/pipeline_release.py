"""Frozen releases and checked extraction acceptance adapt existing capabilities."""

from __future__ import annotations

import json
import asyncio
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any

from pydantic import Field, TypeAdapter
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.core.execution import BoundedExecutor
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.datamodel_snapshots.models import PinnedSource, SourceRequest
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.export_journal import ExportRepository
from datamodel_workflow.export.service import DestinationResolver, ExportService
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.extraction.candidate import (
    ExtractionContract,
    prepare_candidate,
)
from datamodel_workflow.extraction.release import (
    AcceptedExtraction,
    dataset_slot_key,
    AcceptedExtractionRef,
    ExtractionRelease,
    PilotMemberEvidence,
    PublicationRelease,
    ScientificReview,
    release_identity,
    require_current_provenance_mapping,
    verify_release,
    verify_publication_sources,
)
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.pipeline.results import StoredResult
from datamodel_workflow.steps.kinds.human import (
    Decision,
    AcceptedRecord,
    SupersededAcceptance,
)
from datamodel_workflow.steps.kinds.extract import model_contract
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.rdf.graphs import RdfInput, canonical_rdf_input
from datamodel_workflow.validation.datasets import (
    DatasetCheck,
    DatasetChange,
    DatasetMember,
    DatasetSnapshot,
    check_dataset,
    dataset_manifest_sha256,
    member_fingerprint,
)
from datamodel_workflow.ontology_design.checks import contract_issues
from datamodel_workflow.validation.models import (
    CompetencyQuestion,
    ExpectedAnswer,
    applicable_cqs,
)
from datamodel_workflow.publishing.core import PublicationCandidate, check_candidate
from datamodel_workflow.validation.identity import digest

from .pipeline_results import PipelineResults
from .snapshots import get_snapshot_source
from datamodel_workflow.threads.pipeline import PreparedBody


@dataclass(frozen=True)
class ReleasePreparation:
    candidate: ExtractionContract
    publication: PublicationRelease
    policy_source: PinnedSource
    mapping_source: PinnedSource
    recipe_source: PinnedSource | None = None


@dataclass(frozen=True)
class ExtractionAcceptance:
    accepted: AcceptedExtraction
    dataset_key: str
    expected_revision: int
    next_dataset: dict[str, Any]
    checked: DatasetCheck
    supersedes: SupersededAcceptance | None = None


class DatasetReview(FrozenModel):
    expected_dataset_revision: int = Field(ge=0)
    dataset_review_revision: str = Field(min_length=1)
    corpus_expectations: dict[str, ExpectedAnswer]


class PipelineRelease:
    def __init__(
        self,
        database: Any,
        results: PipelineResults,
        bounded_executor: BoundedExecutor,
        settings: ApplicationSettings | None = None,
    ) -> None:
        self.database, self.results, self.bounded_executor = (
            database,
            results,
            bounded_executor,
        )
        self.settings = settings

    async def _configured_source(
        self, request: SourceRequest | None, label: str
    ) -> PinnedSource:
        if request is None or request.ref_type != "commit":
            raise InvalidRequest(
                f"Configure an exact Git commit for {label}",
                code="pipeline.release_source",
            )
        return await asyncio.to_thread(
            get_snapshot_source().read_pinned_file,
            request.repository,
            request.ref_name,
            request.path,
        )

    async def prepare_release(
        self, scope: ThreadScope, publication_operation_id: str, branch: str
    ) -> ReleasePreparation:
        if (
            self.settings is None
            or scope.project_id != self.settings.project.project_id
            or self.settings.workflow.extraction is None
        ):
            raise InvalidRequest(
                "Release preparation requires configured project policies",
                code="pipeline.release_config",
            )
        operation = await self.database["publication_operations"].find_one(
            {
                "_id": publication_operation_id,
                "owner": scope.owner_id,
                "project": scope.project_id,
                "branch": branch,
                "tag_created": True,
                "latest_updated": True,
            }
        )
        if operation is None or not operation.get("commit"):
            raise InvalidRequest(
                "Select a completed publication operation",
                code="pipeline.release_publication",
            )
        row = await self.database["publication_preparations"].find_one(
            {
                "_id": operation["acknowledgement"],
                "owner_id": scope.owner_id,
                "project_id": scope.project_id,
                "candidate_sha256": operation["candidate"],
                "thread_id": operation["thread"],
            }
        )
        if row is None:
            raise IntegrityViolation(
                "Publication has no exact acknowledged preparation"
            )
        content = await self.results.store.blobs.get_blob(row["payload_sha256"])
        if content is None:
            raise IntegrityViolation("Publication preparation bytes are missing")
        published_candidate = TypeAdapter(PublicationCandidate).validate_json(content)
        model_origin = ArtifactRef.model_validate_json(json.dumps(row["reference"]))
        await self.results.lookup(model_origin, scope)
        evidence = await asyncio.to_thread(
            check_candidate, published_candidate, bounded_executor=self.bounded_executor
        )
        reader = get_snapshot_source()
        selected = await asyncio.to_thread(
            reader.resolve_ref, operation["repository"], "tag", operation["tag"]
        )
        if selected.commit_sha != operation["commit"]:
            raise IntegrityViolation("Publication tag differs from its recorded commit")
        receipt = await asyncio.to_thread(
            reader.read_pinned_file,
            operation["repository"],
            operation["commit"],
            "publication/receipt.json",
        )
        facts = json.loads(receipt.content)
        if (
            facts.get("candidate_sha256") != operation["candidate"]
            or facts.get("file_hashes") != evidence.file_hashes
        ):
            raise IntegrityViolation(
                "Published receipt differs from acknowledged model bytes"
            )
        for path in published_candidate.validation.candidate_owned_paths:
            source = await asyncio.to_thread(
                reader.read_pinned_file,
                operation["repository"],
                operation["commit"],
                path,
            )
            if source.content != published_candidate.source_files[path]:
                raise IntegrityViolation(
                    "Published model source differs from the acknowledged tree"
                )
        publication = PublicationRelease(
            operation_id=publication_operation_id,
            repository=operation["repository"],
            tag=operation["tag"],
            commit_sha=operation["commit"],
            receipt=receipt,
        )
        config = self.settings.workflow.extraction
        contract = replace(
            published_candidate.validation,
            policy=config.policy,
            abox=RdfInput("@extraction/empty-abox.nt", b"", digest(b""), "nt"),
            current_sample_expectations={},
        )
        recipe_source = (
            await self._configured_source(config.prompt_source, "release recipe")
            if config.prompt_source is not None
            else None
        )
        candidate = prepare_candidate(
            contract, model_origin=model_origin, recipe_source=recipe_source
        )
        verify_publication_sources(candidate, publication)
        policy = await self._configured_source(
            config.acceptance_policy_source, "reviewed acceptance policy"
        )
        mapping = await self._configured_source(
            config.provenance_mapping_source, "reviewed provenance mapping"
        )
        return ReleasePreparation(
            candidate, publication, policy, mapping, recipe_source
        )

    async def load_result(
        self, reference: ArtifactRef, scope: ThreadScope
    ) -> StoredResult:
        row = await self.database["extraction_releases"].find_one(
            {
                "project_id": scope.project_id,
                "owner_id": scope.owner_id,
                "result_sha256": reference.sha256,
            }
        )
        if row is None:
            raise ResourceNotFound(
                "Frozen released result does not exist in this scope"
            )
        release = await self.load_release(scope, row["release_sha256"])
        codec = self.results.registry.codec(reference.kind)
        result = codec.encode(reference.producer_id, release, StageReport(valid=True))
        if result.reference != reference:
            raise IntegrityViolation("Released result differs from its selected hash")
        return StoredResult(
            result,
            scope,
            release.candidate.contract.closure_sha256,
            tuple(member.source for member in release.pilot_members),
        )

    async def register_pilot(
        self,
        scope: ThreadScope,
        thread_id: str,
        pilot_id: str,
        candidate_sha256: str,
        references: tuple[ArtifactRef, ...],
    ) -> dict[str, Any]:
        if not references:
            raise InvalidRequest(
                "Pilot needs recorded results", code="pipeline.pilot_empty"
            )
        for reference in references:
            await self.results.lookup(reference, scope)
        row = {
            "_id": json_sha256((scope.model_dump(), thread_id, pilot_id)),
            **scope.model_dump(),
            "thread_id": thread_id,
            "pilot_id": pilot_id,
            "candidate_sha256": candidate_sha256,
            "references": [
                reference.model_dump(mode="json") for reference in references
            ],
        }
        collection = self.database["extraction_pilots"]
        existing = await collection.find_one({"_id": row["_id"]})
        if existing is not None:
            if existing != row:
                raise InvalidRequest(
                    "Pilot identity already records another selection",
                    code="pipeline.pilot_conflict",
                )
            return row
        try:
            await collection.insert_one(row)
        except DuplicateKeyError:
            existing = await collection.find_one({"_id": row["_id"]})
            if existing != row:
                raise InvalidRequest(
                    "Pilot identity already records another selection",
                    code="pipeline.pilot_conflict",
                ) from None
        return row

    async def _pilot_member(
        self,
        scope: ThreadScope,
        reference: ArtifactRef,
        branch: str,
        preparation: ReleasePreparation,
    ) -> PilotMemberEvidence:
        recorded = await self.results.recorded(reference, scope)
        self.results.registry.codec(reference.kind).decode(recorded.stored.result)
        if (
            self.results.registry.codec(reference.kind).schema is not ExtractionProposal
            or len(recorded.stored.documents) != 1
            or recorded.stored.snapshot_sha256
            != preparation.candidate.contract.closure_sha256
            or not recorded.stored.result.report.valid
        ):
            raise InvalidRequest(
                "Pilot requires a checked extraction under the selected snapshot",
                code="pipeline.pilot_result",
            )
        assert reference.origin is not None
        frame = await self.results.checking_frame(
            reference, scope, StepServices(self.bounded_executor)
        )
        contract = (
            model_contract(frame)
            if "model" in frame.inputs
            else frame.frozen("ontology", OntologyContext).base
        )
        authority = preparation.candidate.contract
        if (
            contract.modules != authority.modules
            or contract.shapes != authority.shapes
            or contract.cqs != authority.cqs
        ):
            raise InvalidRequest(
                "Pilot model differs from the exact published candidate",
                code="pipeline.pilot_candidate",
            )
        thread = await self.results.store.get(reference.origin.thread_id, scope)
        if thread.branch != branch:
            raise InvalidRequest(
                "Pilot belongs to another branch", code="pipeline.pilot_branch"
            )
        pointer = next(
            item.body
            for item in thread.items
            if isinstance(item.body, PreparedBody)
            and item.body.run_id == recorded.prepared.run_id
        )
        checkpoints = await self.results.store.checkpoints(
            thread.model_copy(update={"prepared": pointer})
        )
        reviews = []
        for checkpoint in checkpoints:
            if (
                checkpoint.result is None
                or self.results.registry.codec(checkpoint.result.reference.kind).schema
                is not Decision
            ):
                continue
            decision = self.results.registry.codec(
                checkpoint.result.reference.kind
            ).decode(checkpoint.result)
            assert isinstance(decision, Decision)
            if (
                decision.target == reference
                and decision.decision == "accept"
                and decision.actor_id == scope.owner_id
                and checkpoint.actor_id == scope.owner_id
                and checkpoint.report.valid
            ):
                reviews.append(checkpoint)
        if not reviews:
            raise InvalidRequest(
                "Pilot result requires its recorded owning review",
                code="pipeline.pilot_review",
            )
        review = reviews[-1]
        return PilotMemberEvidence(
            source=recorded.stored.documents[0],
            thread_id=reference.origin.thread_id,
            attempt_id=reference.origin.attempt_id,
            draft_item_id=reference.origin.item_id,
            draft_revision=reference.origin.draft_revision or 1,
            review_item_id=f"{review.run_id}:{review.step_id}",
            run_input_sha256=recorded.prepared.input_sha256,
            output_sha256=reference.sha256,
        )

    async def approve_release(
        self,
        scope: ThreadScope,
        *,
        operation_id: str,
        branch: str,
        preparation: ReleasePreparation,
        pilot_thread_id: str,
        pilot_id: str,
        review: ScientificReview,
    ) -> ExtractionRelease:
        pilot = await self.database["extraction_pilots"].find_one(
            {
                "_id": json_sha256((scope.model_dump(), pilot_thread_id, pilot_id)),
                **scope.model_dump(),
            }
        )
        if (
            pilot is None
            or pilot["candidate_sha256"] != preparation.candidate.candidate_sha256
        ):
            raise InvalidRequest(
                "Release needs its exact registered pilot",
                code="pipeline.release_pilot",
            )
        publication = preparation.publication
        published = await self.database["publication_operations"].find_one(
            {
                "_id": publication.operation_id,
                "owner": scope.owner_id,
                "project": scope.project_id,
                "branch": branch,
                "repository": publication.repository,
                "tag": publication.tag,
                "commit": publication.commit_sha,
                "tag_created": True,
                "latest_updated": True,
            }
        )
        if published is None:
            raise InvalidRequest(
                "Release requires a completed publication operation",
                code="pipeline.release_publication",
            )
        request_sha256 = json_sha256(
            (
                scope.model_dump(),
                branch,
                TypeAdapter(ReleasePreparation).dump_python(preparation, mode="json"),
                pilot_thread_id,
                pilot_id,
                review.model_dump(mode="json"),
            )
        )
        existing = await self.database["extraction_releases"].find_one(
            {"_id": operation_id}
        )
        if existing is not None:
            if existing["request_sha256"] != request_sha256:
                raise InvalidRequest(
                    "Release operation already records another decision",
                    code="pipeline.release_conflict",
                )
            return await self.load_release(
                scope, existing["release_sha256"], branch=branch
            )
        members = tuple(
            [
                await self._pilot_member(
                    scope,
                    ArtifactRef.model_validate_json(json.dumps(value)),
                    branch,
                    preparation,
                )
                for value in pilot["references"]
            ]
        )
        release = ExtractionRelease(
            project_id=scope.project_id,
            owner_id=scope.owner_id,
            branch=branch,
            candidate=preparation.candidate,
            publication=publication,
            policy_source=preparation.policy_source,
            mapping_source=preparation.mapping_source,
            recipe_source=preparation.recipe_source,
            pilot_id=pilot_id,
            pilot_members=members,
            review=review,
            approved_at=datetime.now(UTC),
            release_sha256="0" * 64,
        )
        release = release.model_copy(
            update={"release_sha256": release_identity(release)}
        )
        verify_release(release)
        require_current_provenance_mapping(release)
        row = {
            "_id": operation_id,
            **scope.model_dump(),
            "branch": branch,
            "request_sha256": request_sha256,
            "release_sha256": release.release_sha256,
            "result_sha256": json_sha256(release.model_dump(mode="json")),
            "envelope": release.model_dump_json(),
            "pilot_thread_id": pilot_thread_id,
        }
        try:
            await self.database["extraction_releases"].insert_one(row)
        except DuplicateKeyError:
            existing = await self.database["extraction_releases"].find_one(
                {"_id": operation_id}
            )
            if existing is None or existing["request_sha256"] != request_sha256:
                raise InvalidRequest(
                    "Release operation already records another decision",
                    code="pipeline.release_conflict",
                ) from None
            return await self.load_release(
                scope, existing["release_sha256"], branch=branch
            )
        return release

    async def approved_operation(
        self,
        scope: ThreadScope,
        operation_id: str,
        *,
        publication_operation_id: str,
        branch: str,
        pilot_thread_id: str,
        pilot_id: str,
        candidate_sha256: str,
        policy_sha256: str,
        mapping_sha256: str,
        review: ScientificReview,
    ) -> ExtractionRelease | None:
        row = await self.database["extraction_releases"].find_one({"_id": operation_id})
        if row is None:
            return None
        release = await self.load_release(scope, row["release_sha256"], branch=branch)
        if (
            release.publication.operation_id != publication_operation_id
            or row["pilot_thread_id"] != pilot_thread_id
            or release.pilot_id != pilot_id
            or release.candidate.candidate_sha256 != candidate_sha256
            or digest(release.policy_source.content) != policy_sha256
            or digest(release.mapping_source.content) != mapping_sha256
            or release.review != review
        ):
            raise InvalidRequest(
                "Release operation already records another decision",
                code="pipeline.release_conflict",
            )
        return release

    async def load_release(
        self, scope: ThreadScope, release_sha256: str, *, branch: str | None = None
    ) -> ExtractionRelease:
        query: dict[str, Any] = {
            "release_sha256": release_sha256,
            "project_id": scope.project_id,
            "owner_id": scope.owner_id,
        }
        if branch is not None:
            query["branch"] = branch
        row = await self.database["extraction_releases"].find_one(query)
        if row is None:
            raise ResourceNotFound(
                "Released extraction authority does not exist in this scope"
            )
        release = ExtractionRelease.model_validate_json(row["envelope"])
        verify_release(release)
        if (
            release.release_sha256 != release_sha256
            or release.project_id != scope.project_id
            or release.owner_id != scope.owner_id
            or (branch is not None and release.branch != branch)
        ):
            raise IntegrityViolation(
                "Release index differs from its immutable envelope"
            )
        return release

    async def _authority(
        self, prepared: PreparedRun, result: StepResult, branch: str
    ) -> ExtractionRelease:
        frame = await self.results.checking_frame(
            result.reference, prepared.scope, StepServices(self.bounded_executor)
        )
        authorities = [
            self.results.registry.codec(value.reference.kind).decode(value)
            for value in frame.inputs.values()
            if self.results.registry.codec(value.reference.kind).schema
            is ExtractionRelease
        ]
        if len(authorities) != 1:
            raise InvalidRequest(
                "Extraction acceptance requires one frozen release",
                code="pipeline.accept_release",
            )
        selected = ExtractionRelease.model_validate(authorities[0])
        release = await self.load_release(
            prepared.scope, selected.release_sha256, branch=branch
        )
        if release != selected:
            raise IntegrityViolation(
                "Bound release differs from its immutable stored authority"
            )
        require_current_provenance_mapping(release)
        return release

    async def prepare_acceptance(
        self,
        prepared: PreparedRun,
        result: StepResult,
        actor_id: str,
        operation_id: str,
        *,
        branch: str,
        review: DatasetReview | None = None,
        corpus_expectations: dict[str, ExpectedAnswer] | None = None,
    ) -> ExtractionAcceptance:
        if (
            actor_id != prepared.scope.owner_id
            or not result.report.valid
            or len(prepared.documents) != 1
        ):
            raise InvalidRequest(
                "Extraction acceptance requires one checked owned source",
                code="pipeline.accept_invalid",
            )
        release = await self._authority(prepared, result, branch)
        proposal = ExtractionProposal.model_validate_json(json.dumps(result.payload))
        source = prepared.documents[0].document
        key = dataset_slot_key(
            prepared.scope, branch, release.release_sha256, source.corpus_id
        )
        head = await self.database["accepted_results"].find_one({"_id": key})
        expected = head["revision"] if head is not None else 0
        if review is not None and review.expected_dataset_revision != expected:
            raise InvalidRequest(
                "Accepted dataset changed since review",
                code="pipeline.accept_dataset_conflict",
            )
        snapshot = (
            TypeAdapter(DatasetSnapshot).validate_json(json.dumps(head["snapshot"]))
            if head is not None
            else DatasetSnapshot("0", dataset_manifest_sha256(()), ())
        )
        member_id = json_sha256((source.corpus_id, source.document_id))
        prior = next(
            (member for member in snapshot.members if member.member_id == member_id),
            None,
        )
        abox = RdfInput(
            "extraction.ttl", proposal.abox.encode(), utf8_sha256(proposal.abox)
        )
        member = DatasetMember(member_id, str(expected + 1), source, abox)
        change = DatasetChange(
            "replace" if prior else "add",
            member_id,
            member_fingerprint(prior) if prior else None,
            member,
        )
        contract = replace(
            release.candidate.contract,
            policy=replace(
                release.candidate.contract.policy, scope="corpus", require_reviewed=True
            ),
        )
        if review is not None or corpus_expectations is not None:
            contract = replace(
                contract,
                current_sample_expectations=dict(
                    review.corpus_expectations
                    if review is not None
                    else corpus_expectations or {}
                ),
            )
        checked = check_dataset(
            contract,
            snapshot,
            (change,),
            project_id=prepared.scope.project_id,
            corpus_id=source.corpus_id,
            bounded_executor=self.bounded_executor,
        )
        if contract_issues(checked.report):
            raise InvalidRequest(
                "Prospective extraction dataset did not pass all checks",
                code="pipeline.accept_dataset",
            )
        recorded = await self.results.recorded(result.reference, prepared.scope)
        graph = await asyncio.to_thread(
            build_provenance,
            recorded.prepared,
            recorded.checkpoints,
            self.results.registry,
            bounded_executor=self.bounded_executor,
        )
        provenance = canonical_rdf_input("provenance.nt", graph, format="nt")
        accepted = AcceptedExtraction(
            release,
            source,
            expected + 1,
            datetime.now(UTC),
            operation_id,
            abox,
            provenance,
            checked.composition.manifest_sha256,
            checked.check_sha256,
            str(expected + 1),
            replace(contract, abox=checked.composition.abox),
        )
        next_snapshot = DatasetSnapshot(
            str(expected + 1),
            checked.composition.manifest_sha256,
            checked.composition.members,
        )
        row = {
            "_id": key,
            "record_type": "dataset",
            "project_id": prepared.scope.project_id,
            "owner_id": actor_id,
            "branch": branch,
            "release_sha256": release.release_sha256,
            "revision": expected + 1,
            "snapshot": TypeAdapter(DatasetSnapshot).dump_python(
                next_snapshot, mode="json"
            ),
        }
        supersedes = await self.replaced_dataset_member(
            prepared, branch, release, prior
        )
        return ExtractionAcceptance(accepted, key, expected, row, checked, supersedes)

    async def replaced_dataset_member(
        self,
        prepared: PreparedRun,
        branch: str,
        release: ExtractionRelease,
        prior: DatasetMember | None,
    ) -> SupersededAcceptance | None:
        """Resolve the exact member revision through the immutable acceptance journal.

        Missing or ambiguous recorded authority remains unknown. The
        caller commits this receipt only if the corresponding dataset CAS wins.
        """
        if prior is None:
            return None
        rows = (
            await self.database["acceptance_operations"]
            .find(
                {
                    "project_id": prepared.scope.project_id,
                    "owner_id": prepared.scope.owner_id,
                    "branch": branch,
                    "accepted_extraction.release.release_sha256": release.release_sha256,
                    "accepted_extraction.source": prior.source.model_dump(mode="json"),
                    "accepted_extraction.dataset_revision": prior.revision,
                }
            )
            .to_list(length=2)
        )
        if len(rows) != 1:
            return None
        row = rows[0]
        accepted = TypeAdapter(AcceptedExtraction).validate_json(
            json.dumps(row["accepted_extraction"])
        )
        if accepted.abox != prior.rdf or not row.get("run_id"):
            return None
        receipt = AcceptedRecord.model_validate(row["receipt"])
        return SupersededAcceptance(
            target=receipt.target,
            run_id=row["run_id"],
            operation_id=receipt.operation_id,
        )

    async def preview_acceptance(
        self,
        scope: ThreadScope,
        reference: ArtifactRef,
        *,
        branch: str,
        expected_dataset_revision: int,
        corpus_expectations: dict[str, ExpectedAnswer] | None = None,
    ) -> ExtractionAcceptance:
        recorded = await self.results.recorded(reference, scope)
        prepared = await self.prepare_acceptance(
            recorded.prepared,
            recorded.stored.result,
            scope.owner_id,
            f"preview:{reference.sha256}",
            branch=branch,
            corpus_expectations=corpus_expectations,
        )
        if prepared.expected_revision != expected_dataset_revision:
            raise InvalidRequest(
                "Accepted dataset changed", code="pipeline.accept_dataset_conflict"
            )
        return prepared

    async def acceptance_state(
        self,
        scope: ThreadScope,
        release_sha256: str,
        source: DocumentRef,
        *,
        branch: str,
    ) -> dict[str, Any]:
        release = await self.load_release(scope, release_sha256, branch=branch)
        await self.results.check_sources(scope, (source,))
        key = dataset_slot_key(scope, branch, release_sha256, source.corpus_id)
        head = await self.database["accepted_results"].find_one({"_id": key})
        current = await self.database["accepted_results"].find_one(
            {
                "project_id": scope.project_id,
                "owner_id": scope.owner_id,
                "branch": branch,
                "accepted_extraction.release.release_sha256": release_sha256,
                "accepted_extraction.source": source.model_dump(mode="json"),
            }
        )
        contract = replace(
            release.candidate.contract,
            policy=replace(release.candidate.contract.policy, scope="corpus"),
        )
        return {
            "current_revision": current["revision"] if current else 0,
            "dataset_revision": head["revision"] if head else 0,
            "pending_operation": False,
            "cqs": TypeAdapter(tuple[CompetencyQuestion, ...]).dump_python(
                applicable_cqs(contract), mode="json"
            ),
        }

    async def load_accepted(
        self, scope: ThreadScope, reference: AcceptedExtractionRef
    ) -> AcceptedExtraction:
        row = await self.database["acceptance_operations"].find_one(
            {
                "project_id": scope.project_id,
                "owner_id": scope.owner_id,
                "branch": reference.branch,
                "accepted_extraction.release.release_sha256": reference.release_sha256,
                "accepted_extraction.source": reference.source.model_dump(mode="json"),
                "accepted_extraction.accepted_revision": reference.accepted_revision,
            }
        )
        if row is None:
            raise ResourceNotFound(
                "Accepted released extraction does not exist in this scope"
            )
        accepted = TypeAdapter(AcceptedExtraction).validate_json(
            json.dumps(row["accepted_extraction"])
        )
        release = await self.load_release(
            scope, reference.release_sha256, branch=reference.branch
        )
        if accepted.release != release:
            raise IntegrityViolation("Accepted record differs from its frozen release")
        await self.results.check_sources(scope, (accepted.source,))
        target = ArtifactRef.model_validate_json(json.dumps(row["reference"]))
        producer = await self.results.recorded(target, scope)
        recorded_receipt = AcceptedRecord.model_validate_json(
            json.dumps(row["receipt"])
        )
        thread = await self.results.store.get(row["thread_id"], scope)
        pointer = next(
            (
                item.body
                for item in thread.items
                if isinstance(item.body, PreparedBody)
                and item.body.run_id == row["run_id"]
            ),
            None,
        )
        if pointer is None:
            raise IntegrityViolation("Accepted operation preparation does not exist")
        checkpoints = await self.results.store.checkpoints(
            thread.model_copy(update={"prepared": pointer})
        )
        for checkpoint in checkpoints:
            if (
                checkpoint.result is None
                or self.results.registry.codec(checkpoint.result.reference.kind).schema
                is not AcceptedRecord
            ):
                continue
            receipt = self.results.registry.codec(
                checkpoint.result.reference.kind
            ).decode(checkpoint.result)
            assert isinstance(receipt, AcceptedRecord)
            if (
                receipt.target == target
                and receipt.operation_id == accepted.operation_id
                and receipt == recorded_receipt
                and checkpoint.report.valid
            ):
                facts = await self.results.recorded(checkpoint.result.reference, scope)
                graph = await asyncio.to_thread(
                    build_provenance,
                    facts.prepared,
                    facts.checkpoints,
                    self.results.registry,
                    bounded_executor=self.bounded_executor,
                )
                if producer.prepared.run_id != facts.prepared.run_id:
                    graph += await asyncio.to_thread(
                        build_provenance,
                        producer.prepared,
                        producer.checkpoints,
                        self.results.registry,
                        bounded_executor=self.bounded_executor,
                    )
                return replace(
                    accepted,
                    provenance=canonical_rdf_input("provenance.nt", graph, format="nt"),
                )
        raise InvalidRequest(
            "Acceptance checkpoint is not yet recorded",
            code="pipeline.export_acceptance_pending",
        )

    def exports(self, destination: DestinationResolver) -> ExportService:
        return ExportService(
            ExportRepository(self.database),
            load_accepted=self.load_accepted,
            destination=destination,
            bounded_executor=self.bounded_executor,
        )
