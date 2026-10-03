"""Authorize exact model reads before enriching from private frozen checker inputs."""

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import asdict
import json

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    StateConflict,
)
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.datamodel.design.proposals import ModelProposal, PlanProposal
from datamodel_workflow.datamodel.design.review import (
    model_review_identity,
    preview_model_merge,
    review_candidate,
)
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.pipeline.document_results import require_acceptance
from datamodel_workflow.pipeline.result_grants import ResultGrantUnavailable
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.documents import acceptance_authority
from datamodel_workflow.runtime.pipeline_results import PipelineResults, RecordedResult
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.steps.models import StepResult


def _model(result: StepResult) -> ModelProposal:
    if result.reference.kind != "model":
        raise InvalidRequest(
            "Review needs an exact model result", code="result.model_review_type"
        )
    return ModelProposal.model_validate_json(json.dumps(result.payload))


def _ontology(recorded: RecordedResult) -> OntologyContext | None:
    step = recorded.prepared.steps[recorded.checkpoints[-1].ordinal]
    raw = step.context.get("ontology")
    if not isinstance(raw, dict):
        return None
    context = OntologyContext.model_validate_json(json.dumps(raw))
    if context.base.closure_sha256 != recorded.prepared.snapshot.closure_sha256:
        raise IntegrityViolation(
            "Model checking context differs from its frozen snapshot"
        )
    return context


def _review_identity(
    reference: ArtifactRef, recorded: RecordedResult, context: OntologyContext
) -> str:
    return model_review_identity(
        reference,
        recorded.prepared.snapshot,
        base=context.base,
        edit=context.edit,
        shape_modules=context.shape_modules,
    )


