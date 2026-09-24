"""Compose draft artifacts and reuse the shared offline checker without review authority."""

from __future__ import annotations

from dataclasses import dataclass, replace
from multiprocessing.connection import Connection

from ..content_hash import utf8_sha256
from ..validation import CompetencyQuestion, RdfInput, ValidationInput, run_check
from ..validation.bounded import disable_network, run_bounded
from ..validation.identity import candidate_tree_identity
from ..validation.models import ValidationReport as ContractReport
from .candidate import CandidateArtifacts, candidate_artifacts
from .context import AnnotationIssue, ValidationReport
from .stages.modelling import (
    AssertionRef,
    ModelProposal,
    PlanProposal,
    SourceDocument,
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


def _build_candidate_worker(
    connection: Connection, model: ModelProposal, modules: tuple[RdfInput, ...],
    target_module_path: str, owned_namespaces: tuple[str, ...],
    shape_modules: tuple[RdfInput, ...], target_shapes_path: str | None,
) -> None:
    """Bound RDF parsing and blank-node canonicalization before WP10 checks."""
    disable_network()
    try:
        result = candidate_artifacts(
            model, base_modules=modules, target_module_path=target_module_path,
            owned_namespaces=owned_namespaces, shape_modules=shape_modules,
            target_shapes_path=target_shapes_path,
        )
        connection.send((True, result))
    except ValueError as error:
        connection.send((False, str(error)))
    finally:
        connection.close()


def _bounded_candidate_artifacts(
    model: ModelProposal, *, base_modules: tuple[RdfInput, ...],
    target_module_path: str, owned_namespaces: tuple[str, ...],
    shape_modules: tuple[RdfInput, ...], target_shapes_path: str | None,
) -> CandidateArtifacts:
    response = run_bounded(
        _build_candidate_worker,
        (model, base_modules, target_module_path, owned_namespaces,
         shape_modules, target_shapes_path),
        seconds=30.0, label="candidate artifact build",
    )
    if not isinstance(response, tuple) or len(response) != 2:
        raise ValueError("candidate artifact worker returned an invalid result")
    success, value = response
    if success is not True or not isinstance(value, CandidateArtifacts):
        raise ValueError(str(value))
    return value


def _contract_issues(report: ContractReport) -> tuple[AnnotationIssue, ...]:
    sections = {
        name: getattr(report, name)
        for name in ("syntax", "vocabulary", "shape_syntax", "shacl", "catalogue", "robot")
    }
    for cq in report.cqs:
        sections[f"cq.{cq.cq_id}.execution"] = cq.execution
        sections[f"cq.{cq.cq_id}.comparison"] = cq.comparison
    for fixture in report.regressions:
        sections[f"regression.{fixture.fixture_id}.shacl"] = fixture.shacl
        for cq in fixture.cqs:
            sections[f"regression.{fixture.fixture_id}.{cq.cq_id}.execution"] = cq.execution
            sections[f"regression.{fixture.fixture_id}.{cq.cq_id}.comparison"] = cq.comparison
    return tuple(
        AnnotationIssue(
            code="contract_check_failed", location=name,
            message="; ".join((section.detail, *section.issues)),
        )
        for name, section in sections.items()
        if section.status in {"failed", "unavailable"}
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
    interpretation_allowed: bool = False,
    required_assertions: tuple[AssertionRef, ...] | None = None,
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
        artifacts = _bounded_candidate_artifacts(
            model, base_modules=base.modules, target_module_path=target_module_path,
            owned_namespaces=owned_namespaces, shape_modules=shape_modules,
            target_shapes_path=target_shapes_path,
        )
    except (ValueError, TimeoutError) as error:
        issues.append(AnnotationIssue(
            code="candidate_build_timeout" if isinstance(error, TimeoutError) else "invalid_owned_patch",
            location="model", message=str(error),
        ))
        return CandidateCheck(None, None, ValidationReport(valid=False, issues=tuple(issues)),
                              evidence.coverage_assessed, warnings)
    revision = utf8_sha256(plan.model_dump_json() + model.model_dump_json())
    queries = {item.question_id: item.query for item in model.queries}
    proposals = tuple(CompetencyQuestion(
        cq_id=f"proposal:{revision}:{question.id}", question=question.question,
        origin="user-intent-proposal", revision=revision, module_id=target_module_id,
        scope=question.scope, query=queries.get(question.id),
    ) for question in plan.questions)
    candidate_base = base
    if base.manifest_json is not None:
        source_hashes = {
            item.path: item.sha256
            for item in (*artifacts.modules, *artifacts.shape_modules)
        }
        source_hashes.update({item.path: item.sha256 for item in base.cq_catalogues.values()})
        owned_paths = [target_module_path]
        if target_shapes_path is not None and any(
            item.path == target_shapes_path for item in artifacts.shape_modules
        ):
            owned_paths.append(target_shapes_path)
        candidate_base = replace(
            base, candidate_tree_sha256=candidate_tree_identity(source_hashes),
            candidate_source_hashes=source_hashes,
            candidate_owned_paths=tuple(owned_paths),
            candidate_shape_modules=artifacts.shape_modules,
        )
    contracts = run_check(replace(
        candidate_base, modules=artifacts.modules,
        abox=RdfInput("@proposal/abox.ttl", model.abox.encode("utf-8"), utf8_sha256(model.abox)),
        shapes=artifacts.shapes,
        cqs=(*base.cqs, *proposals),
        shapes_origin=f"proposal:{revision}", shapes_review_revision=None,
    ))
    issues.extend(_contract_issues(contracts))
    return CandidateCheck(
        artifacts, contracts, ValidationReport(valid=not issues, issues=tuple(issues)),
        evidence.coverage_assessed, warnings,
    )
