"""Complete model proposals reuse the full candidate validation contract."""

from collections.abc import Mapping
from pydantic import BaseModel
from datamodel_workflow.knowledge.examples import format_model_example
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.datamodel.validation.check_outcome import (
    CheckEvidence,
    CheckOutcome,
)
from datamodel_workflow.datamodel.design.proposals import (
    ModelProposal,
    PlanProposal,
    parse_model,
)
from datamodel_workflow.datamodel.design.artifacts import (
    TBoxProposal,
    ABoxProposal,
    SHACLProposal,
    parse_model_completion,
    compose_model_proposal,
)
from datamodel_workflow.datamodel.design.model_checks import check_candidate
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.common import ontology, evidence_sources, policy
from datamodel_workflow.steps.kinds.verify_abox import (
    VerificationResult,
    check as check_verification,
)


def binding_check(inputs: Mapping[str, str]) -> None:
    parts = {"tbox", "abox", "shacl"} & inputs.keys()
    if parts and parts != {"tbox", "abox", "shacl"}:
        raise InvalidRequest(
            "model components must be bound together", code="pipeline.model_components"
        )


def parse(raw: str, frame: StepFrame) -> tuple[BaseModel | None, tuple[Issue, ...]]:
    if "tbox" not in frame.inputs:
        return parse_model(raw)
    completion, issues = parse_model_completion(raw)
    if completion is None or issues:
        return None, issues
    return compose_model_proposal(
        completion,
        tbox=frame.value("tbox", TBoxProposal),
        abox=frame.value("abox", ABoxProposal),
        shacl=frame.value("shacl", SHACLProposal),
    ), ()


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    if "verification" in frame.inputs:
        verification = frame.value("verification", VerificationResult)
        if not (await check_verification(verification, frame)).valid:
            return StageReport(
                valid=False,
                issues=(
                    Issue(
                        code="pipeline.verification_not_passed",
                        location="verification",
                        message="model requires passing bound verification",
                    ),
                ),
            )
        expected = tuple(
            frame.inputs[name].reference
            for name in ("tbox", "abox", "shacl")
            if name in frame.inputs
        )
        if expected != (verification.tbox, verification.abox, verification.shacl):
            return StageReport(
                valid=False,
                issues=(
                    Issue(
                        code="pipeline.verification_bindings",
                        location="verification",
                        message="verification must check the exact bound model components",
                    ),
                ),
            )
    context = ontology(frame)
    checked = check_candidate(
        frame.value("plan", PlanProposal),
        ModelProposal.model_validate(value),
        base=context.base,
        sources=evidence_sources(frame),
        target_module_id=context.target_module_id,
        edit=context.edit,
        shape_modules=context.shape_modules,
        evidence_requirements=policy(frame),
        bounded_executor=frame.services.bounded_executor,
        store_selection=frame.services.store_selection,
    )
    return CheckOutcome(
        valid=checked.report.valid,
        issues=checked.report.issues,
        check_evidence=CheckEvidence(
            dataset_report=checked.contracts,
            evidence_coverage_assessed=checked.evidence_coverage_assessed,
            interpretation_present=any(
                item.basis == "interpretation"
                for item in ModelProposal.model_validate(value).evidence
            ),
            warnings=checked.warnings,
        ),
    )


SPEC = StepSpec(
    "model",
    "ai",
    {
        "plan": InputPort(("plan",), True),
        "tbox": InputPort(("tbox",)),
        "abox": InputPort(("abox",)),
        "shacl": InputPort(("shacl",)),
        "verification": InputPort(("verification",)),
        "assessment": InputPort(("assessment",)),
        "prior_model": InputPort(("model",)),
    },
    ("sources", "ontology", "policy", "instruction", "examples", "guidelines"),
    ResultCodec(
        "model",
        ModelProposal,
        "urn:dmw:Model",
        example_formatter=format_model_example,
    ),
    check,
    parse=parse,
    binding_check=binding_check,
)
