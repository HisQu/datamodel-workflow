"""Checks for independent proposals, without full-model or review authority."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

from datamodel_workflow.core.errors import InvalidRequest

from typing import Literal

from rdflib import Graph

from datamodel_workflow.rdf.graphs import RdfParseError, combined_rdf_input, parse_rdf
from datamodel_workflow.datamodel.validation.models import RdfInput, ValidationInput
from datamodel_workflow.datamodel.validation.shacl import check_shacl
from datamodel_workflow.datamodel.design.candidate import (
    candidate_shapes,
    candidate_tbox,
)
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.datamodel.design.artifacts import (
    ABoxProposal,
    SHACLProposal,
    TBoxProposal,
)
from datamodel_workflow.datamodel.design.proposals import (
    AssertionRef,
    validate_assertion_evidence,
)
from datamodel_workflow.core.source import SourceDocument


def _patch_error(
    kind: str, error: RdfParseError | InvalidRequest | TimeoutError
) -> StageReport:
    return StageReport(
        valid=False,
        issues=(
            Issue(
                code=(
                    error.code
                    if isinstance(error, InvalidRequest)
                    else "candidate_build_timeout"
                    if isinstance(error, TimeoutError)
                    else "invalid_owned_patch"
                ),
                location=kind,
                message=str(error),
            ),
        ),
    )


def check_tbox(
    proposal: TBoxProposal,
    *,
    base: ValidationInput,
    target_module_path: str,
    owned_namespaces: tuple[str, ...],
    schema_term_mode: Literal["extend_owned", "existing_only"] = "extend_owned",
    bounded_executor: BoundedExecutor,
) -> StageReport:
    """Check RDF syntax, ownership, removals and selected schema-term policy."""
    try:
        bounded_executor(
            candidate_tbox,
            (proposal,),
            seconds=base.policy.max_seconds,
            label="TBox candidate build",
            kwargs={
                "base_modules": base.modules,
                "target_module_path": target_module_path,
                "owned_namespaces": owned_namespaces,
                "schema_term_mode": schema_term_mode,
                "max_triples": base.policy.max_triples,
            },
        )
    except (RdfParseError, InvalidRequest, TimeoutError) as error:
        return _patch_error("tbox", error)
    return StageReport(valid=True)


def check_abox(
    proposal: ABoxProposal,
    *,
    base: ValidationInput,
    sources: tuple[SourceDocument, ...],
    interpretation_allowed: bool = False,
    required_assertions: tuple[AssertionRef, ...] | None = None,
    bounded_executor: BoundedExecutor,
) -> StageReport:
    """Check exact source evidence and RDF syntax; later TBox binding is separate."""
    try:
        evidence = bounded_executor(
            validate_assertion_evidence,
            (proposal.abox, proposal.evidence, sources),
            seconds=base.policy.max_seconds,
            label="ABox evidence check",
            kwargs={
                "required_assertions": required_assertions,
                "max_triples": base.policy.max_triples,
            },
        )
    except TimeoutError as error:
        return _patch_error("abox", error)
    issues = list(evidence.issues)
    if not interpretation_allowed and any(
        claim.basis == "interpretation" for claim in proposal.evidence
    ):
        issues.append(
            Issue(
                code="interpretation_disabled",
                location="evidence",
                message="this run permits only explicit source evidence",
            )
        )
    return StageReport(valid=not issues, issues=tuple(issues))


def _base_tbox(base: ValidationInput) -> Graph:
    combined = combined_rdf_input(
        "@candidate/base-tbox.ttl",
        base.modules,
        max_triples=base.policy.max_triples,
    )
    return parse_rdf(combined, base.policy.max_triples)


def check_shacl_proposal(
    proposal: SHACLProposal,
    *,
    base: ValidationInput,
    shape_modules: tuple[RdfInput, ...],
    target_shapes_path: str | None,
    owned_namespaces: tuple[str, ...],
    bounded_executor: BoundedExecutor,
) -> StageReport:
    """Check owned patch and SHACL syntax; instance conformance waits for a model."""
    try:
        candidate = bounded_executor(
            candidate_shapes,
            (proposal,),
            seconds=base.policy.max_seconds,
            label="SHACL candidate build",
            kwargs={
                "shape_modules": shape_modules,
                "target_shapes_path": target_shapes_path,
                "owned_namespaces": owned_namespaces,
                "max_triples": base.policy.max_triples,
            },
        )
        if candidate.shapes is None:
            raise InvalidRequest(
                "SHACL proposal has no shape graph",
                code="candidate.shape_graph_required",
            )
        shapes = parse_rdf(candidate.shapes, base.policy.max_triples)
        tbox = _base_tbox(base)
        syntax, _ = check_shacl(
            Graph(), tbox, shapes, base.policy, bounded_executor=bounded_executor
        )
    except (RdfParseError, InvalidRequest, TimeoutError) as error:
        return _patch_error("shacl", error)
    if syntax.status != "passed":
        return StageReport(
            valid=False,
            issues=(
                Issue(
                    code="invalid_shacl",
                    location="shacl",
                    message=syntax.detail,
                ),
            ),
        )
    return StageReport(valid=True)
