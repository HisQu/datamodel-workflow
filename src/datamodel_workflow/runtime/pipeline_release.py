"""Frozen releases and checked extraction acceptance adapt existing capabilities."""

from __future__ import annotations

import json
import asyncio
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any

from pydantic import TypeAdapter
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.core.execution import BoundedExecutor
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.datamodel.snapshots.models import PinnedSource, SourceRequest
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.export_journal import ExportRepository
from datamodel_workflow.export.service import DestinationResolver, ExportService
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.extraction.acceptance import (
    DatasetReview,
    ExtractionDatasetInput,
    check_extraction_dataset,
    require_dataset_review_revision,
)
from datamodel_workflow.extraction.candidate import (
    ExtractionContract,
    ExtractionExecutionPolicy,
    prepare_candidate,
)
from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.corpus.mapping import MappingRecipe
from datamodel_workflow.datamodel.design.checking import EvidenceRequirements
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.pipeline.context import prepare
from datamodel_workflow.pipeline.context_data import guidelines_context
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest
from datamodel_workflow.extraction.release import (
    AcceptedExtraction,
    dataset_slot_key,
    AcceptedExtractionRef,
    ExtractionRelease,
    PublishedCandidate,
    verify_published_candidate,
    PilotMemberEvidence,
    PublicationRelease,
    ScientificReview,
    release_identity,
    require_current_provenance_mapping,
    verify_release,
    verify_publication_sources,
)
from datamodel_workflow.pipeline.models import PreparedRun, AutomationPolicy
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.runtime.project_settings import require_project_permission
from datamodel_workflow.steps.models import StepResult, StepFrame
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
from datamodel_workflow.datamodel.validation.datasets import (
    DatasetCheck,
    DatasetMember,
    DatasetSnapshot,
    dataset_manifest_sha256,
)
from datamodel_workflow.datamodel.validation.models import (
    ValidationInput,
    CompetencyQuestion,
    ExpectedAnswer,
    applicable_cqs,
)
from datamodel_workflow.datamodel.publish.core import (
    PublicationCandidate,
    check_candidate,
)
from datamodel_workflow.datamodel.validation.identity import digest, tool_versions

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
        recipe_source = await self._configured_source(
            config.prompt_source or self.settings.workflow.prompt_source,
            "release recipe",
        )
        execution_policy = await self._execution_policy(contract)
        candidate = prepare_candidate(
            contract,
            model_origin=model_origin,
            recipe_source=recipe_source,
            execution_policy=execution_policy,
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

    async def _execution_policy(
        self, contract: ValidationInput
    ) -> ExtractionExecutionPolicy:
        assert (
            self.settings is not None and self.settings.workflow.extraction is not None
        )
        if contract.manifest_json is None:
            raise IntegrityViolation("Release needs its pinned guideline manifest")
        manifest = SnapshotManifest.model_validate_json(contract.manifest_json)
        reader = get_snapshot_source()
        guideline_texts = []
        for module in manifest.modules:
            for artifact in module.artifacts:
                if artifact.role != "guidelines":
                    continue
                source = artifact.source
                pinned = await asyncio.to_thread(
                    reader.read_pinned_file,
                    source.repository,
                    source.commit_sha,
                    source.path,
                )
                if digest(pinned.content) != source.sha256:
                    raise IntegrityViolation(
                        "Release guideline differs from its snapshot"
                    )
                guideline_texts.append(pinned.content.decode("utf-8"))
        modelling = self.settings.workflow.modelling
        config = self.settings.workflow.extraction
        mapping_source = (
            await self._configured_source(
                config.mapping_recipe_source, "mapping recipe"
            )
            if config.mapping_recipe_source is not None
            else None
        )
        return ExtractionExecutionPolicy(
            evidence=EvidenceRequirements(
                interpretation_allowed=modelling.interpretation_allowed
                if modelling
                else False
            ),
            guidelines=guidelines_context(
                manifest,
                "\n\n".join(guideline_texts),
                tuple(module.content.decode("utf-8") for module in contract.modules),
            ),
            limits=self.settings.workflow.extraction.run_limits,
            knowledge_config=self.settings.workflow.knowledge,
            corpus_search_policy=modelling.corpus_search if modelling else None,
            tool_context_budget=self.settings.workflow.context_token_budget,
            mapping_recipe=MappingRecipe.model_validate_json(mapping_source.content)
            if mapping_source
            else None,
            mapping_recipe_source=mapping_source,
        )

    def result_reference(self, release: ExtractionRelease) -> ArtifactRef:
        """Encode the verified release as the exact reusable pipeline input."""
        return (
            self.results.registry.codec("release")
            .encode("released_model", release, StageReport(valid=True))
            .reference
        )

    async def freeze_candidate(
        self, scope: ThreadScope, branch: str, preparation: ReleasePreparation
    ) -> ArtifactRef:
        """Publish one reusable immutable preparation through the existing authority port."""
        candidate = PublishedCandidate(
            **scope.model_dump(),
            branch=branch,
            candidate=preparation.candidate,
            publication=preparation.publication,
            policy_source=preparation.policy_source,
            mapping_source=preparation.mapping_source,
            recipe_source=preparation.recipe_source,
        )
        result = self.results.registry.codec("candidate").encode(
            "published_candidate", candidate, StageReport(valid=True)
        )
        row = {
            "_id": result.reference.sha256,
            **scope.model_dump(),
            "branch": branch,
            "envelope": candidate.model_dump_json(),
        }
        collection = self.database["extraction_candidates"]
        try:
            await collection.insert_one(row)
        except DuplicateKeyError:
            if await collection.find_one({"_id": row["_id"]}) != row:
                raise IntegrityViolation(
                    "Published candidate identity has different bytes"
                ) from None
        return result.reference

    async def load_candidate(
        self, reference: ArtifactRef, scope: ThreadScope
    ) -> StoredResult:
        row = await self.database["extraction_candidates"].find_one(
            {"_id": reference.sha256, **scope.model_dump()}
        )
        if row is None:
            raise ResourceNotFound("Published candidate does not exist in this scope")
        candidate = PublishedCandidate.model_validate_json(row["envelope"])
        verify_published_candidate(candidate)
        if (
            candidate.project_id != scope.project_id
            or candidate.owner_id != scope.owner_id
            or candidate.branch != row["branch"]
        ):
            raise IntegrityViolation(
                "Published candidate differs from its stored scope"
            )
        result = self.results.registry.codec("candidate").encode(
            "published_candidate", candidate, StageReport(valid=True)
        )
        if result.reference != reference:
            raise IntegrityViolation(
                "Published candidate differs from its selected hash"
            )
        assert candidate.candidate.model_origin is not None
        origin = await self.results.lookup(candidate.candidate.model_origin, scope)
        return StoredResult(
            result, scope, candidate.candidate.contract.closure_sha256, origin.documents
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
        if self.settings is not None:
            await require_project_permission(
                self.settings, self.database, scope.owner_id, Permission.WORKFLOW_RUN
            )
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
        producer_recorded = await self.results.checking_recorded(reference, scope)
        await self._check_pilot_execution(
            producer_recorded.prepared,
            frame,
            producer_recorded.stored.result.reference,
            preparation,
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

    async def _check_pilot_execution(
        self,
        recorded: PreparedRun,
        frame: StepFrame,
        reference: ArtifactRef,
        preparation: ReleasePreparation,
    ) -> None:
        candidate = preparation.candidate
        if candidate.model_origin is None:
            raise InvalidRequest(
                "Pilot approval requires frozen execution policy and recipe",
                code="pipeline.pilot_execution_required",
            )
        if (
            "model" in frame.inputs
            and frame.inputs["model"].reference.kind != "candidate"
            and frame.inputs["model"].reference != candidate.model_origin
        ):
            raise InvalidRequest(
                "Pilot did not consume the exact acknowledged model result",
                code="pipeline.pilot_execution_changed",
            )
        if (
            "model" in frame.inputs
            and frame.inputs["model"].reference.kind == "candidate"
        ):
            selected = frame.value("model", PublishedCandidate)
            verify_published_candidate(selected)
            if (
                selected.candidate != candidate
                or selected.publication != preparation.publication
                or selected.policy_source != preparation.policy_source
                or selected.mapping_source != preparation.mapping_source
                or selected.recipe_source != preparation.recipe_source
            ):
                raise InvalidRequest(
                    "Pilot consumed another published candidate",
                    code="pipeline.pilot_candidate",
                )
        await self._check_execution(recorded, frame, reference.producer_id, candidate)

    async def check_candidate_preparation(
        self, prepared: PreparedRun, authority: PublishedCandidate
    ) -> None:
        """Reject changed production before dispatch while allowing owning human tails."""
        producers = tuple(
            step
            for step in prepared.steps
            if self.results.registry.get(step.kind).output.schema is ExtractionProposal
        )
        if len(producers) != 1:
            raise InvalidRequest(
                "Candidate needs one extraction producer",
                code="pipeline.release_recipe",
            )
        producer = producers[0]
        if any(
            binding not in prepared.bound_inputs for binding in producer.inputs.values()
        ):
            raise InvalidRequest(
                "Candidate producer needs frozen external bindings",
                code="pipeline.candidate_binding",
            )
        frame = StepFrame(
            {
                port: prepared.bound_inputs[binding]
                for port, binding in producer.inputs.items()
            },
            producer.context,
            StepServices(self.bounded_executor),
        )
        await self._check_execution(prepared, frame, producer.id, authority.candidate)

    async def _check_execution(
        self,
        recorded: PreparedRun,
        frame: StepFrame,
        producer_id: str,
        candidate: ExtractionContract,
    ) -> None:
        execution = candidate.execution_policy
        source = candidate.recipe_source
        if execution is None or source is None:
            raise InvalidRequest(
                "Extraction requires its frozen execution policy and recipe",
                code="pipeline.pilot_execution_required",
            )
        context = frame.frozen("ontology", OntologyContext)
        if ("mapping" in frame.context) != (execution.mapping_recipe is not None):
            raise InvalidRequest(
                "Pilot mapping context differs from the frozen execution policy",
                code="pipeline.pilot_execution_changed",
            )
        if (
            "mapping" in frame.context
            and frame.frozen("mapping", MappingRecipe) != execution.mapping_recipe
        ):
            raise InvalidRequest(
                "Pilot mapping changed; rerun and review it",
                code="pipeline.pilot_execution_changed",
            )
        observed = ExtractionExecutionPolicy(
            evidence=frame.frozen("policy", EvidenceRequirements),
            guidelines=(
                frame.frozen("guidelines", GuidelinesContext)
                if "guidelines" in frame.context
                else execution.guidelines
            ),
            limits=recorded.limits,
            knowledge_config=context.knowledge_config,
            corpus_search_policy=context.corpus_search_policy,
            knowledge_mode=context.knowledge_mode,
            tool_context_budget=context.tool_context_budget,
            temperature=recorded.temperature,
            mapping_recipe=(
                frame.frozen("mapping", MappingRecipe)
                if "mapping" in frame.context
                else None
            ),
            mapping_recipe_source=execution.mapping_recipe_source,
        )
        contract = model_contract(frame) if "model" in frame.inputs else context.base
        normalized = replace(
            contract,
            abox=candidate.contract.abox,
            current_sample_expectations=candidate.contract.current_sample_expectations,
        )
        if (
            observed != execution
            or candidate.tool_versions != tool_versions()
            or prepare_candidate(normalized).contract_sha256
            != candidate.contract_sha256
        ):
            raise InvalidRequest(
                "Pilot execution or validation policy changed; rerun and review it",
                code="pipeline.pilot_execution_changed",
            )
        recipe = load_recipe(
            source.content.decode("utf-8"),
            PromptSource(
                repository=source.repository,
                commit_sha=source.commit_sha,
                path=source.path,
                scope="default",
            ),
        )
        expected_steps = tuple(
            step
            for step in recipe.steps
            if self.results.registry.get(step.kind).output.schema is ExtractionProposal
        )
        if len(expected_steps) != 1:
            raise InvalidRequest(
                "Release needs one extraction producer", code="pipeline.release_recipe"
            )
        actual = next(step for step in recorded.steps if step.id == producer_id)
        # Reuse preparation's context and template freezing; human tails do not
        # participate in the extraction configuration. The terminal consumer is
        # retained from the release recipe so ordinary recipe resolution applies.
        producer = expected_steps[0]
        if producer.tools != actual.tools:
            raise InvalidRequest(
                "Pilot extraction tools changed; rerun and review it",
                code="pipeline.pilot_recipe_changed",
            )
        consumers = tuple(step for step in recipe.steps if step.id != producer.id)
        expected_recipe = recipe.model_copy(update={"steps": (producer, *consumers)})
        inputs = {
            binding: frame.inputs[port]
            for port, binding in producer.inputs.items()
            if binding.startswith("external.")
        }
        providers = {}
        for key, value in frame.context.items():

            async def context_provider(request: Any, frozen: Any = value) -> Any:
                return frozen

            providers[key] = context_provider
        expected = await prepare(
            expected_recipe,
            recorded.documents,
            inputs,
            AutomationPolicy(),
            recorded.scope,
            recorded.snapshot,
            recorded.selection,
            recorded.limits,
            providers,
            registry=self.results.registry,
            temperature=recorded.temperature,
        )
        frozen = next(step for step in expected.steps if step.id == producer.id)
        fields = (
            "kind",
            "messages",
            "feedback",
            "finish",
            "tools",
            "example_slots",
            "ontology_parts",
        )
        if recipe.materials != recorded.recipe.materials or any(
            getattr(frozen, key) != getattr(actual, key) for key in fields
        ):
            raise InvalidRequest(
                "Pilot extraction recipe changed; rerun and review it",
                code="pipeline.pilot_recipe_changed",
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
        if self.settings is not None:
            await require_project_permission(
                self.settings, self.database, scope.owner_id, Permission.RESULT_ACCEPT
            )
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
            "result_sha256": self.result_reference(release).sha256,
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
        producer = await self.results.checking_recorded(
            result.reference, prepared.scope
        )
        await self._check_execution(
            producer.prepared,
            frame,
            producer.stored.result.reference.producer_id,
            release.candidate,
        )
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
        require_dataset_review_revision(review, expected)
        snapshot = (
            TypeAdapter(DatasetSnapshot).validate_json(json.dumps(head["snapshot"]))
            if head is not None
            else DatasetSnapshot("0", dataset_manifest_sha256(()), ())
        )
        dataset = check_extraction_dataset(
            ExtractionDatasetInput(
                contract=release.candidate.contract,
                project_id=prepared.scope.project_id,
                source=source,
                proposal=proposal,
                snapshot=snapshot,
                expected_revision=expected,
                review=review,
                corpus_expectations=corpus_expectations,
            ),
            bounded_executor=self.bounded_executor,
        )
        checked = dataset.check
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
            dataset.member.rdf,
            provenance,
            checked.composition.manifest_sha256,
            checked.check_sha256,
            str(expected + 1),
            replace(dataset.contract, abox=checked.composition.abox),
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
                dataset.snapshot, mode="json"
            ),
        }
        supersedes = await self.replaced_dataset_member(
            prepared, branch, release, dataset.previous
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
