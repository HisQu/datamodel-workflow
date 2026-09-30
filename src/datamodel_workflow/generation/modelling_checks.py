"""Compose draft artifacts and reuse the shared offline checker without review authority."""

from __future__ import annotations

from ..errors import InvalidRequest

from dataclasses import dataclass, replace
from collections.abc import Mapping
from typing import Literal

from ..bounded_execution import run_bounded
from ..content_hash import utf8_sha256
from ..validation import CompetencyQuestion, ContentInput, RdfInput, ValidationInput, run_check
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


def current_cqs_for_proposed_abox(
    base: ValidationInput,
) -> tuple[CompetencyQuestion, ...]:
    """Base-example answers are not an oracle for newly proposed ABox bytes."""
    return tuple(replace(
        cq, expected=None, not_applicable_reason=None,
        applicability_review_revision=None,
    ) for cq in base.cqs)


def candidate_validation_input(
    base: ValidationInput, *, modules: tuple[RdfInput, ...],
    abox: RdfInput, shape_modules: tuple[RdfInput, ...], shapes: RdfInput | None,
    cqs: tuple[CompetencyQuestion, ...],
    cq_catalogues: Mapping[str, ContentInput], owned_paths: tuple[str, ...],
    shapes_origin: str,
) -> ValidationInput:
    """Bind exact candidate source bytes to the shared checker's manifest proof."""
    candidate = replace(
        base, modules=modules, abox=abox, shapes=shapes, cqs=cqs,
        cq_catalogues=cq_catalogues, shapes_origin=shapes_origin,
        shapes_review_revision=None,
    )
    if base.manifest_json is None:
        return candidate
    source_hashes = {item.path: item.sha256 for item in (*modules, *shape_modules)}
    source_hashes.update({item.path: item.sha256 for item in cq_catalogues.values()})
    return replace(
        candidate, candidate_tree_sha256=candidate_tree_identity(source_hashes),
        candidate_source_hashes=source_hashes,
        candidate_owned_paths=owned_paths,
        candidate_shape_modules=shape_modules,
    )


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
    """Current ABox CQs lack an oracle; reviewed regression expectations stay intact.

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
    except (ValueError, InvalidRequest, TimeoutError) as error:
        issues.append(AnnotationIssue(
            code=(error.code if isinstance(error, InvalidRequest) else
              "candidate_build_timeout" if isinstance(error, TimeoutError) else "invalid_owned_patch"),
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
    owned_paths = [target_module_path, catalogue.path]
    if target_shapes_path is not None and any(
        item.path == target_shapes_path for item in artifacts.shape_modules
    ):
        owned_paths.append(target_shapes_path)
    contracts = run_check(candidate_validation_input(
        base, modules=artifacts.modules,
        abox=RdfInput("@proposal/abox.ttl", model.abox.encode("utf-8"), utf8_sha256(model.abox)),
        shape_modules=artifacts.shape_modules, shapes=artifacts.shapes,
        cqs=(*current_cqs_for_proposed_abox(base), *proposals), cq_catalogues=catalogues,
        owned_paths=tuple(owned_paths), shapes_origin=f"proposal:{revision}",
    ))
    issues.extend(contract_issues(contracts))
    return CandidateCheck(
        artifacts, contracts, ValidationReport(valid=not issues, issues=tuple(issues)),
        evidence.coverage_assessed, warnings,
    )
