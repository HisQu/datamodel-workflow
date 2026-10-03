"""One human consolidation step over exact reusable CQ and catalogue sources."""

from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.datamodel.design.cq_decision_contracts import (
    CatalogueCQSource,
    InputCQSource,
)
from datamodel_workflow.datamodel.design.cq_lineage import (
    CQArtifactOrigin,
    CQCatalogueOrigin,
    CQConsolidation,
    CQDecisionSource,
    CQLineageLink,
)
from datamodel_workflow.datamodel.design.proposals import (
    MAX_PROPOSED_QUESTIONS,
    CQProposal,
    PlanProposal,
    ProposedQuestion,
)
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.steps.kinds.cq import SPEC as CQ
from datamodel_workflow.steps.kinds.human import CQDecision, human, parse_human_payload
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.registry import InputPort, StepSpec


@dataclass(frozen=True)
class ResolvedSource:
    identity: CQDecisionSource
    questions: tuple[ProposedQuestion, ...]
    unresolved: tuple[str, ...] = ()


def _reject(message: str) -> InvalidRequest:
    return InvalidRequest(message, code="pipeline.cq_decision")


def _catalogue(frame: StepFrame, source: CatalogueCQSource) -> ResolvedSource:
    base = frame.frozen("ontology", OntologyContext).base
    question = next(
        (
            question
            for question in base.cqs
            if question.module_id == source.module_id and question.cq_id == source.cq_id
        ),
        None,
    )
    catalogue = base.cq_catalogues.get(source.module_id)
    if (
        source.closure_sha256 != base.closure_sha256
        or catalogue is None
        or question is None
    ):
        raise _reject("Catalogue selection must match the frozen ontology closure")
    proposed = ProposedQuestion(
        id=question.cq_id,
        question=question.question,
        rationale=f"Pinned catalogue {question.module_id}:{question.cq_id}",
        scope=question.scope,
    )
    return ResolvedSource(
        CQDecisionSource(
            origin=CQCatalogueOrigin(
                closure_sha256=base.closure_sha256,
                catalogue_sha256=catalogue.sha256,
                module_id=question.module_id,
                cq_id=question.cq_id,
                revision=question.revision,
            ),
            selected_ids=(),
        ),
        (proposed,),
    )


def _input(frame: StepFrame, source: InputCQSource) -> ResolvedSource:
    result = frame.inputs.get(source.port)
    if result is None or result.reference.kind not in {"cqs", "plan"}:
        raise _reject("CQ selection must name a bound CQ or plan input")
    value = (
        frame.value(source.port, CQProposal)
        if result.reference.kind == "cqs"
        else frame.value(source.port, PlanProposal)
    )
    return ResolvedSource(
        CQDecisionSource(
            origin=CQArtifactOrigin(input_port=source.port, artifact=result.reference),
            selected_ids=(),
        ),
        value.questions,
        value.unresolved,
    )


def _resolve(frame: StepFrame, decision: CQDecision) -> tuple[ResolvedSource, ...]:
    ports = {
        selection.source.port
        for selection in decision.source_selections
        if isinstance(selection.source, InputCQSource)
    }
    if ports != set(frame.inputs):
        raise _reject("Select questions from every bound consolidation input")
    resolved = []
    for selection in decision.source_selections:
        source = (
            _input(frame, selection.source)
            if isinstance(selection.source, InputCQSource)
            else _catalogue(frame, selection.source)
        )
        if not set(selection.source_question_ids) <= {
            question.id for question in source.questions
        }:
            raise _reject("Selected questions must exist in their exact input revision")
        resolved.append(
            ResolvedSource(
                source.identity.model_copy(
                    update={"selected_ids": selection.source_question_ids}
                ),
                source.questions,
                source.unresolved,
            )
        )
    if sum(len(source.questions) for source in resolved) > MAX_PROPOSED_QUESTIONS:
        raise _reject("Consolidation source questions exceed the bounded result size")
    identities = [
        source.identity.origin.artifact
        if isinstance(source.identity.origin, CQArtifactOrigin)
        else source.identity.origin
        for source in resolved
    ]
    if len(set(identities)) != len(identities):
        raise _reject(
            "Select each exact source once even when bound through multiple aliases"
        )
    return tuple(resolved)


