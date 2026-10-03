"""Compose draft artifacts and reuse the shared offline checker without review authority."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor
from datamodel_workflow.datamodel.validation.store_execution import StoreSelection

from datamodel_workflow.core.errors import InvalidRequest

from dataclasses import dataclass, replace
from collections.abc import Mapping


from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ContentInput,
    RdfInput,
    ValidationInput,
)
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.catalogue import candidate_cq_catalogue
from datamodel_workflow.datamodel.validation.identity import candidate_tree_identity
from datamodel_workflow.datamodel.validation.models import (
    DatasetCheckReport as ContractReport,
)
from datamodel_workflow.datamodel.design.candidate import (
    CandidateArtifacts,
    candidate_artifacts,
)
from datamodel_workflow.datamodel.design.checks import contract_issues
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.datamodel.design.checking import (
    DraftEditScope,
    EvidenceRequirements,
)
from datamodel_workflow.datamodel.design.proposals import (
    ModelProposal,
    PlanProposal,
    proposal_revision,
    validate_evidence,
    validate_model_links,
)
from datamodel_workflow.core.source import SourceDocument


@dataclass(frozen=True)
class CandidateCheck:
    artifacts: CandidateArtifacts | None
    contracts: ContractReport | None
    report: StageReport
    evidence_coverage_assessed: bool
    warnings: tuple[str, ...]


def current_cqs_for_proposed_abox(
    base: ValidationInput,
) -> tuple[CompetencyQuestion, ...]:
    """Base-example answers are not an oracle for newly proposed ABox bytes."""
    return tuple(
        replace(
            cq,
            expected=None,
            not_applicable_reason=None,
            applicability_review_revision=None,
        )
        for cq in base.cqs
    )


@dataclass(frozen=True)
class CandidateSourceTree:
    """Exact generated source bytes and the paths authorized for this candidate."""

    modules: tuple[RdfInput, ...]
    shape_modules: tuple[RdfInput, ...]
    cq_catalogues: Mapping[str, ContentInput]
    owned_paths: tuple[str, ...]


def candidate_validation_input(
    base: ValidationInput,
    tree: CandidateSourceTree,
    *,
    abox: RdfInput,
    shapes: RdfInput | None,
    cqs: tuple[CompetencyQuestion, ...],
    shapes_origin: str,
) -> ValidationInput:
    """Bind exact candidate source bytes to the shared checker's manifest proof."""
    candidate = replace(
        base,
        modules=tree.modules,
        abox=abox,
        shapes=shapes,
        cqs=cqs,
        cq_catalogues=tree.cq_catalogues,
        shapes_origin=shapes_origin,
        shapes_review_revision=None,
    )
    if base.manifest_json is None:
        return candidate
    source_hashes = {
        item.path: item.sha256 for item in (*tree.modules, *tree.shape_modules)
    }
    source_hashes.update(
        {item.path: item.sha256 for item in tree.cq_catalogues.values()}
    )
    return replace(
        candidate,
        candidate_tree_sha256=candidate_tree_identity(source_hashes),
        candidate_source_hashes=source_hashes,
        candidate_owned_paths=tree.owned_paths,
        candidate_shape_modules=tree.shape_modules,
    )


def check_candidate(
    plan: PlanProposal,
    model: ModelProposal,
    *,
    base: ValidationInput,
    sources: tuple[SourceDocument, ...],
    target_module_id: str,
    edit: DraftEditScope,
    shape_modules: tuple[RdfInput, ...] = (),
    evidence_requirements: EvidenceRequirements = EvidenceRequirements(),
    bounded_executor: BoundedExecutor,
    store_selection: StoreSelection | None = None,
) -> CandidateCheck:
    """Current ABox CQs lack an oracle; reviewed regression expectations stay intact.

    The preparation boundary verifies the base manifest. Patched bytes are a draft,
    identified by that base closure plus the checker's exact candidate hashes; they
    must never be submitted under the unmodified released manifest.
    """
    evidence = validate_evidence(
        model, sources, required_assertions=evidence_requirements.required_assertions
    )
    warnings: tuple[str, ...] = (
        ()
        if evidence.coverage_assessed
        else (
            "Source evidence coverage is unassessed: a reviewer must select which assertions require support.",
        )
    )
    warnings += (
        "Generated CQ expectations and shape requirements are unreviewed proposals.",
    )
    issues = [*validate_model_links(plan, model), *evidence.issues]
    if not evidence_requirements.interpretation_allowed and any(
        item.basis == "interpretation" for item in model.evidence
    ):
        issues.append(
            Issue(
                code="interpretation_disabled",
                location="evidence",
                message="this run permits only explicit source evidence",
            )
        )
    try:
        artifacts = bounded_executor(
            candidate_artifacts,
            (model,),
            seconds=base.policy.max_seconds,
            label="candidate artifact build",
            kwargs={
                "base_modules": base.modules,
                "target_module_path": edit.target_module_path,
                "owned_namespaces": edit.owned_namespaces,
                "shape_modules": shape_modules,
                "target_shapes_path": edit.target_shapes_path,
                "schema_term_mode": edit.schema_term_mode or "extend_owned",
                "max_triples": base.policy.max_triples,
            },
        )
    except (ValueError, InvalidRequest, TimeoutError) as error:
        issues.append(
            Issue(
                code=(
                    error.code
                    if isinstance(error, InvalidRequest)
                    else "candidate_build_timeout"
                    if isinstance(error, TimeoutError)
                    else "invalid_owned_patch"
                ),
                location="model",
                message=str(error),
            )
        )
        return CandidateCheck(
            None,
            None,
            StageReport(valid=False, issues=tuple(issues)),
            evidence.coverage_assessed,
            warnings,
        )
    revision = proposal_revision(plan, model)
    queries = {item.question_id: item.query for item in model.queries}
    proposals = tuple(
        CompetencyQuestion(
            cq_id=f"proposal:{revision}:{question.id}",
            question=question.question,
            origin="user-intent-proposal",
            revision=revision,
            module_id=target_module_id,
            scope=question.scope,
            query=queries.get(question.id),
        )
        for question in plan.questions
    )
    catalogue = candidate_cq_catalogue(
        base, target_module_id, edit.target_cqs_path, proposals
    )
    catalogues = {**base.cq_catalogues, target_module_id: catalogue}
    owned_paths = [edit.target_module_path, catalogue.path]
    if edit.target_shapes_path is not None and any(
        item.path == edit.target_shapes_path for item in artifacts.shape_modules
    ):
        owned_paths.append(edit.target_shapes_path)
    contracts = run_check(
        candidate_validation_input(
            base,
            CandidateSourceTree(
                artifacts.modules,
                artifacts.shape_modules,
                catalogues,
                tuple(owned_paths),
            ),
            abox=RdfInput(
                "@proposal/abox.ttl",
                model.abox.encode("utf-8"),
                utf8_sha256(model.abox),
            ),
            shapes=artifacts.shapes,
            cqs=(*current_cqs_for_proposed_abox(base), *proposals),
            shapes_origin=f"proposal:{revision}",
        ),
        bounded_executor=bounded_executor,
        store_selection=store_selection,
    )
    issues.extend(contract_issues(contracts))
    return CandidateCheck(
        artifacts,
        contracts,
        StageReport(valid=not issues, issues=tuple(issues)),
        evidence.coverage_assessed,
        warnings,
    )
