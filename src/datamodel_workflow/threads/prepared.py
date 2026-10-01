"""One persisted work envelope and audit projection for installed workflow kinds."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors

import json
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, cast
from uuid import uuid4

from ..datamodel_snapshots.models import SnapshotManifest
from ..extraction.candidate import ExtractionCandidate, verify_recorded_candidate
from ..extraction.prepared import PreparedExtractionRun
from ..generation.context import PreparedRun
from ..generation.modelling import PreparedModellingRun
from ..generation.modelling_inputs import require_prepared_identity
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.threads.models import ArtifactRevision, Attempt
from datamodel_workflow.core.scopes import ThreadScope

if TYPE_CHECKING:
    from .repository import ThreadRepository

type CheckFrozenSources = Callable[
    ["ThreadRepository", ThreadScope, tuple[DocumentRef, ...]],
    Awaitable[None],
]

PreparedWork = PreparedRun | PreparedModellingRun | PreparedExtractionRun


def prepared_run(value: dict[str, Any]) -> PreparedWork:
    kind = value.get("kind", "annotation")
    if kind == "datamodel":
        with stored_data_errors():
            recorded = PreparedModellingRun.model_validate_json(json.dumps(value))
            require_prepared_identity(recorded)
        return recorded
    with stored_data_errors():
        if kind == "annotation":
            return PreparedRun.model_validate_json(
                json.dumps({key: item for key, item in value.items() if key != "kind"})
            )
        if kind == "extraction":
            return PreparedExtractionRun.model_validate_json(json.dumps(value))
        raise IntegrityViolation(f"unsupported prepared workflow kind: {kind}")


def prepared_documents(prepared: PreparedWork) -> tuple[DocumentRef, ...]:
    if isinstance(prepared, PreparedModellingRun):
        return tuple(source.document for source in prepared.inputs.evidence.sources)
    if isinstance(prepared, PreparedExtractionRun):
        return (prepared.source.document,)
    return (prepared.document,)


def prepared_evidence_documents(prepared: PreparedWork) -> tuple[DocumentRef, ...]:
    """Frozen source and example revisions disclosed by this executable work."""
    if isinstance(prepared, PreparedModellingRun):
        examples = tuple(
            example
            for group in prepared.inputs.reuse.example_groups
            for example in group.examples
        )
        return (
            *prepared_documents(prepared),
            *(
                source.document
                for source in prepared.inputs.evidence.reference_materials
            ),
            *(example.document for example in examples),
            *(
                reference
                for example in examples
                for reference in example.evidence_documents
            ),
            *(
                prepared.inputs.reuse.selected_cqs.evidence_documents
                if prepared.inputs.reuse.selected_cqs is not None
                else ()
            ),
            *(
                reference
                for artifact in prepared.inputs.reuse.selected_artifacts
                for reference in artifact.evidence_documents
            ),
            *(
                prepared.inputs.instruction.prior_proposal.evidence_documents
                if prepared.inputs.instruction.prior_proposal is not None
                else ()
            ),
        )
    if isinstance(prepared, PreparedExtractionRun):
        return prepared_documents(prepared)
    return (*prepared_documents(prepared), *prepared.example_documents)


def prepared_payload(prepared: PreparedWork) -> dict[str, Any]:
    if isinstance(prepared, PreparedExtractionRun):
        verify_recorded_candidate(prepared.candidate)
    encoded = prepared.model_dump_json()
    return cast(dict[str, Any], json.loads(encoded))


def make_attempt(prepared: PreparedWork, intent_ids: tuple[str, ...]) -> Attempt:
    if isinstance(prepared, PreparedExtractionRun):
        contract = prepared.candidate.contract
        assert contract.manifest_json is not None  # candidate verification requires it
        manifest = SnapshotManifest.model_validate_json(contract.manifest_json)
        if not manifest.root_module_ids:
            raise IntegrityViolation("extraction snapshot has no root module")
        root = next(
            (
                module
                for module in manifest.modules
                if module.module_id == manifest.root_module_ids[0]
            ),
            None,
        )
        if root is None:
            raise IntegrityViolation("extraction snapshot root module is missing")
        shapes = (
            artifact.source
            for module in manifest.modules
            for artifact in module.artifacts
            if artifact.role == "shapes"
        )
        return Attempt(
            attempt_id=uuid4().hex,
            intent_item_ids=intent_ids,
            documents=prepared_documents(prepared),
            snapshot=DatamodelSnapshotRef(
                commit_sha=root.tbox.commit_sha, closure_sha256=contract.closure_sha256
            ),
            prompt=(
                ArtifactRevision(
                    artifact_id=prepared.candidate.prompt_source.path,
                    revision=prepared.candidate.prompt_sha256,
                )
                if isinstance(prepared.candidate, ExtractionCandidate)
                else None
            ),
            mapping_recipe=(
                ArtifactRevision(
                    artifact_id=prepared.mapping_recipe.recipe_id,
                    revision=prepared.mapping_recipe.sha256,
                )
                if prepared.mapping_recipe is not None
                else None
            ),
            cqs=tuple(
                ArtifactRevision(artifact_id=item.path, revision=item.sha256)
                for item in contract.cq_catalogues.values()
            ),
            shapes=tuple(
                ArtifactRevision(artifact_id=item.path, revision=item.sha256)
                for item in shapes
            ),
            connection_id=prepared.selection.connection_id
            if prepared.selection
            else None,
            model_id=prepared.selection.model if prepared.selection else None,
        )
    if isinstance(prepared, PreparedModellingRun):
        inputs = prepared.inputs
        groups = inputs.reuse.example_groups
        example_documents = tuple(
            dict.fromkeys(
                example.document for group in groups for example in group.examples
            )
        )
        return Attempt(
            attempt_id=uuid4().hex,
            intent_item_ids=intent_ids,
            documents=prepared_documents(prepared),
            snapshot=inputs.scope.snapshot,
            prompt=ArtifactRevision(
                artifact_id=prepared.prompt_source.path, revision=prepared.prompt_sha256
            ),
            cqs=tuple(
                ArtifactRevision(artifact_id=value.path, revision=value.sha256)
                for value in inputs.target.base.cq_catalogues.values()
            ),
            shapes=tuple(
                ArtifactRevision(artifact_id=value.path, revision=value.sha256)
                for value in inputs.target.shape_modules
            ),
            connection_id=inputs.execution.selection.connection_id,
            model_id=inputs.execution.selection.model,
            context_identity_sha256=inputs.context.index_identity_sha256,
            example_documents=example_documents,
            example_selection_reason=(
                "; ".join(f"{group.task}: {group.selection_reason}" for group in groups)
                if groups
                else None
            ),
        )
    return Attempt(
        attempt_id=uuid4().hex,
        intent_item_ids=intent_ids,
        documents=(prepared.document,),
        snapshot=prepared.snapshot,
        prompt=ArtifactRevision(
            artifact_id=prepared.prompt_id, revision=prepared.prompt_sha256
        ),
        connection_id=prepared.selection.connection_id,
        model_id=prepared.selection.model,
        context_identity_sha256=prepared.context_identity_sha256,
        example_documents=prepared.example_documents,
        example_selection_reason=prepared.example_selection_reason,
    )
