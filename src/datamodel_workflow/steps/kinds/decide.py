"""CQ consolidation decisions preserve unselected questions and explicit rationale."""

import json
from pydantic import BaseModel
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.ontology_design.proposals import CQProposal, PlanProposal
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.human import CQDecision, human, parse_human_payload


async def produce(frame: StepFrame) -> BaseModel:
    request = human(frame)
    return parse_human_payload(
        frame,
        CQDecision,
        fields={
            "target": frame.inputs["target"].reference.model_dump(mode="json"),
            "actor_id": request.actor_id,
            "reason": request.reason,
        },
    ).result


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    request = human(frame)
    decision = CQDecision.model_validate_json(
        json.dumps(
            {
                **request.payload,
                "target": frame.inputs["target"].reference.model_dump(mode="json"),
                "result": value.model_dump(mode="json"),
                "actor_id": request.actor_id,
                "reason": request.reason,
            }
        )
    )
    target = frame.inputs["target"]
    source: CQProposal | PlanProposal = (
        frame.value("target", CQProposal)
        if target.reference.kind == "cqs"
        else frame.value("target", PlanProposal)
    )
    selected = set(decision.selected_ids)
    original = {question.id: question for question in source.questions}
    proposed = {question.id: question for question in decision.result.questions}
    retained = {
        key: question for key, question in original.items() if key not in selected
    }
    valid = (
        bool(selected)
        and selected <= original.keys()
        and all(proposed.get(key) == question for key, question in retained.items())
    )
    changed = {
        key: question for key, question in proposed.items() if key not in retained
    }
    if decision.action == "keep":
        valid = valid and changed == {key: original[key] for key in selected}
    elif decision.action == "reword":
        valid = (
            valid
            and len(selected) == len(changed) == 1
            and changed.keys() == selected
            and changed != {key: original[key] for key in selected}
        )
    elif decision.action == "merge":
        valid = (
            valid
            and len(selected) >= 2
            and len(changed) == 1
            and not (changed.keys() & original.keys())
        )
    elif decision.action == "split":
        valid = (
            valid
            and len(selected) == 1
            and len(changed) >= 2
            and not (changed.keys() & original.keys())
        )
    else:
        valid = valid and not changed
    issues = (
        ()
        if valid
        else (
            Issue(
                code="pipeline.cq_decision",
                location="result",
                message="CQ decision must preserve unselected questions and satisfy its action",
            ),
        )
    )
    return StageReport(valid=valid, issues=issues)


SPEC = StepSpec(
    "decide",
    "human",
    {"target": InputPort(("cqs", "plan"), True)},
    (),
    ResultCodec("cqs", CQProposal, "urn:dmw:CQs"),
    check,
    produce=produce,
    task_permission=Permission.RESULT_REVIEW,
)
