"""Compose draft artifacts and reuse the shared offline checker without review authority."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

from ..bounded_execution import run_bounded
from ..content_hash import utf8_sha256
from ..validation import CompetencyQuestion, RdfInput, ValidationInput, run_check
from ..validation.catalogue import candidate_cq_catalogue
from ..validation.identity import candidate_tree_identity
from ..validation.models import ValidationReport as ContractReport
from .candidate import CandidateArtifacts, candidate_artifacts
from .checks import contract_issues
from .context import AnnotationIssue, ValidationReport
from .stages.modelling import (
    AssertionRef,
    ModelProposal,
    PlanProposal,
    SourceDocument,
    proposal_revision,
    validate_evidence,
    validate_model_links,
)


@dataclass(frozen=True)
class CandidateCheck:
    artifacts: CandidateArtifacts | None
    contracts: ContractReport | None
    report: ValidationReport
    evidence_coverage_assessed: bool
    warnings: tuple[str, ...]


def check_candidate(
    plan: PlanProposal,
    model: ModelProposal,
    *,
    base: ValidationInput,
    sources: tuple[SourceDocument, ...],
    target_module_path: str,
    target_module_id: str,
    owned_namespaces: tuple[str, ...],
    shape_modules: tuple[RdfInput, ...] = (),
    target_shapes_path: str | None = None,
    target_cqs_path: str | None = None,
    interpretation_allowed: bool = False,
    required_assertions: tuple[AssertionRef, ...] | None = None,
    schema_term_mode: Literal["extend_owned", "existing_only"] = "extend_owned",
) -> CandidateCheck:
    """New CQs have no oracle. Reviewed base CQs and regression examples stay intact.

    The preparation boundary verifies the base manifest. Patched bytes are a draft,
    identified by that base closure plus the checker's exact candidate hashes; they
    must never be submitted under the unmodified released manifest.
    """
    evidence = validate_evidence(model, sources, required_assertions=required_assertions)
    warnings: tuple[str, ...] = (() if evidence.coverage_assessed else (
        "Source evidence coverage is unassessed: a reviewer must select which assertions require support.",
    ))
    warnings += ("Generated CQ expectations and shape requirements are unreviewed proposals.",)
    issues = [*validate_model_links(plan, model), *evidence.issues]
    if not interpretation_allowed and any(
        item.basis == "interpretation" for item in model.evidence
    ):
        issues.append(AnnotationIssue(
            code="interpretation_disabled", location="evidence",
            message="this run permits only explicit source evidence",
        ))
    try:
        artifacts = run_bounded(
            candidate_artifacts, (model,), seconds=base.policy.max_seconds,
            label="candidate artifact build",
            kwargs={"base_modules": base.modules, "target_module_path": target_module_path,
                    "owned_namespaces": owned_namespaces, "shape_modules": shape_modules,
                    "target_shapes_path": target_shapes_path,
                    "schema_term_mode": schema_term_mode,
                    "max_triples": base.policy.max_triples},
        )
    except (ValueError, TimeoutError) as error:
        issues.append(AnnotationIssue(
            code="candidate_build_timeout" if isinstance(error, TimeoutError) else "invalid_owned_patch",
            location="model", message=str(error),
        ))
        return CandidateCheck(None, None, ValidationReport(valid=False, issues=tuple(issues)),
                              evidence.coverage_assessed, warnings)
    revision = proposal_revision(plan, model)
    queries = {item.question_id: item.query for item in model.queries}
    proposals = tuple(CompetencyQuestion(
        cq_id=f"proposal:{revision}:{question.id}", question=question.question,
        origin="user-intent-proposal", revision=revision, module_id=target_module_id,
        scope=question.scope, query=queries.get(question.id),
    ) for question in plan.questions)
    catalogue = candidate_cq_catalogue(base, target_module_id, target_cqs_path, proposals)
    catalogues = {**base.cq_catalogues, target_module_id: catalogue}
    candidate_base = base
    if base.manifest_json is not None:
        source_hashes = {
            item.path: item.sha256
            for item in (*artifacts.modules, *artifacts.shape_modules)
        }
        source_hashes.update({item.path: item.sha256 for item in catalogues.values()})
        owned_paths = [target_module_path, catalogue.path]
        if target_shapes_path is not None and any(
            item.path == target_shapes_path for item in artifacts.shape_modules
        ):
            owned_paths.append(target_shapes_path)
        candidate_base = replace(
            base, candidate_tree_sha256=candidate_tree_identity(source_hashes),
            candidate_source_hashes=source_hashes,
            candidate_owned_paths=tuple(owned_paths),
            candidate_shape_modules=artifacts.shape_modules,
            cq_catalogues=catalogues,
        )
    contracts = run_check(replace(
        candidate_base, modules=artifacts.modules,
        abox=RdfInput("@proposal/abox.ttl", model.abox.encode("utf-8"), utf8_sha256(model.abox)),
        shapes=artifacts.shapes,
        cqs=(*base.cqs, *proposals),
        cq_catalogues=catalogues,
        shapes_origin=f"proposal:{revision}", shapes_review_revision=None,
    ))
    issues.extend(contract_issues(contracts))
    return CandidateCheck(
        artifacts, contracts, ValidationReport(valid=not issues, issues=tuple(issues)),
        evidence.coverage_assessed, warnings,
    )
