"""Check a selected draft ABox against exact proposed ontology and shape sources."""

from __future__ import annotations

from ..errors import IntegrityViolation

from typing import Literal, Self

from pydantic import model_validator
from ..bounded_execution import run_bounded
from ..content_hash import utf8_sha256
from ..text_references import TextSha256
from ..validation import RdfInput, ValidationInput
from ..validation.checker import run_check_with_applicability
from ..validation.models import ValidationReport as ContractReport
from .candidate import candidate_shapes, candidate_tbox
from .context import FrozenModel
from .modelling_checks import candidate_validation_input, current_cqs_for_proposed_abox
from .stages.artifacts import ABoxProposal, SHACLProposal, TBoxProposal
from .stages.assessments import ArtifactKind, ArtifactRef, artifact_ref

class VerificationArtifact(FrozenModel):
    scope: Literal["abox_against_selected_tbox_shacl"] = "abox_against_selected_tbox_shacl"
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
            "tbox", "abox", "shacl"
        ):
            raise ValueError("verification inputs must bind TBox, ABox and SHACL proposals")
        if self.contract_report.input_hashes.get("@candidate_tree") != self.candidate_tree_sha256:
            raise ValueError("verification report differs from its candidate source tree")
        return self


def _status(report: ContractReport, applicable: bool) -> Literal[
    "passed", "failed", "unassessed"
]:
    if report.blocking:
        return "failed"
    if (not applicable or report.shape_syntax.status != "passed"
            or report.shacl.status != "passed"):
        return "unassessed"
    return "passed"


def verify_abox(
    tbox: TBoxProposal, abox: ABoxProposal, shacl: SHACLProposal, *,
    tbox_stage_id: str, abox_stage_id: str, shacl_stage_id: str,
    tbox_ref: ArtifactRef | None = None, abox_ref: ArtifactRef | None = None,
    shacl_ref: ArtifactRef | None = None,
    base: ValidationInput, target_module_path: str,
    owned_namespaces: tuple[str, ...], shape_modules: tuple[RdfInput, ...],
    target_shapes_path: str | None,
    schema_term_mode: Literal["extend_owned", "existing_only"] = "extend_owned",
) -> VerificationArtifact:
    """A computed failing report is evidence, while malformed bindings are errors."""
    if base.manifest_json is None or base.policy.require_reviewed:
        raise IntegrityViolation("draft verification needs a pinned base manifest and draft policy")
    references: list[ArtifactRef] = []
    bindings: tuple[tuple[str, ArtifactKind, TBoxProposal | ABoxProposal | SHACLProposal,
                          ArtifactRef | None], ...] = (
        (tbox_stage_id, "tbox", tbox, tbox_ref),
        (abox_stage_id, "abox", abox, abox_ref),
        (shacl_stage_id, "shacl", shacl, shacl_ref),
    )
    for producer_id, kind, payload, supplied in bindings:
        reference = artifact_ref(
            supplied.producer_id if supplied is not None else producer_id, kind, payload,
            origin=supplied.origin if supplied is not None else None,
        )
        if supplied is not None and (
            supplied != reference
            or supplied.origin is None and supplied.producer_id != producer_id
        ):
            raise IntegrityViolation("verification reference differs from its supplied proposal")
        references.append(reference)
    ontology = run_bounded(
        candidate_tbox, (tbox,), seconds=base.policy.max_seconds,
        label="verification TBox candidate", kwargs={
            "base_modules": base.modules, "target_module_path": target_module_path,
            "owned_namespaces": owned_namespaces,
            "schema_term_mode": schema_term_mode,
            "max_triples": base.policy.max_triples,
        },
    )
    shapes = run_bounded(
        candidate_shapes, (shacl,), seconds=base.policy.max_seconds,
        label="verification SHACL candidate", kwargs={
            "shape_modules": shape_modules, "target_shapes_path": target_shapes_path,
            "owned_namespaces": owned_namespaces, "max_triples": base.policy.max_triples,
        },
    )
    proposed_abox = RdfInput(
        "@verification/abox.ttl", abox.abox.encode("utf-8"), utf8_sha256(abox.abox),
    )
    owned_paths = [target_module_path]
    if target_shapes_path is not None and any(
        item.path == target_shapes_path for item in shapes.shape_modules
    ):
        owned_paths.append(target_shapes_path)
    check_input = candidate_validation_input(
        base, modules=ontology.modules, abox=proposed_abox,
        shape_modules=shapes.shape_modules, shapes=shapes.shapes,
        cqs=current_cqs_for_proposed_abox(base), cq_catalogues=base.cq_catalogues,
        owned_paths=tuple(owned_paths), shapes_origin="draft-verification",
    )
    report, applicable = run_check_with_applicability(check_input)
    candidate_tree = check_input.candidate_tree_sha256
    assert candidate_tree is not None
    return VerificationArtifact(
        status=_status(report, applicable),
        tbox=references[0], abox=references[1], shacl=references[2],
        candidate_tree_sha256=candidate_tree, contract_report=report,
    )
