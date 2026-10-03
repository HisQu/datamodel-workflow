"""Check a selected draft ABox against exact proposed ontology and shape sources."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor
from datamodel_workflow.datamodel.validation.store_execution import StoreSelection

from datamodel_workflow.core.errors import IntegrityViolation

from typing import Literal, Self

from pydantic import model_validator

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.text_references import TextSha256
from datamodel_workflow.datamodel.validation.models import RdfInput, ValidationInput
from datamodel_workflow.datamodel.validation.checker import run_check_with_applicability
from datamodel_workflow.datamodel.validation.models import (
    DatasetCheckReport as ContractReport,
)
from datamodel_workflow.datamodel.design.candidate import (
    candidate_shapes,
    candidate_tbox,
)
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.checking import DraftEditScope
from datamodel_workflow.datamodel.design.model_checks import (
    CandidateSourceTree,
    candidate_validation_input,
    current_cqs_for_proposed_abox,
)
from datamodel_workflow.datamodel.design.artifacts import (
    ABoxProposal,
    SHACLProposal,
    TBoxProposal,
)
from datamodel_workflow.core.artifacts import ArtifactKind, ArtifactRef, artifact_ref


class VerificationArtifact(FrozenModel):
    scope: Literal["abox_against_selected_tbox_shacl"] = (
        "abox_against_selected_tbox_shacl"
    )
    status: Literal["passed", "failed", "unassessed"]
    current_cq_comparison_status: Literal["unassessed"] = "unassessed"
    tbox: ArtifactRef
    abox: ArtifactRef
    shacl: ArtifactRef
    candidate_tree_sha256: TextSha256
    contract_report: ContractReport

    @model_validator(mode="after")
    def exact_report_kind(self) -> Self:
        if (self.tbox.kind, self.abox.kind, self.shacl.kind) != (
            "tbox",
            "abox",
            "shacl",
        ):
            raise ValueError(
                "verification inputs must bind TBox, ABox and SHACL proposals"
            )
        if (
            self.contract_report.input_hashes.get("@candidate_tree")
            != self.candidate_tree_sha256
        ):
            raise ValueError(
                "verification report differs from its candidate source tree"
            )
        return self


def _status(
    report: ContractReport, applicable: bool
) -> Literal["passed", "failed", "unassessed"]:
    if report.blocking:
        return "failed"
    if (
        not applicable
        or report.shape_syntax.status != "passed"
        or report.shacl.status != "passed"
    ):
        return "unassessed"
    return "passed"


class VerificationBindings(FrozenModel):
    """Producer identities and optional exact saved references for three proposals."""

    tbox_stage_id: str
    abox_stage_id: str
    shacl_stage_id: str
    tbox_ref: ArtifactRef | None = None
    abox_ref: ArtifactRef | None = None
    shacl_ref: ArtifactRef | None = None


def verify_abox(
    tbox: TBoxProposal,
    abox: ABoxProposal,
    shacl: SHACLProposal,
    *,
    bindings: VerificationBindings,
    base: ValidationInput,
    edit: DraftEditScope,
    shape_modules: tuple[RdfInput, ...],
    bounded_executor: BoundedExecutor,
    store_selection: StoreSelection | None = None,
) -> VerificationArtifact:
    """A computed failing report is evidence, while malformed bindings are errors."""
    if base.manifest_json is None or base.policy.require_reviewed:
        raise IntegrityViolation(
            "draft verification needs a pinned base manifest and draft policy"
        )
    references: list[ArtifactRef] = []
    proposals: tuple[
        tuple[
            str,
            ArtifactKind,
            TBoxProposal | ABoxProposal | SHACLProposal,
            ArtifactRef | None,
        ],
        ...,
    ] = (
        (bindings.tbox_stage_id, "tbox", tbox, bindings.tbox_ref),
        (bindings.abox_stage_id, "abox", abox, bindings.abox_ref),
        (bindings.shacl_stage_id, "shacl", shacl, bindings.shacl_ref),
    )
    for producer_id, kind, payload, supplied in proposals:
        reference = artifact_ref(
            supplied.producer_id if supplied is not None else producer_id,
            kind,
            payload,
            origin=supplied.origin if supplied is not None else None,
        )
        if supplied is not None and (
            supplied != reference
            or (supplied.origin is None and supplied.producer_id != producer_id)
        ):
            raise IntegrityViolation(
                "verification reference differs from its supplied proposal"
            )
        references.append(reference)
    ontology = bounded_executor(
        candidate_tbox,
        (tbox,),
        seconds=base.policy.max_seconds,
        label="verification TBox candidate",
        kwargs={
            "base_modules": base.modules,
            "target_module_path": edit.target_module_path,
            "owned_namespaces": edit.owned_namespaces,
            "schema_term_mode": edit.schema_term_mode or "extend_owned",
            "max_triples": base.policy.max_triples,
        },
    )
    shapes = bounded_executor(
        candidate_shapes,
        (shacl,),
        seconds=base.policy.max_seconds,
        label="verification SHACL candidate",
        kwargs={
            "shape_modules": shape_modules,
            "target_shapes_path": edit.target_shapes_path,
            "owned_namespaces": edit.owned_namespaces,
            "max_triples": base.policy.max_triples,
        },
    )
    proposed_abox = RdfInput(
        "@verification/abox.ttl",
        abox.abox.encode("utf-8"),
        utf8_sha256(abox.abox),
    )
    owned_paths = [edit.target_module_path]
    if edit.target_shapes_path is not None and any(
        item.path == edit.target_shapes_path for item in shapes.shape_modules
    ):
        owned_paths.append(edit.target_shapes_path)
    check_input = candidate_validation_input(
        base,
        CandidateSourceTree(
            ontology.modules,
            shapes.shape_modules,
            base.cq_catalogues,
            tuple(owned_paths),
        ),
        abox=proposed_abox,
        shapes=shapes.shapes,
        cqs=current_cqs_for_proposed_abox(base),
        shapes_origin="draft-verification",
    )
    report, applicable = run_check_with_applicability(
        check_input,
        bounded_executor=bounded_executor,
        store_selection=store_selection,
    )
    candidate_tree = check_input.candidate_tree_sha256
    assert candidate_tree is not None
    return VerificationArtifact(
        status=_status(report, applicable),
        tbox=references[0],
        abox=references[1],
        shacl=references[2],
        candidate_tree_sha256=candidate_tree,
        contract_report=report,
    )