class ModelReviews:
    def __init__(
        self,
        results: PipelineResults,
        authorize: Callable[[str, Permission], Awaitable[None]] | None = None,
    ) -> None:
        self.results = results
        self.authorize = authorize

    async def _read(self, reference: ArtifactRef, owner: ThreadScope) -> StepResult:
        return (
            await self.results.lookup(
                reference, owner, check_sources=self.results.readonly_sources
            )
        ).result

    async def _comparison(
        self, reference: ArtifactRef | None, owner: ThreadScope
    ) -> dict[str, object] | None:
        if reference is None:
            return None
        result = await self._read(reference, owner)
        proposal = _model(result)
        row = await self.results.store.database["acceptance_operations"].find_one(
            {
                "project_id": owner.project_id,
                "owner_id": owner.owner_id,
                "result_type": "model",
                "reference": reference.model_dump(mode="json"),
            }
        )
        receipt = None
        if row is not None:
            authority = acceptance_authority(row)
            require_acceptance(authority, authority, result)
            expected = json_sha256(
                {
                    "project_id": owner.project_id,
                    "owner_id": owner.owner_id,
                    "operation_id": authority.receipt.operation_id,
                }
            )
            raw = await self.results.store.blobs.get_blob(authority.payload_sha256)
            if (
                row["_id"] != expected
                or raw is None
                or StepResult.model_validate_json(raw) != result
            ):
                raise IntegrityViolation(
                    "Model comparison acceptance differs from its immutable operation"
                )
            await self.results.readonly_sources(owner, authority.documents)
            receipt = authority.receipt
        return {
            "reference": reference,
            "proposal": proposal,
            "authority": "accepted_result"
            if receipt is not None
            else "draft_comparison",
            "acceptance": receipt,
        }

    async def _plan(
        self, recorded: RecordedResult, owner: ThreadScope
    ) -> dict[str, object] | None:
        plan = self.results.checking_inputs(recorded).get("plan")
        if plan is None:
            return None
        try:
            authorized = await self._read(plan.reference, owner)
        except (ResourceNotFound, ResultGrantUnavailable, CorpusReadAccessDenied):
            return None
        return {
            "reference": authorized.reference,
            "proposal": PlanProposal.model_validate_json(
                json.dumps(authorized.payload)
            ),
        }

    async def read(
        self,
        reference: ArtifactRef,
        owner: ThreadScope,
        comparison: ArtifactRef | None = None,
    ) -> dict[str, object]:
        selected = await self.results.lookup(
            reference, owner, check_sources=self.results.readonly_sources
        )
        proposal = _model(selected.result)
        common: dict[str, object] = {
            "reference": reference,
            "proposal": proposal,
            "report": selected.result.report,
            "check_evidence": selected.result.check_evidence,
            "comparison": await self._comparison(comparison, owner),
        }
        await self._read(reference, owner)
        if selected.scope != owner:
            return {**common, "status": "unavailable", "reason": "private_context"}
        recorded = await self.results.checking_recorded(
            reference, owner, check_sources=self.results.readonly_sources
        )
        if recorded.prepared.scope != owner:
            return {**common, "status": "unavailable", "reason": "private_context"}
        context = _ontology(recorded)
        if context is None:
            return {**common, "status": "unavailable", "reason": "missing_context"}
        plan = await self._plan(recorded, owner)
        try:
            candidate = await asyncio.to_thread(
                run_bounded,
                review_candidate,
                (proposal,),
                seconds=context.base.policy.max_seconds,
                label="model review candidate",
                kwargs={
                    "base": context.base,
                    "edit": context.edit,
                    "shape_modules": context.shape_modules,
                },
            )
        except (InvalidRequest, ValueError, TimeoutError):
            return {**common, "status": "unavailable", "reason": "invalid_candidate"}
        # Enrichment never freezes authorization or opens the producing history.
        await self._read(reference, owner)
        plan = await self._plan(recorded, owner)
        if comparison is not None:
            await self._read(comparison, owner)
        return {
            **common,
            "status": "ready",
            "snapshot": recorded.prepared.snapshot,
            "target_module_id": context.target_module_id,
            "target_module_path": context.edit.target_module_path,
            "target_documents": (
                {
                    "id": context.edit.target_module_path,
                    "label": context.target_module_id,
                    "filename": context.edit.target_module_path,
                },
            ),
            "review_sha256": _review_identity(reference, recorded, context),
            "owned_namespaces": context.edit.owned_namespaces,
            "plan": plan,
            "plan_availability": "available" if plan is not None else "unavailable",
            "base_cqs": context.base.cqs,
            "files": [asdict(file) for file in candidate.files],
            "graph": asdict(candidate.graph),
            "snippet": asdict(candidate.snippet),
            "rows": candidate.rows,
            "tbox_additions_nt": candidate.tbox_additions_nt,
            "tbox_removals_nt": candidate.tbox_removals_nt,
            "shape_additions_nt": candidate.shape_additions_nt,
            "shape_removals_nt": candidate.shape_removals_nt,
        }

    async def preview(
        self,
        reference: ArtifactRef,
        owner: ThreadScope,
        expected_review_sha256: str,
        decisions: Iterable[dict[str, object]],
    ) -> dict[str, object]:
        """Authorize an exact, unassessed authored draft; never change saved results."""
        if self.authorize is not None:
            await self.authorize(owner.owner_id, Permission.WORKFLOW_RUN)
        selected = await self.results.lookup(
            reference, owner, check_sources=self.results.readonly_sources
        )
        proposal = _model(selected.result)
        if selected.scope != owner:
            raise InvalidRequest(
                "Model merge preview requires the producing owner's checking context",
                code="result.model_review_private",
            )
        recorded = await self.results.checking_recorded(
            reference, owner, check_sources=self.results.readonly_sources
        )
        if recorded.prepared.scope != owner:
            raise InvalidRequest(
                "Model merge preview requires the producing owner's checking context",
                code="result.model_review_private",
            )
        context = _ontology(recorded)
        if context is None:
            raise InvalidRequest(
                "Model merge preview has no frozen checking context",
                code="result.model_review_context",
            )
        identity = _review_identity(reference, recorded, context)
        if identity != expected_review_sha256:
            raise StateConflict(
                "Model review changed; reload it before applying decisions",
                code="result.model_review_stale",
            )
        preview = await asyncio.to_thread(
            run_bounded,
            preview_model_merge,
            (proposal, tuple(decisions)),
            seconds=context.base.policy.max_seconds,
            label="model merge preview",
            kwargs={
                "base": context.base,
                "edit": context.edit,
                "shape_modules": context.shape_modules,
            },
        )
        await self._read(reference, owner)
        if self.authorize is not None:
            await self.authorize(owner.owner_id, Permission.WORKFLOW_RUN)
        common = {
            "reference": reference,
            "review_sha256": identity,
            "patch": preview.patch,
            "conflicts": preview.conflicts,
        }
        if preview.proposal is None:
            return {**common, "status": "conflicts"}
        return {
            **common,
            "status": "ready",
            "proposal": preview.proposal,
            "proposal_sha256": json_sha256(preview.proposal.model_dump(mode="json")),
            "abox_dropped_triples": preview.abox_dropped_triples,
            "abox_dropped_subjects": preview.abox_dropped_subjects,
            "abox_transform_skipped": preview.abox_transform_skipped,
        }