def _unique(questions: tuple[ProposedQuestion, ...]) -> dict[str, ProposedQuestion]:
    result: dict[str, ProposedQuestion] = {}
    for question in questions:
        if question.id in result and result[question.id] != question:
            raise _reject(
                "Conflicting retained question IDs require explicit consolidation"
            )
        result[question.id] = question
    return result


def _validate_action(decision: CQDecision, sources: tuple[ResolvedSource, ...]) -> None:
    selected = tuple(
        question
        for source in sources
        for question in source.questions
        if question.id in source.identity.selected_ids
    )
    changed = _unique(decision.results)
    original_ids = {question.id for source in sources for question in source.questions}
    checks = {
        "keep": lambda: changed == _unique(selected),
        "reword": lambda: (
            len(selected) == len(changed) == 1
            and set(changed) == {selected[0].id}
            and changed[selected[0].id] != selected[0]
        ),
        "merge": lambda: (
            len(selected) >= 2
            and len(changed) == 1
            and not changed.keys() & original_ids
        ),
        "split": lambda: (
            len(selected) == 1
            and len(changed) >= 2
            and not changed.keys() & original_ids
        ),
        "defer": lambda: not changed,
        "retire": lambda: not changed,
    }
    if not checks[decision.action]():
        raise _reject("Result questions must satisfy the selected consolidation action")


def _result(frame: StepFrame, decision: CQDecision) -> CQProposal:
    sources = _resolve(frame, decision)
    _validate_action(decision, sources)
    retained = tuple(
        question
        for source in sources
        for question in source.questions
        if question.id not in source.identity.selected_ids
    )
    questions = tuple(_unique((*retained, *decision.results)).values())
    links: list[CQLineageLink] = []
    for index, source in enumerate(sources):
        for question in source.questions:
            targets: tuple[str, ...]
            if question.id not in source.identity.selected_ids or decision.action in {
                "keep",
                "reword",
            }:
                targets = (question.id,)
            else:
                targets = tuple(result.id for result in decision.results)
            links.extend(
                CQLineageLink(
                    source_index=index,
                    source_question_id=question.id,
                    result_question_id=target,
                )
                for target in targets
            )
    return CQProposal(
        questions=questions,
        unresolved=tuple(
            dict.fromkeys(item for source in sources for item in source.unresolved)
        ),
        consolidation=CQConsolidation(
            operation_id=decision.operation_id,
            action=decision.action,
            actor_id=decision.actor_id,
            reason=decision.reason,
            sources=tuple(source.identity for source in sources),
            links=tuple(links),
        ),
    )


def _decision(frame: StepFrame) -> CQDecision:
    request = human(frame)
    return parse_human_payload(
        frame,
        CQDecision,
        fields={"actor_id": request.actor_id, "reason": request.reason},
    )


async def produce(frame: StepFrame) -> BaseModel:
    try:
        return _result(frame, _decision(frame))
    except ValidationError:
        raise _reject("Consolidation cannot encode the selected questions") from None


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    try:
        valid = value == await produce(frame)
    except InvalidRequest:
        valid = False
    return StageReport(
        valid=valid,
        issues=()
        if valid
        else (
            Issue(
                code="pipeline.cq_decision",
                location="result",
                message="CQ consolidation must preserve its exact sources, action and lineage",
            ),
        ),
    )


SPEC = StepSpec(
    "decide",
    "human",
    {"target": InputPort(("cqs", "plan"))},
    ("ontology",),
    CQ.output,
    check,
    produce=produce,
    task_permission=Permission.RESULT_REVIEW,
    additional_inputs=InputPort(("cqs", "plan")),
)
